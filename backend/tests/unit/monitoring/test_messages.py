"""Message class codes (Spec 05 task 4.3, UT-12): codes only, chosen from the classification."""

from app.modules.monitoring.classification import Classification, ParticipationState
from app.modules.monitoring.messages import MISSING_FINISH, source_unavailable_class, state_class


def _unknown(*missing: str, confirmed: bool = False) -> Classification:
    return Classification(
        ParticipationState.UNKNOWN,
        10,
        "evidence_insufficient",
        missing=missing,
        all_planned_confirmed=confirmed,
    )


def test_only_an_unknown_state_carries_a_message_class():
    for state in ParticipationState:
        if state is not ParticipationState.UNKNOWN:
            assert state_class(Classification(state, 1)) is None


def test_unknown_is_mc8_and_four_of_four_without_a_finish_value_is_mc19():
    assert state_class(_unknown("progress_read")) == "MC-8"
    assert state_class(_unknown(MISSING_FINISH, confirmed=True)) == "MC-19"


def test_mc19_needs_every_planned_confirmation_and_only_the_finish_value_missing():
    # The finish value is missing, but the submissions are not known: that is MC-8.
    assert state_class(_unknown(MISSING_FINISH, "submissions_read")) == "MC-8"
    assert state_class(_unknown(MISSING_FINISH)) == "MC-8"
    assert state_class(_unknown("clean_read", MISSING_FINISH, confirmed=True)) == "MC-8"


def test_an_unavailable_plan_is_mc9_and_any_other_source_is_mc7():
    assert source_unavailable_class("plan") == "MC-9"
    for source in ("roster", "labels", "progress", "submissions"):
        assert source_unavailable_class(source) == "MC-7"
