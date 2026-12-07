"""Alembic environment: one migration history for PostgreSQL and SQLite."""

from __future__ import annotations

from logging.config import fileConfig

from alembic import context
from app.core.config import get_settings
from app.core.database import Base, make_engine
from app.core.migrations import include_name_filter
from app.modules import models_registry  # noqa: F401  (imports every model so metadata is complete)

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)  # keep the application's loggers (app.core.logs) working

target_metadata = Base.metadata


def _url() -> str:
    return config.get_main_option("sqlalchemy.url") or get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True, render_as_batch=True, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = make_engine(_url())
    with engine.connect() as connection:
        sqlite = connection.dialect.name == "sqlite"
        if sqlite:
            # A batch operation on SQLite rebuilds a table: copy, drop, rename. With foreign keys enforced, dropping a table that
            # others refer to (projects, users) would delete their rows through ON DELETE CASCADE. So they are off while migrating
            # (outside any transaction, where the pragma takes effect) and the result is checked before it is committed.
            connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
            connection.commit()  # ends SQLAlchemy's implicit transaction, so that Alembic's own is the one committed
        # render_as_batch lets ALTER TABLE migrations run on SQLite as well; include_name keeps tables
        # owned by PostgreSQL extensions (PostGIS, its topology and geocoder) out of the comparison.
        context.configure(connection=connection, target_metadata=target_metadata, render_as_batch=True, compare_type=True,
                          include_name=include_name_filter(connection, target_metadata))
        with context.begin_transaction():
            context.run_migrations()
            if sqlite and (broken := connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()):
                raise RuntimeError(f"The migration left rows whose references point nowhere: {broken[:5]}")
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
