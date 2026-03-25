import os
import sys
import asyncio
from logging.config import fileConfig
from sqlalchemy import engine_from_config
from sqlalchemy import pool
from sqlalchemy.ext.asyncio import async_engine_from_config
from alembic import context, script
from alembic.runtime.migration import MigrationContext

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Ensure project root is on sys.path so 'app' package is importable
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), os.pardir))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

from app.db.base import Base

# Import all models to ensure they're registered with Base.metadata
from app.modules.user.model import User

# Set target metadata for 'autogenerate'
target_metadata = Base.metadata

# Get database URL from environment variable
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    # Try to get from config if env var is not set
    try:
        from app.core.config import settings
        DATABASE_URL = str(settings.POSTGRES_DSN)
    except ImportError:
        raise Exception(
            "Could not load database configuration from app.core.config"
        )

config.set_main_option("sqlalchemy.url", DATABASE_URL)
print(
    f"Using database URL: {DATABASE_URL.split('@')[-1] if '@' in DATABASE_URL else 'configured'}"
)  # Print without credentials


def process_revision_directives(context, revision, directives):
    """Hook to set sequential revision IDs (0001, 0002, etc.)"""
    if config.get_main_option("revision_environment") == "true":
        # Get the script directory and existing revisions
        script_dir = script.ScriptDirectory.from_config(config)
        revs = list(script_dir.walk_revisions())
        
        # Calculate next number
        next_num = len(revs) + 1
        new_rev_id = f"{next_num:04d}"
        
        for directive in directives:
            directive.rev_id = new_rev_id


def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
        render_as_batch=True,  # For SQLite compatibility
        process_revision_directives=process_revision_directives,
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
        render_as_batch=True,  # For SQLite compatibility
        process_revision_directives=process_revision_directives,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.
    """

    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""
    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
