"""Domain errors of the monitoring module. Codes only, never researcher or participant text."""


class ExperimentNotFoundForMonitoring(Exception):
    """The roster provider raised `ExperimentNotFound`: the experiment cannot be established."""


class ParticipantNotInExperiment(Exception):
    """The participant is not on this experiment's roster. An unknown participant and one of
    another experiment are the same case, so the response never tells them apart."""
