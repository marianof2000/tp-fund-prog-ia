"""Creación del motor y las sesiones de SQLAlchemy."""

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


def create_database_engine(database_url: str) -> Engine:
    """Construir un motor PostgreSQL con comprobación previa de conexiones.

    Precondiciones: ``database_url`` es una URL aceptada por SQLAlchemy.
    Postcondiciones: devuelve un motor con ``pool_pre_ping`` habilitado.
    """

    return create_engine(database_url, pool_pre_ping=True)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Crear sesiones sin confirmaciones implícitas.

    Precondiciones: ``engine`` es un motor SQLAlchemy inicializado.
    Postcondiciones: devuelve una fábrica enlazada que no expira al confirmar.
    """

    return sessionmaker(bind=engine, expire_on_commit=False)
