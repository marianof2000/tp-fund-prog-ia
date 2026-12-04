"""Contratos Pydantic de la API."""

from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

from tp_final.isbn import normalize_isbn

AuthorName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)
]
PublisherName = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
]
BookTitle = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=15, max_length=128)


class RegisteredUser(BaseModel):
    id_user: int
    email: EmailStr


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class CurrentUser(BaseModel):
    id_user: int
    email: EmailStr
    id_socio: int | None
    id_bibliotecario: int | None

    model_config = ConfigDict(from_attributes=True)


class LinkSocioRequest(BaseModel):
    id_socio: int = Field(gt=0)


class LinkSocioResponse(BaseModel):
    id_user: int
    id_socio: int


class CatalogItem(BaseModel):
    id_libro: int
    titulo: str
    isbn: str
    editorial: str
    disponible: bool


class AuthorCreate(BaseModel):
    nombre: AuthorName
    apellido: AuthorName


class AuthorResponse(AuthorCreate):
    id_autor: int


class PublisherCreate(BaseModel):
    nombre: PublisherName


class PublisherResponse(PublisherCreate):
    id_editorial: int


class BookWrite(BaseModel):
    titulo: BookTitle
    isbn: str
    anio_publicacion: int | None = Field(default=None, ge=1, le=9999)
    id_editorial: int = Field(gt=0)
    autores: list[int] = Field(min_length=1)

    @field_validator("isbn")
    @classmethod
    def validate_isbn(cls, value: str) -> str:
        """Normalizar el ISBN del contrato.

        Precondiciones: Pydantic entregó una cadena.
        Postcondiciones: devuelve ISBN-13 o produce un error 422.
        """

        return normalize_isbn(value)

    @field_validator("autores")
    @classmethod
    def validate_authors(cls, value: list[int]) -> list[int]:
        """Validar la lista ordenada de autores.

        Precondiciones: Pydantic entregó una lista no vacía.
        Postcondiciones: devuelve IDs positivos y únicos o rechaza el cuerpo.
        """

        if any(author_id <= 0 for author_id in value):
            raise ValueError("Los IDs de autores deben ser positivos")
        if len(value) != len(set(value)):
            raise ValueError("Los IDs de autores no pueden repetirse")
        return value


class BookAuthorResponse(AuthorResponse):
    orden_autoria: int


class BookResponse(BaseModel):
    id_libro: int
    titulo: str
    isbn: str
    anio_publicacion: int | None
    editorial: PublisherResponse
    autores: list[BookAuthorResponse]
    is_active: bool
    deleted_at: datetime | None


class PhysicalState(StrEnum):
    OPERATIVO = "operativo"
    EN_REPARACION = "en_reparacion"


class InventoryWrite(BaseModel):
    codigo_inventario: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=40),
    ]
    fecha_incorporacion: date
    estado: PhysicalState

    model_config = ConfigDict(extra="forbid")


class InventoryBookSummary(BaseModel):
    id_libro: int
    titulo: str
    isbn: str
    is_active: bool


class InventoryResponse(InventoryWrite):
    id_ejemplar: int
    libro: InventoryBookSummary
    is_active: bool
    deleted_at: datetime | None


class LoanCreate(BaseModel):
    id_socio: int = Field(gt=0)
    id_ejemplar: int = Field(gt=0)
    fecha_vencimiento: date

    model_config = ConfigDict(extra="forbid")


class LoanResponse(BaseModel):
    id_prestamo: int
    id_socio: int
    id_ejemplar: int
    id_bibliotecario: int
    fecha_prestamo: date
    fecha_vencimiento_inicial: date
    fecha_vencimiento_actual: date
    fecha_devolucion: date | None


class MemberLoanHistoryItem(BaseModel):
    id_prestamo: int
    titulo: str
    fecha_prestamo: date
    fecha_vencimiento: date
    fecha_devolucion: date | None


class ActivityReportItem(BaseModel):
    id_libro: int
    titulo: str
    cantidad_prestamos: int


class RecommendationResponse(BaseModel):
    criterio: Literal["autores_favoritos", "popularidad"]
    libros: list[CatalogItem]
    mensaje: str | None
