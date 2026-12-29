"""Domain errors of the monitoring module. Codes only, never researcher or participant text."""


class ExperimentNotFoundForMonitoring(Exception):
    """The roster provider raised `ExperimentNotFound`: the experiment cannot be established."""
