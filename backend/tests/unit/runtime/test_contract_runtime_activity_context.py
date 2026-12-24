"""Provided contract `runtime-activity-context.md`: result fields and error names."""

import pytest

from app.modules.runtime import errors
from app.modules.runtime.schemas import ActivityContext


def test_result_fields_match_the_contract():
    assert set(ActivityContext.model_fields) == {"ai_access_allowed", "activity_active"}


@pytest.mark.parametrize("name", ["NotAssigned", "ActivityNotFound"])
def test_named_errors_exist(name):
    error = getattr(errors, name)
    assert issubclass(error, Exception)
    assert error.__name__ == name
