from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text


def test_postgres_connection_and_empty_migration(db_connection, db_session, clock):
    assert db_session.execute(text("SELECT 1")).scalar() == 1
    assert clock.now().utcoffset().total_seconds() == 0

    cfg = Config("alembic.ini")
    cfg.attributes["connection"] = db_connection
    command.upgrade(cfg, "head")
    version = db_connection.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == ScriptDirectory.from_config(cfg).get_current_head()
