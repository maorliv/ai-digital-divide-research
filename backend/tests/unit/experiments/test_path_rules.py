import itertools
from uuid import uuid4

import pytest

from app.modules.experiments import path_rules as pr
from app.modules.experiments.path_rules import (
    ActivitySnapshot,
    DefinitionSnapshot,
    PathSnapshot,
    VariantSnapshot,
    evaluate_path,
    is_assignable,
    reason_code,
)

COND = uuid4()
GOOD = VariantSnapshot(
    uuid4(), "plain_text", "Do it", None, {"task_type": "plain_text", "schema_version": 1}
)
BLANK = VariantSnapshot(
    uuid4(), "plain_text", "   ", None, {"task_type": "plain_text", "schema_version": 1}
)
VARIANTS = {GOOD.id: GOOD, BLANK.id: BLANK}


def _snap(*activities: tuple, extra_paths=()):
    acts = [ActivitySnapshot(uuid4(), pos, v, c) for pos, (v, c) in enumerate(activities, 1)]
    path = PathSnapshot(uuid4(), acts)
    paths = {path.id: path, **{p.id: p for p in extra_paths}}
    return DefinitionSnapshot(VARIANTS, frozenset({COND}), paths), path.id, acts


def _codes(issues):
    return [i.code for i in issues]


def test_r1_empty_path():
    snap, pid, _ = _snap()
    issues = evaluate_path(snap, pid)
    assert issues == [pr.PathIssue(pr.PATH_HAS_NO_ACTIVITIES)]
    assert issues[0].activity_id is None and issues[0].position is None


@pytest.mark.parametrize(
    ("variant", "cond", "expected"),
    [
        (None, COND, [pr.ACTIVITY_VARIANT_NOT_SELECTED]),
        (GOOD.id, None, [pr.ACTIVITY_CONDITION_NOT_SELECTED]),
        (BLANK.id, COND, [pr.VARIANT_CONTENT_INCOMPLETE]),
        (uuid4(), COND, [pr.REFERENCE_INVALID]),
        (GOOD.id, uuid4(), [pr.REFERENCE_INVALID]),
        (GOOD.id, COND, []),
    ],
)
def test_single_rules(variant, cond, expected):
    snap, pid, acts = _snap((variant, cond))
    issues = evaluate_path(snap, pid)
    assert _codes(issues) == expected
    assert all(i.activity_id == acts[0].id and i.position == 1 for i in issues)


def test_every_precedence_pair_orders_within_an_activity():
    codes_in_order = list(pr.CODE_PRECEDENCE[1:])
    # Hand-built activities that trigger two codes at once.
    cases = {
        (pr.REFERENCE_INVALID, pr.ACTIVITY_CONDITION_NOT_SELECTED): (uuid4(), None),
        (pr.REFERENCE_INVALID, pr.REFERENCE_INVALID): (uuid4(), uuid4()),
        (pr.ACTIVITY_VARIANT_NOT_SELECTED, pr.ACTIVITY_CONDITION_NOT_SELECTED): (None, None),
        (pr.ACTIVITY_CONDITION_NOT_SELECTED, pr.VARIANT_CONTENT_INCOMPLETE): (BLANK.id, None),
        (pr.REFERENCE_INVALID, pr.VARIANT_CONTENT_INCOMPLETE): (BLANK.id, uuid4()),
    }
    for (first, second), (variant, cond) in cases.items():
        snap, pid, _ = _snap((variant, cond))
        got = _codes(evaluate_path(snap, pid))
        expected = sorted({first, second}, key=codes_in_order.index)
        assert got == expected


def test_precedence_across_pairs_for_reason_code():
    for a, b in itertools.combinations(pr.CODE_PRECEDENCE, 2):
        issues = [pr.PathIssue(b, uuid4(), 1), pr.PathIssue(a, uuid4(), 2)]
        assert reason_code(issues) == a
    assert reason_code([]) is None


def test_multiple_issues_ordered_by_position_then_precedence():
    snap, pid, acts = _snap((GOOD.id, COND), (None, None), (BLANK.id, None), (GOOD.id, COND))
    issues = evaluate_path(snap, pid)
    assert [(i.position, i.code) for i in issues] == [
        (2, pr.ACTIVITY_VARIANT_NOT_SELECTED),
        (2, pr.ACTIVITY_CONDITION_NOT_SELECTED),
        (3, pr.ACTIVITY_CONDITION_NOT_SELECTED),
        (3, pr.VARIANT_CONTENT_INCOMPLETE),
    ]
    assert issues[0].activity_id == acts[1].id
    assert reason_code(issues) == pr.ACTIVITY_VARIANT_NOT_SELECTED


def test_unknown_task_type_is_incomplete():
    odd = VariantSnapshot(uuid4(), "nope", "x", None, {})
    snap = DefinitionSnapshot(
        {odd.id: odd},
        frozenset({COND}),
        {(p := PathSnapshot(uuid4(), [ActivitySnapshot(uuid4(), 1, odd.id, COND)])).id: p},
    )
    assert _codes(evaluate_path(snap, p.id)) == [pr.VARIANT_CONTENT_INCOMPLETE]


def test_assignable_iff_report_empty_over_generated_grid():
    options = [
        (None, None),
        (GOOD.id, COND),
        (BLANK.id, COND),
        (GOOD.id, None),
        (uuid4(), COND),
        (GOOD.id, uuid4()),
    ]
    seen_true = seen_false = False
    for length in range(0, 4):
        for combo in itertools.product(options, repeat=length):
            snap, pid, _ = _snap(*combo)
            issues = evaluate_path(snap, pid)
            assert is_assignable(issues) == (issues == [])
            assert is_assignable(issues) == (reason_code(issues) is None)
            assert _codes(issues) == _codes(evaluate_path(snap, pid))
            seen_true |= is_assignable(issues)
            seen_false |= not is_assignable(issues)
    assert seen_true and seen_false


def test_evaluation_ignores_other_paths():
    other = PathSnapshot(uuid4(), [])
    bad_other = PathSnapshot(uuid4(), [ActivitySnapshot(uuid4(), 1, None, None)])
    alone, pid, _ = _snap((GOOD.id, COND))
    with_others = DefinitionSnapshot(
        alone.variants,
        alone.condition_ids,
        {**alone.paths, other.id: other, bad_other.id: bad_other},
    )
    assert evaluate_path(alone, pid) == evaluate_path(with_others, pid) == []
