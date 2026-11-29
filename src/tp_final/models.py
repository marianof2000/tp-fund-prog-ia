"""Modelos SQLAlchemy del subconjunto usado por autenticación y catálogo."""

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    SmallInteger,
    String,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Base declarativa del esquema existente."""


class Persona(Base):
    __tablename__ = "persona"
    __table_args__ = {"schema": "biblioteca"}

    id_persona: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    apellido: Mapped[str] = mapped_column(String(80))
    documento: Mapped[str] = mapped_column(String(20), unique=True)
    email: Mapped[str | None] = mapped_column(String(254))


class Socio(Base):
    __tablename__ = "socio"
    __table_args__ = {"schema": "biblioteca"}

    id_persona: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.persona.id_persona"), primary_key=True
    )
    fecha_alta: Mapped[date] = mapped_column(Date)


class Bibliotecario(Base):
    __tablename__ = "bibliotecario"
    __table_args__ = {"schema": "biblioteca"}

    id_persona: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.persona.id_persona"), primary_key=True
    )
    legajo: Mapped[str] = mapped_column(String(30), unique=True)


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "biblioteca"}

    id_user: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254))
    password_hash: Mapped[str] = mapped_column(String(255))
    id_socio: Mapped[int | None] = mapped_column(
        ForeignKey("biblioteca.socio.id_persona"), unique=True
    )
    id_bibliotecario: Mapped[int | None] = mapped_column(
        ForeignKey("biblioteca.bibliotecario.id_persona"), unique=True
    )


class Editorial(Base):
    __tablename__ = "editorial"
    __table_args__ = {"schema": "biblioteca"}

    id_editorial: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(120))


class Libro(Base):
    __tablename__ = "libro"
    __table_args__ = {"schema": "biblioteca"}

    id_libro: Mapped[int] = mapped_column(Integer, primary_key=True)
    titulo: Mapped[str] = mapped_column(String(200))
    isbn: Mapped[str] = mapped_column(String(17), unique=True)
    anio_publicacion: Mapped[int | None] = mapped_column(SmallInteger)
    id_editorial: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.editorial.id_editorial")
    )
    is_active: Mapped[bool] = mapped_column(Boolean)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
