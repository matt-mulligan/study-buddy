from alembic import context
from sqlalchemy import create_engine, text

from app.models import Base
from app.settings import database_url

# Any fixed number will do. It stops two deploys changing the database at once.
MIGRATION_LOCK = 7236401

engine = create_engine(database_url(direct=True))
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        connection.execute(text("select pg_advisory_xact_lock(:lock)"), {"lock": MIGRATION_LOCK})
        context.run_migrations()
engine.dispose()
