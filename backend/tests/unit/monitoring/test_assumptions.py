import pytest

from app.modules.monitoring.assumptions import (
    CURRENT,
    DRAFTED,
    FULL_HISTORY,
    PROFILES,
    Capability,
    ContractProfile,
)


def test_current_has_no_capability():
    assert CURRENT.capabilities == frozenset()


def test_drafted_excludes_linkage_pairing_and_cancellation():
    for cap in (
        Capability.LINKAGE_GUARANTEES,
        Capability.PAIRING_GUARANTEE,
        Capability.CANCELLATION,
    ):
        assert not DRAFTED.has(cap)
    for cap in (Capability.PLAN_ACCESS, Capability.SHARED_SNAPSHOT, Capability.SESSION_FINISHED):
        assert DRAFTED.has(cap)


def test_full_history_adds_linkage_and_pairing_but_not_cancellation():
    assert FULL_HISTORY.capabilities == DRAFTED.capabilities | {
        Capability.LINKAGE_GUARANTEES,
        Capability.PAIRING_GUARANTEE,
    }
    assert not FULL_HISTORY.has(Capability.CANCELLATION)


def test_pairing_requires_linkage():
    with pytest.raises(ValueError):
        ContractProfile("bad", frozenset({Capability.PAIRING_GUARANTEE}))


def test_profiles_are_registered_by_name():
    assert set(PROFILES) == {"current", "drafted", "full_history"}
