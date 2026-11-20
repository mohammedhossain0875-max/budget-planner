"""Run database migrations from code (on app startup and in tests).

From the command line you can also use Alembic directly, inside backend/:
    alembic upgrade head                                 # apply all migrations
    alembic revision --autogenerate -m "describe change" # draft a new one after editing models.py
"""

from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect

ALEMBIC_INI = Path(__file__).resolve().parent.parent / "alembic.ini"
FIRST_REVISION = "0001"


def _config(connection) -> Config:
    config = Config(str(ALEMBIC_INI))
    config.attributes["connection"] = connection
    config.attributes["configure_logger"] = False  # don't let Alembic replace the app's logging
    return config


def upgrade_to_latest(engine: Engine) -> None:
    with engine.begin() as connection:
        config = _config(connection)
        tables = set(inspect(connection).get_table_names())
        if "users" in tables and "alembic_version" not in tables:
            # A database made in week 1 (before Alembic). Its structure matches the
            # first migration, so mark it as being at that version instead of re-creating tables.
            command.stamp(config, FIRST_REVISION)
        command.upgrade(config, "head")
