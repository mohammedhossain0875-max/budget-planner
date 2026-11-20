"""Alembic migrations: the database they build must match models.py exactly."""

from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import create_engine, inspect, text

from app import models  # noqa: F401
from app.database import Base
from app.migrate import _config, upgrade_to_latest


def schema_differences(engine):
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        return compare_metadata(context, Base.metadata)


def current_version(engine):
    with engine.connect() as connection:
        return connection.execute(text("SELECT version_num FROM alembic_version")).scalar()


def test_fresh_database_matches_models(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'fresh.db'}")
    upgrade_to_latest(engine)
    assert schema_differences(engine) == []
    assert current_version(engine) == "0002"


def test_week1_database_is_upgraded_and_data_kept(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'week1.db'}")
    # Build the week 1 structure, then pretend Alembic never ran (like the old create_all).
    with engine.begin() as connection:
        command.upgrade(_config(connection), "0001")
        connection.execute(text("DROP TABLE alembic_version"))
        connection.execute(text(
            "INSERT INTO users (id, email, password_hash, home_currency, local_currency, created_at) "
            "VALUES (1, 'a@example.com', 'x', 'SAR', 'CAD', '2026-11-01')"
        ))
        connection.execute(text(
            "INSERT INTO accounts (id, user_id, name, currency, opening_balance_minor, created_at) "
            "VALUES (1, 1, 'RBC', 'CAD', 0, '2026-11-01')"
        ))
        for id_, kind in [(1, "income"), (2, "expense"), (3, "income")]:
            category = "salary" if id_ == 3 else "transfer"
            connection.execute(text(
                "INSERT INTO transactions (id, account_id, kind, amount_minor, currency, category, occurred_on, "
                "local_amount_minor, home_amount_minor, created_at) "
                f"VALUES ({id_}, 1, '{kind}', 100, 'CAD', '{category}', '2026-11-01', 100, 268, '2026-11-01')"
            ))

    upgrade_to_latest(engine)

    assert current_version(engine) == "0002"
    assert schema_differences(engine) == []
    with engine.connect() as connection:
        categories = dict(connection.execute(text("SELECT id, category FROM transactions")).all())
    assert categories == {1: "family support", 2: "other", 3: "salary"}


def test_running_twice_is_harmless(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'twice.db'}")
    upgrade_to_latest(engine)
    upgrade_to_latest(engine)
    assert current_version(engine) == "0002"


def test_downgrade_works(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'down.db'}")
    upgrade_to_latest(engine)
    with engine.begin() as connection:
        command.downgrade(_config(connection), "0001")
    assert "transfers" not in inspect(engine).get_table_names()
    assert current_version(engine) == "0001"
