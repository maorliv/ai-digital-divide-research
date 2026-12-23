from datetime import UTC, datetime
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import OperationalError

from app.core.clock import FixedClock
from app.modules.monitoring import gateways
from app.modules.monitoring.assumptions import CURRENT, DRAFTED, FULL_HISTORY
from app.modules.monitoring.gateways import (
    Failed,
    NotFound,
    Ok,
    ProviderOp,
    Providers,
)
from app.modules.monitoring.snapshot import PER_SOURCE_NOTE, ReadSnapshot


class PathNotFound(Exception):
    pass


class InteractionStoreError(Exception):
    pass


class ExperimentBusy(Exception):
    pass


class Partial(list):
    is_partial = True


def _snap(db=None, consistency="shared_snapshot"):
    clock = FixedClock(datetime(2026, 1, 1, tzinfo=UTC))
    if db is None and consistency == "shared_snapshot":
        db = MagicMock()
    return ReadSnapshot(db=db, read_marker=clock.now(), consistency=consistency, clock=clock)


def _op(call, **kw):
    return ProviderOp(source="src", call=call, **kw)


def _providers(**ops):
    noop = _op(lambda *a, **k: [])
    names = (
        "list_participants get_definition_labels get_execution_path "
        "list_submissions get_progress list_interactions"
    ).split()
    return Providers(**{n: ops.get(n, noop) for n in names})


def test_success_and_empty_success_are_ok():
    p = _providers(list_submissions=_op(lambda db, e, p: []))
    assert gateways.list_submissions(_snap(), p, "e") == Ok([])


def test_named_not_found_is_mapped_by_class_name():
    def boom(db, path_id, ref):
        raise PathNotFound

    p = _providers(get_execution_path=_op(boom, not_found=(PathNotFound,)))
    out = gateways.get_execution_path(_snap(), p, DRAFTED, "p", "r")
    assert out == NotFound("PathNotFound")


def test_interaction_store_error_is_failed_never_empty_or_not_found():
    def boom(db, pid, aid):
        raise InteractionStoreError

    p = _providers(list_interactions=_op(boom, technical=(InteractionStoreError,)))
    assert gateways.list_interactions(_snap(), p, "p") == Failed("provider_error")


def test_experiment_busy_is_a_failed_read():
    def boom(db, eid):
        raise ExperimentBusy

    p = _providers(list_participants=_op(boom, not_found=(KeyError,), technical=(ExperimentBusy,)))
    assert gateways.list_participants(_snap(), p, "e") == Failed("provider_error")


def test_unlisted_exception_is_not_caught():
    def boom(db, pid):
        raise ValueError("defect")

    p = _providers(get_progress=_op(boom, not_found=(PathNotFound,)))
    with pytest.raises(ValueError):
        gateways.get_progress(_snap(), p, "p")


def test_partial_result_is_marked_incomplete():
    p = _providers(list_submissions=_op(lambda db, e, p: Partial([1])))
    assert gateways.list_submissions(_snap(), p, "e") == Failed("partial")


def test_lost_connection_breaks_snapshot_and_later_reads_skip_provider():
    calls = []

    def lost(db, pid):
        calls.append(pid)
        err = OperationalError("SELECT 1", {}, Exception("terminated"))
        err.connection_invalidated = True
        raise err

    p = _providers(get_progress=_op(lost))
    snap = _snap()
    assert gateways.get_progress(snap, p, "a") == Failed("provider_error")
    assert snap.broken
    assert gateways.get_progress(snap, p, "b") == Failed("snapshot_aborted")
    assert calls == ["a"]
    snap.db.begin_nested.assert_called_once()


def test_per_source_lost_connection_does_not_block_independent_provider():
    def lost(pid):
        err = OperationalError("SELECT 1", {}, Exception("terminated"))
        err.connection_invalidated = True
        raise err

    p = _providers(
        get_progress=_op(lost),
        list_submissions=_op(lambda e, p: ["s"]),
    )
    snap = _snap(consistency="per_source")
    assert gateways.get_progress(snap, p, "a") == Failed("provider_error")
    assert not snap.broken
    assert gateways.list_submissions(snap, p, "e") == Ok(["s"])


def test_non_connection_sql_error_does_not_break_snapshot():
    def bad(db, pid):
        raise OperationalError("SELECT 1", {}, Exception("x"))

    p = _providers(get_progress=_op(bad))
    snap = _snap()
    assert gateways.get_progress(snap, p, "a") == Failed("provider_error")
    assert not snap.broken


def test_per_source_calls_without_session_and_records_marker():
    seen = []
    p = _providers(list_submissions=_op(lambda e, p: seen.append((e, p)) or ["s"]))
    snap = _snap(consistency="per_source")
    assert gateways.list_submissions(snap, p, "e") == Ok(["s"])
    assert seen == [("e", None)]
    assert "src" in snap.source_markers
    assert snap.note == PER_SOURCE_NOTE


def test_plan_access_gate_under_each_profile():
    called = []
    p = _providers(get_execution_path=_op(lambda db, a, b: called.append(1) or "plan"))
    assert gateways.get_execution_path(_snap(), p, CURRENT, "p", "r") == Failed("not_supported")
    assert called == []
    for profile in (DRAFTED, FULL_HISTORY):
        assert gateways.get_execution_path(_snap(), p, profile, "p", "r") == Ok("plan")
