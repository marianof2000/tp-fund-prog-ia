"""Contratos Pydantic de la API."""

from pydantic import BaseModel, ConfigDict, EmailStr, Field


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
