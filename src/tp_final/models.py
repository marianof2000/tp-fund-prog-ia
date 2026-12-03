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


class Autor(Base):
    __tablename__ = "autor"
    __table_args__ = {"schema": "biblioteca"}

    id_autor: Mapped[int] = mapped_column(Integer, primary_key=True)
    nombre: Mapped[str] = mapped_column(String(80))
    apellido: Mapped[str] = mapped_column(String(80))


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


class LibroAutor(Base):
    __tablename__ = "libro_autor"
    __table_args__ = {"schema": "biblioteca"}

    id_libro_autor: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_libro: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.libro.id_libro")
    )
    id_autor: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.autor.id_autor")
    )
    orden_autoria: Mapped[int] = mapped_column(SmallInteger)


class SocioAutorFavorito(Base):
    __tablename__ = "socio_autor_favorito"
    __table_args__ = {"schema": "biblioteca"}

    id_socio: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.socio.id_persona"), primary_key=True
    )
    id_autor: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.autor.id_autor"), primary_key=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Ejemplar(Base):
    __tablename__ = "ejemplar"
    __table_args__ = {"schema": "biblioteca"}

    id_ejemplar: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_libro: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.libro.id_libro")
    )
    codigo_inventario: Mapped[str] = mapped_column(String(40), unique=True)
    fecha_incorporacion: Mapped[date] = mapped_column(Date)
    estado: Mapped[str] = mapped_column(String(13))
    is_active: Mapped[bool] = mapped_column(Boolean)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Prestamo(Base):
    __tablename__ = "prestamo"
    __table_args__ = {"schema": "biblioteca"}

    id_prestamo: Mapped[int] = mapped_column(Integer, primary_key=True)
    id_socio: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.socio.id_persona")
    )
    id_ejemplar: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.ejemplar.id_ejemplar")
    )
    id_bibliotecario: Mapped[int] = mapped_column(
        ForeignKey("biblioteca.bibliotecario.id_persona")
    )
    fecha_prestamo: Mapped[date] = mapped_column(Date)
    fecha_vencimiento_inicial: Mapped[date] = mapped_column(Date)
    fecha_vencimiento_actual: Mapped[date] = mapped_column(Date)
    fecha_devolucion: Mapped[date | None] = mapped_column(Date)
