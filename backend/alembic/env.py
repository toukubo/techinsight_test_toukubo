from alembic import context
from sqlalchemy import create_engine, pool

from app.config import settings
from app.infrastructure.models import Base

# The table models. `alembic revision --autogenerate` compares them with the database.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Print the SQL and do not connect (`alembic upgrade head --sql`)."""
    context.configure(
        url=settings.database_url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    engine = create_engine(settings.database_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
