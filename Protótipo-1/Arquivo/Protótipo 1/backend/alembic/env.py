from alembic import context

from app.db.models import Base, CentAmount, UTCTimestamp
from app.db.session import create_database_engine, database_url


def render_type(kind, item, _):
    if kind == "type":
        if isinstance(item, CentAmount):
            return "sa.BigInteger()"
        if isinstance(item, UTCTimestamp):
            return "sa.DateTime(timezone=True)"
    return False


def run_offline():
    url = database_url()
    context.configure(
        url=url,
        target_metadata=Base.metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=url.get_backend_name() == "sqlite",
        render_item=render_type,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_with_connection(connection):
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        render_as_batch=connection.dialect.name == "sqlite",
        render_item=render_type,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_online():
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_with_connection(connection)
        return

    engine = create_database_engine(database_url())
    try:
        with engine.begin() as connection:
            run_with_connection(connection)
    finally:
        engine.dispose()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
