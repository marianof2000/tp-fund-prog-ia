"""Fixtures de integración contra PostgreSQL con RLS."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text

from tp_final.api import create_app
from tp_final.config import Settings

TEST_SECRET = "test-secret-with-at-least-thirty-two-bytes"


def _required_url(name: str) -> str:
    value = os.getenv(name)
    if value is None:
        pytest.skip(f"Falta {name} para las pruebas PostgreSQL")
    return value


@pytest.fixture(scope="session")
def admin_engine() -> Iterator[Engine]:
    engine = create_engine(_required_url("TEST_DATABASE_ADMIN_URL"))
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def app_engine() -> Iterator[Engine]:
    engine = create_engine(_required_url("TEST_DATABASE_URL"), pool_pre_ping=True)
    yield engine
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_database(admin_engine: Engine) -> Iterator[None]:
    tables = ", ".join(
        f"biblioteca.{table}"
        for table in (
            "socio_autor_favorito",
            "prestamo",
            "libro_autor",
            "users",
            "ejemplar",
            "libro",
            "autor",
            "editorial",
            "telefono_socio",
            "socio",
            "bibliotecario",
            "persona",
        )
    )
    with admin_engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    yield


@pytest.fixture
def app(app_engine: Engine):
    settings = Settings(
        DATABASE_URL=str(app_engine.url),
        JWT_SECRET=TEST_SECRET,
    )
    return create_app(settings=settings, engine=app_engine)


@pytest.fixture
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def seed_person(admin_engine: Engine):
    counter = 0

    def seed(kind: str) -> int:
        nonlocal counter
        counter += 1
        with admin_engine.begin() as connection:
            person_id = connection.scalar(
                text(
                    """
                    INSERT INTO biblioteca.persona
                        (nombre, apellido, documento)
                    VALUES (:nombre, 'Prueba', :documento)
                    RETURNING id_persona
                    """
                ),
                {
                    "nombre": kind.title(),
                    "documento": f"{kind}-{counter}",
                },
            )
            if kind == "socio":
                connection.execute(
                    text(
                        "INSERT INTO biblioteca.socio (id_persona, fecha_alta) "
                        "VALUES (:person_id, CURRENT_DATE)"
                    ),
                    {"person_id": person_id},
                )
            elif kind == "bibliotecario":
                connection.execute(
                    text(
                        "INSERT INTO biblioteca.bibliotecario "
                        "(id_persona, legajo) VALUES (:person_id, :legajo)"
                    ),
                    {"person_id": person_id, "legajo": f"B-{counter}"},
                )
            else:
                raise ValueError("Tipo de persona desconocido")
        assert isinstance(person_id, int)
        return person_id

    return seed


@pytest.fixture
def register_user(client: TestClient):
    counter = 0

    def register(email: str | None = None) -> tuple[int, str]:
        nonlocal counter
        counter += 1
        active_email = email or f"user{counter}@example.com"
        response = client.post(
            "/register",
            json={
                "email": active_email,
                "password": "una-contraseña-segura",
            },
        )
        assert response.status_code == 201, response.text
        return response.json()["id_user"], active_email

    return register


@pytest.fixture
def bibliotecario_token(
    admin_engine: Engine,
    client: TestClient,
    register_user,
    seed_person,
) -> tuple[str, int, int]:
    user_id, email = register_user("bibliotecario@example.com")
    bibliotecario_id = seed_person("bibliotecario")
    with admin_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE biblioteca.users SET id_bibliotecario = :person_id "
                "WHERE id_user = :user_id"
            ),
            {"person_id": bibliotecario_id, "user_id": user_id},
        )
    response = client.post(
        "/login",
        json={
            "email": email,
            "password": "una-contraseña-segura",
        },
    )
    assert response.status_code == 200
    return response.json()["access_token"], user_id, bibliotecario_id
