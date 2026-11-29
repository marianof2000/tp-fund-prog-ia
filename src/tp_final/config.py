"""Configuración de la aplicación obtenida exclusivamente del entorno."""

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Valores necesarios para conectar la base y firmar tokens."""

    database_url: str = Field(alias="DATABASE_URL")
    jwt_secret: SecretStr = Field(min_length=32, alias="JWT_SECRET")
    jwt_algorithm: str = "HS256"
    jwt_expiration_minutes: int = 30

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )
