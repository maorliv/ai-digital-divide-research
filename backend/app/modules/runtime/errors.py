"""Named errors of Runtime's provided cross-module functions (`runtime-activity-context.md`)."""


class NotAssigned(Exception):
    """The participant has no locked assignment."""


class ActivityNotFound(Exception):
    """The activity is not on the participant's locked path."""
