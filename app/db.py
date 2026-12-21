"""Connexion à la base : SQLite en développement et en tests, PostgreSQL en production."""
from collections.abc import Iterator

from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    if url.startswith("sqlite"):
        engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def _sqlite_foreign_keys(connection, _):  # SQLite n'applique les clés étrangères que sur demande
            connection.execute("PRAGMA foreign_keys=ON")

        return engine
    return create_engine(url, pool_pre_ping=True)


engine = make_engine(get_settings().database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_session() -> Iterator[Session]:
    with SessionLocal() as session:
        yield session


def init_db(bind=None) -> None:
    from app import models  # noqa: F401  (enregistre les tables dans Base.metadata)
    bind = bind or engine
    Base.metadata.create_all(bind)
    # create_all ne modifie pas une table existante : mises à niveau relançables des bases créées avant la 2.3.3.
    # shortcut: deux changements écrits à la main ; passer à Alembic si le schéma se met à évoluer souvent.
    for table in Base.metadata.sorted_tables:
        for index in table.indexes:
            index.create(bind, checkfirst=True)
    if any(column["name"] == "guardrail" for column in inspect(bind).get_columns("evenement_chat")):
        with bind.begin() as connection:  # donnée de santé reliée au compte : la colonne et son contenu sont effacés
            connection.execute(text("ALTER TABLE evenement_chat DROP COLUMN guardrail"))


def postgresql_ddl() -> str:
    """Script SQL de création PostgreSQL (MPD), régénéré dans docs/donnees/schema_postgresql.sql."""
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.schema import CreateIndex, CreateTable

    from app import models  # via app.models : sous « python -m app.db », ce module-ci est __main__
    statements = ["-- Modèle physique de données (MPD) PostgreSQL, généré par : python -m app.db", ""]
    for table in models.Base.metadata.sorted_tables:
        statements.append(str(CreateTable(table).compile(dialect=postgresql.dialect())).strip() + ";")
        statements += [str(CreateIndex(i).compile(dialect=postgresql.dialect())).strip() + ";" for i in table.indexes]
        statements.append("")
    return "\n".join(statements)


if __name__ == "__main__":
    print(postgresql_ddl())
