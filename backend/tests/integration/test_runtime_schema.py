from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import inspect

from app.db_models import Base
from app.modules.runtime import models

RUNTIME_TABLES = {
    "participation",
    "activity_progress",
    "submission",
    "submission_interruption",
}


def _upgrade(db_connection) -> None:
    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")


def test_migration_matches_runtime_models(db_connection):
    _upgrade(db_connection)

    assert RUNTIME_TABLES <= set(inspect(db_connection).get_table_names())
    diff = compare_metadata(MigrationContext.configure(db_connection), Base.metadata)
    assert diff == []


def test_runtime_timestamps_are_timestamptz_and_durations_are_ms(db_connection):
    _upgrade(db_connection)

    inspector = inspect(db_connection)
    for table in RUNTIME_TABLES:
        for column in inspector.get_columns(table):
            name = column["name"]
            if name.endswith("_at"):
                assert column["type"].timezone, f"{table}.{name} must be timestamptz"
            if "duration" in name:
                assert name.endswith("_ms"), f"{table}.{name} must carry the _ms suffix"


def test_runtime_references_only_its_own_tables():
    runtime_tables = {
        model.__table__
        for model in (
            models.Participation,
            models.ActivityProgress,
            models.Submission,
            models.SubmissionInterruption,
        )
    }
    assert {table.name for table in runtime_tables} == RUNTIME_TABLES
    for table in runtime_tables:
        for fk in table.foreign_keys:
            assert fk.column.table.name in RUNTIME_TABLES
