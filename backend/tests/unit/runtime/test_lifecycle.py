"""The single `transition()` function and the timing obligations of every state (Spec 03 task
5.2; Requirements 3.6, 3.8, 3.13, 3.16, 3.17, 3.25, 7.1 to 7.5, 7.10, 7.14 to 7.16)."""

import ast
from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path

import pytest

import app
from app.modules.runtime.lifecycle import (
    ALLOWED_TRANSITIONS,
    DORMANT_TRANSITIONS,
    TransitionNotAllowed,
    fail_activity,
    mark_incomplete,
    time_out,
    transition,
)
from app.modules.runtime.models import ACTIVITY_STATES, ActivityProgress

STARTED = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
LATER = STARTED + timedelta(seconds=4, microseconds=250_900)
APP_DIR = Path(app.__file__).parent
RUNTIME_DIR = APP_DIR / "modules" / "runtime"

ALLOWED = {
    ("not_started", "in_progress"),
    ("in_progress", "completed"),
    ("in_progress", "failed"),
    ("in_progress", "incomplete"),
    ("in_progress", "timed_out"),
}
DORMANT = {"failed": fail_activity, "incomplete": mark_incomplete, "timed_out": time_out}


def _row(state: str) -> ActivityProgress:
    started_at = None if state == "not_started" else STARTED
    return ActivityProgress(state=state, started_at=started_at)


def _values(row: ActivityProgress):
    return (row.state, row.started_at, row.ended_at, row.duration_ms)


def test_the_allowed_pairs_are_exactly_the_two_solid_and_three_dormant_ones():
    assert ALLOWED_TRANSITIONS == ALLOWED


@pytest.mark.parametrize(("current", "target"), sorted(ALLOWED))
def test_an_allowed_pair_changes_the_state(current, target):
    row = _row(current)
    transition(row, target, LATER)
    assert row.state == target


@pytest.mark.parametrize(
    ("current", "target"),
    sorted(set(product(ACTIVITY_STATES, ACTIVITY_STATES)) - ALLOWED),
)
def test_a_rejected_pair_changes_nothing(current, target):
    row = _row(current)
    before = _values(row)
    with pytest.raises(TransitionNotAllowed):
        transition(row, target, LATER)
    assert _values(row) == before


def test_a_start_records_started_at_and_no_end_values():
    row = _row("not_started")
    transition(row, "in_progress", STARTED)
    assert _values(row) == ("in_progress", STARTED, None, None)


def test_a_start_and_a_confirmation_require_their_timestamps():
    with pytest.raises(ValueError):
        transition(_row("not_started"), "in_progress", None)
    row = _row("in_progress")
    with pytest.raises(ValueError):
        transition(row, "completed", None)
    assert _values(row) == ("in_progress", STARTED, None, None)


@pytest.mark.parametrize("target", ["completed", *DORMANT])
def test_a_determinable_end_records_ended_at_and_whole_milliseconds(target):
    row = _row("in_progress")
    transition(row, target, LATER)
    assert _values(row) == (target, STARTED, LATER, 4250)


@pytest.mark.parametrize("target", DORMANT)
def test_an_indeterminate_end_leaves_both_end_values_absent(target):
    row = _row("in_progress")
    DORMANT[target](row, None)
    assert _values(row) == (target, STARTED, None, None)


@pytest.mark.parametrize("target", DORMANT)
def test_a_failure_before_the_start_records_no_start_and_no_duration(target):
    row = _row("not_started")
    with pytest.raises(TransitionNotAllowed):
        DORMANT[target](row, LATER)
    assert _values(row) == ("not_started", None, None, None)


@pytest.mark.parametrize(("first", "second"), list(product(DORMANT, ["completed", *DORMANT])))
def test_the_terminal_states_stay_distinct_and_are_never_left(first, second):
    row = _row("in_progress")
    DORMANT[first](row, LATER)
    with pytest.raises(TransitionNotAllowed):
        transition(row, second, LATER + timedelta(seconds=1))
    assert _values(row) == (first, STARTED, LATER, 4250)


def _modules(directory: Path):
    for path in sorted(directory.rglob("*.py")):
        yield path, ast.parse(path.read_text(encoding="utf-8"))


def _called_name(call: ast.Call) -> str | None:
    if isinstance(call.func, ast.Name):
        return call.func.id
    if isinstance(call.func, ast.Attribute):
        return call.func.attr
    return None


def test_no_v1_code_path_calls_a_dormant_transition():
    calls = [
        (path.relative_to(APP_DIR).as_posix(), node.lineno)
        for path, tree in _modules(APP_DIR)
        for node in ast.walk(tree)
        if isinstance(node, ast.Call) and _called_name(node) in DORMANT_TRANSITIONS
    ]
    assert calls == []
    # A call to transition() with a dormant target state is the same path by another name.
    targets = [
        (path.relative_to(APP_DIR).as_posix(), node.lineno)
        for path, tree in _modules(APP_DIR)
        if path.name != "lifecycle.py"
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and _called_name(node) == "transition"
        and not (
            len(node.args) >= 2
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in ("in_progress", "completed")
        )
    ]
    assert targets == []


def test_only_the_lifecycle_module_assigns_an_activity_state():
    assignments = [
        (path.name, node.lineno)
        for path, tree in _modules(RUNTIME_DIR)
        if path.name != "lifecycle.py"
        for node in ast.walk(tree)
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign))
        for target in (node.targets if isinstance(node, ast.Assign) else [node.target])
        if isinstance(target, ast.Attribute) and target.attr == "state"
    ]
    assert assignments == []


def test_no_other_module_imports_the_lifecycle():
    importers = [
        path.relative_to(APP_DIR).as_posix()
        for path, tree in _modules(APP_DIR)
        if RUNTIME_DIR not in path.parents
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom) and node.module == "app.modules.runtime.lifecycle"
    ]
    assert importers == []
