"""Casos RB-01 de registro, login, JWT y catálogo."""

from datetime import UTC, datetime, timedelta
from pathlib import Path

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tp_final.security import PasswordManager


def test_login_view_and_memory_only_script(client: TestClient) -> None:
    response = client.get("/login")
    assert response.status_code == 200
    assert "Content-Security-Policy" in response.headers
    assert 'id="login-form"' in response.text

    script = Path("src/tp_final/static/login.js").read_text(encoding="utf-8")
    assert "let accessToken = null" in script
    assert 'fetch("/catalogo"' in script
    assert "localStorage" not in script
    assert "sessionStorage" not in script
    assert "document.cookie" not in script


@pytest.mark.parametrize(
    ("length", "expected"), [(14, 422), (15, 201), (128, 201), (129, 422)]
)
def test_password_boundaries_and_argon2id(
    client: TestClient, admin_engine: Engine, length: int, expected: int
) -> None:
    password = "a" * length
    response = client.post(
        "/register",
        json={"email": f"length-{length}@example.com", "password": password},
    )
    assert response.status_code == expected
    if expected == 201:
        with admin_engine.connect() as connection:
            password_hash = connection.scalar(
                text("SELECT password_hash FROM biblioteca.users WHERE email = :email"),
                {"email": f"length-{length}@example.com"},
            )
        assert password_hash.startswith("$argon2id$")
        assert PasswordManager().verify(password_hash, password)
        assert password not in password_hash


def test_duplicate_email_is_case_insensitive(client: TestClient) -> None:
    payload = {
        "email": "persona@example.com",
        "password": "una-contraseña-segura",
    }
    assert client.post("/register", json=payload).status_code == 201
    payload["email"] = "PERSONA@EXAMPLE.COM"
    response = client.post("/register", json=payload)
    assert response.status_code == 409


@pytest.mark.parametrize("email", ["persona@example.com", "nadie@example.com"])
def test_wrong_credentials_have_same_response(
    client: TestClient, register_user, email: str
) -> None:
    register_user("persona@example.com")
    response = client.post(
        "/login",
        json={"email": email, "password": "esta-clave-no-coincide"},
    )
    assert response.status_code == 401
    assert response.json() == {"detail": "Correo o contraseña incorrectos"}
    assert response.headers["www-authenticate"] == "Bearer"


def test_login_issues_hs256_token_for_thirty_minutes(
    client: TestClient, register_user
) -> None:
    user_id, email = register_user()
    response = client.post(
        "/login",
        json={"email": email, "password": "una-contraseña-segura"},
    )
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert jwt.get_unverified_header(token)["alg"] == "HS256"
    payload = jwt.decode(token, options={"verify_signature": False})
    assert payload["sub"] == str(user_id)
    assert payload["exp"] - payload["iat"] == 30 * 60


def test_openapi_documents_json_login_and_http_bearer(client: TestClient) -> None:
    schema = client.get("/openapi.json").json()

    assert schema["components"]["securitySchemes"]["BearerAuth"] == {
        "type": "http",
        "description": "Pegá el access_token devuelto por POST /login.",
        "scheme": "bearer",
        "bearerFormat": "JWT",
    }
    login = schema["paths"]["/login"]["post"]
    assert set(login["requestBody"]["content"]) == {"application/json"}
    assert "security" not in login
    assert schema["paths"]["/catalogo"]["get"]["security"] == [{"BearerAuth": []}]


def test_catalog_requires_valid_token_and_lists_active_books(
    client: TestClient, admin_engine: Engine, register_user
) -> None:
    missing = client.get("/catalogo")
    assert missing.status_code == 401
    assert missing.headers["www-authenticate"] == "Bearer"

    wrong_scheme = client.get(
        "/catalogo",
        headers={"Authorization": "Basic credenciales"},
    )
    assert wrong_scheme.status_code == 401
    assert wrong_scheme.headers["www-authenticate"] == "Bearer"

    _, email = register_user()
    token = client.post(
        "/login",
        json={"email": email, "password": "una-contraseña-segura"},
    ).json()["access_token"]
    with admin_engine.begin() as connection:
        editorial_id = connection.scalar(
            text(
                "INSERT INTO biblioteca.editorial (nombre) VALUES ('Sur') "
                "RETURNING id_editorial"
            )
        )
        book_id = connection.scalar(
            text(
                """
                INSERT INTO biblioteca.libro (titulo, isbn, id_editorial)
                VALUES ('Ficciones', '9780000000001', :editorial_id)
                RETURNING id_libro
                """
            ),
            {"editorial_id": editorial_id},
        )
        connection.execute(
            text(
                """
                INSERT INTO biblioteca.ejemplar
                    (id_libro, codigo_inventario, fecha_incorporacion, estado)
                VALUES (:book_id, 'INV-1', CURRENT_DATE, 'operativo')
                """
            ),
            {"book_id": book_id},
        )
    response = client.get("/catalogo", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json() == [
        {
            "id_libro": book_id,
            "titulo": "Ficciones",
            "isbn": "9780000000001",
            "editorial": "Sur",
            "disponible": True,
        }
    ]


def test_expired_and_tampered_tokens_are_rejected(client: TestClient, app) -> None:
    expired = app.state.tokens.issue(1, now=datetime.now(UTC) - timedelta(minutes=31))
    for token in (expired, f"{expired[:-1]}x"):
        response = client.get("/catalogo", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
