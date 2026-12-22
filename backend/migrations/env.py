from alembic import context

from app import models  # noqa: F401  (registra as tabelas em Base.metadata)
from app.db import Base, engine

with engine.connect() as conexao:
    context.configure(connection=conexao, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
