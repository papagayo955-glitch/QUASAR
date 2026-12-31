from alembic import context
from sqlalchemy import text

from app import models  # noqa: F401
from app.db import SCHEMAS, Base, engine


def include_name(name, type_, parent):  # type: ignore[no-untyped-def]
    return name in SCHEMAS if type_ == "schema" else True


with engine.connect() as conn:
    for s in SCHEMAS:
        conn.execute(text(f'create schema if not exists "{s}"'))
    conn.commit()
    context.configure(connection=conn, target_metadata=Base.metadata, include_schemas=True, include_name=include_name, version_table_schema="core", compare_type=True)
    with context.begin_transaction():
        context.run_migrations()
