"""Integración HTTP de favoritos y recomendaciones (RB-02, RB-04, RB-18 a RB-20)."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, event, text

from tp_final.api import create_app
from tp_final.config import Settings

TEST_SECRET = "test-secret-with-at-least-thirty-two-bytes"


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def login(client: TestClient, email: str) -> str:
    response = client.post(
        "/login",
        json={
            "email": email,
            "password": "una-contraseña-segura",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def linked_account(
    client: TestClient,
    admin_engine: Engine,
    register_user,
    seed_person,
    email: str,
) -> tuple[str, int, int]:
    user_id, active_email = register_user(email)
    socio_id = seed_person("socio")
    with admin_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE biblioteca.users SET id_socio = :socio_id "
                "WHERE id_user = :user_id"
            ),
            {"socio_id": socio_id, "user_id": user_id},
        )
    return login(client, active_email), user_id, socio_id


def create_author(client: TestClient, token: str, name: str, surname: str) -> int:
    response = client.post(
        "/admin/autores",
        json={"nombre": name, "apellido": surname},
        headers=auth(token),
    )
    assert response.status_code == 201, response.text
    return response.json()["id_autor"]


def operational_date(admin_engine: Engine) -> date:
    with admin_engine.connect() as connection:
        value = connection.scalar(
            text(
                "SELECT (CURRENT_TIMESTAMP AT TIME ZONE "
                "'America/Argentina/Buenos_Aires')::date"
            )
        )
    assert isinstance(value, date)
    return value


def create_book_with_inventory(
    client: TestClient,
    token: str,
    *,
    title: str,
    isbn: str,
    publisher_id: int,
    author_ids: list[int],
    inventory_code: str,
    active_date: date,
) -> tuple[int, int]:
    book = client.post(
        "/admin/libros",
        json={
            "titulo": title,
            "isbn": isbn,
            "anio_publicacion": 2026,
            "id_editorial": publisher_id,
            "autores": author_ids,
        },
        headers=auth(token),
    )
    assert book.status_code == 201, book.text
    book_id = book.json()["id_libro"]
    inventory = client.post(
        f"/admin/libros/{book_id}/ejemplares",
        json={
            "codigo_inventario": inventory_code,
            "fecha_incorporacion": active_date.isoformat(),
            "estado": "operativo",
        },
        headers=auth(token),
    )
    assert inventory.status_code == 201, inventory.text
    return book_id, inventory.json()["id_ejemplar"]


def create_loan(
    client: TestClient,
    token: str,
    socio_id: int,
    inventory_id: int,
    active_date: date,
) -> int:
    response = client.post(
        "/admin/prestamos",
        json={
            "id_socio": socio_id,
            "id_ejemplar": inventory_id,
            "fecha_vencimiento": active_date.isoformat(),
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.text
    return response.json()["id_prestamo"]


def return_loan(client: TestClient, token: str, loan_id: int) -> None:
    response = client.post(
        f"/admin/prestamos/{loan_id}/devolucion",
        headers=auth(token),
    )
    assert response.status_code == 200, response.text


def test_authenticated_author_search_reuses_admin_pagination(
    client: TestClient,
    bibliotecario_token,
    register_user,
) -> None:
    librarian_token, _, _ = bibliotecario_token
    create_author(client, librarian_token, "Jorge", "Borges")
    create_author(client, librarian_token, "Adolfo", "Bioy Casares")
    create_author(client, librarian_token, "Silvina", "Ocampo")
    _, email = register_user("lector-autores@example.com")
    headers = auth(login(client, email))

    assert client.get("/autores").status_code == 401
    search = client.get("/autores", params={"q": "borg"}, headers=headers)
    assert search.status_code == 200
    assert [(item["nombre"], item["apellido"]) for item in search.json()] == [
        ("Jorge", "Borges")
    ]
    paged = client.get(
        "/autores",
        params={"limit": 1, "offset": 1},
        headers=headers,
    )
    assert paged.status_code == 200
    assert len(paged.json()) == 1
    assert paged.json()[0]["apellido"] == "Borges"


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("get", "/me/autores-favoritos"),
        ("post", "/me/autores-favoritos/1"),
        ("delete", "/me/autores-favoritos/1"),
        ("get", "/me/recomendaciones"),
    ],
)
def test_me_routes_require_a_linked_socio(
    client: TestClient,
    register_user,
    method: str,
    path: str,
) -> None:
    _, email = register_user("sin-vinculo@example.com")
    response = client.request(method, path, headers=auth(login(client, email)))
    assert response.status_code == 403
    assert response.json() == {
        "detail": "La cuenta no tiene una ficha de socio vinculada"
    }


def test_favorites_are_unique_idempotent_and_isolated(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    librarian_token, _, _ = bibliotecario_token
    author_1 = create_author(client, librarian_token, "Autora", "Primera")
    author_2 = create_author(client, librarian_token, "Autor", "Segundo")
    token_1, _, socio_1 = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "socio-uno@example.com",
    )
    token_2, _, socio_2 = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "socio-dos@example.com",
    )

    created = client.post(
        f"/me/autores-favoritos/{author_1}", headers=auth(token_1)
    )
    assert created.status_code == 201
    assert created.json()["id_autor"] == author_1
    assert client.post(
        f"/me/autores-favoritos/{author_1}", headers=auth(token_1)
    ).status_code == 409
    assert client.post(
        f"/me/autores-favoritos/{author_2}", headers=auth(token_2)
    ).status_code == 201

    assert [
        item["id_autor"]
        for item in client.get(
            "/me/autores-favoritos", headers=auth(token_1)
        ).json()
    ] == [author_1]
    assert [
        item["id_autor"]
        for item in client.get(
            "/me/autores-favoritos", headers=auth(token_2)
        ).json()
    ] == [author_2]

    assert client.delete(
        f"/me/autores-favoritos/{author_2}", headers=auth(token_1)
    ).status_code == 204
    assert client.get(
        "/me/autores-favoritos", headers=auth(token_2)
    ).json()[0]["id_autor"] == author_2

    for _ in range(2):
        assert client.delete(
            f"/me/autores-favoritos/{author_1}", headers=auth(token_1)
        ).status_code == 204

    assert client.post(
        "/me/autores-favoritos/999999", headers=auth(token_1)
    ).status_code == 404
    assert client.delete(
        "/me/autores-favoritos/999999", headers=auth(token_1)
    ).status_code == 404

    with admin_engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT id_socio, id_autor, created_at IS NOT NULL "
                "FROM biblioteca.socio_autor_favorito ORDER BY id_socio"
            )
        ).all()
    assert rows == [(socio_2, author_2, True)]
    assert socio_1 != socio_2


def test_rls_context_is_cleared_when_one_connection_is_reused(
    client: TestClient,
    app_engine: Engine,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    librarian_token, _, _ = bibliotecario_token
    author_1 = create_author(client, librarian_token, "Uno", "Contexto")
    author_2 = create_author(client, librarian_token, "Dos", "Contexto")
    token_1, _, _ = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "contexto-uno@example.com",
    )
    token_2, _, _ = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "contexto-dos@example.com",
    )
    _, unlinked_email = register_user("contexto-sin-vinculo@example.com")
    unlinked_token = login(client, unlinked_email)

    assert client.post(
        f"/me/autores-favoritos/{author_1}", headers=auth(token_1)
    ).status_code == 201
    assert client.post(
        f"/me/autores-favoritos/{author_2}", headers=auth(token_2)
    ).status_code == 201

    database_url = app_engine.url.render_as_string(hide_password=False)
    single_engine = create_engine(
        database_url,
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
    )
    single_app = create_app(
        settings=Settings(DATABASE_URL=database_url, JWT_SECRET=TEST_SECRET),
        engine=single_engine,
    )
    checkout_ids: list[int] = []

    def remember_connection(dbapi_connection, _record, _proxy) -> None:
        checkout_ids.append(id(dbapi_connection))

    event.listen(single_engine, "checkout", remember_connection)
    try:
        with TestClient(single_app) as single_client:
            first = single_client.get(
                "/me/autores-favoritos", headers=auth(token_1)
            )
            second = single_client.get(
                "/me/autores-favoritos", headers=auth(token_2)
            )
            unlinked = single_client.get(
                "/me/autores-favoritos", headers=auth(unlinked_token)
            )
            second_again = single_client.get(
                "/me/autores-favoritos", headers=auth(token_2)
            )
    finally:
        event.remove(single_engine, "checkout", remember_connection)
        single_engine.dispose()

    assert [item["id_autor"] for item in first.json()] == [author_1]
    assert [item["id_autor"] for item in second.json()] == [author_2]
    assert unlinked.status_code == 403
    assert [item["id_autor"] for item in second_again.json()] == [author_2]
    assert checkout_ids
    assert len(set(checkout_ids)) == 1


def test_recommendations_follow_favorites_popularity_and_availability(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    librarian_token, _, _ = bibliotecario_token
    active_date = operational_date(admin_engine)
    reader_token, _, socio_id = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "recomendaciones@example.com",
    )
    favorite_1 = create_author(client, librarian_token, "Favorita", "Uno")
    favorite_2 = create_author(client, librarian_token, "Favorito", "Dos")
    other_author = create_author(client, librarian_token, "General", "Autor")
    publisher = client.post(
        "/admin/editoriales",
        json={"nombre": "Editorial Recomendaciones"},
        headers=auth(librarian_token),
    )
    assert publisher.status_code == 201
    publisher_id = publisher.json()["id_editorial"]
    favorite_book, favorite_inventory = create_book_with_inventory(
        client,
        librarian_token,
        title="Libro favorito",
        isbn="9780306406157",
        publisher_id=publisher_id,
        author_ids=[favorite_1, favorite_2],
        inventory_code="REC-001",
        active_date=active_date,
    )
    general_book, general_inventory = create_book_with_inventory(
        client,
        librarian_token,
        title="Libro general",
        isbn="9783161484100",
        publisher_id=publisher_id,
        author_ids=[other_author],
        inventory_code="REC-002",
        active_date=active_date,
    )

    historical_loan = create_loan(
        client,
        librarian_token,
        socio_id,
        favorite_inventory,
        active_date,
    )
    return_loan(client, librarian_token, historical_loan)

    general = client.get("/me/recomendaciones", headers=auth(reader_token))
    assert general.status_code == 200
    assert general.json()["criterio"] == "popularidad"
    assert general.json()["mensaje"] is None
    assert [item["id_libro"] for item in general.json()["libros"]] == [
        favorite_book,
        general_book,
    ]

    for author_id in (favorite_1, favorite_2):
        assert client.post(
            f"/me/autores-favoritos/{author_id}",
            headers=auth(reader_token),
        ).status_code == 201
    matched = client.get("/me/recomendaciones", headers=auth(reader_token))
    assert [item["id_libro"] for item in matched.json()["libros"]] == [
        favorite_book
    ]

    pending_favorite = create_loan(
        client,
        librarian_token,
        socio_id,
        favorite_inventory,
        active_date,
    )
    unavailable = client.get(
        "/me/recomendaciones", headers=auth(reader_token)
    )
    assert unavailable.json() == {
        "criterio": "autores_favoritos",
        "libros": [],
        "mensaje": (
            "En este momento no hay títulos disponibles "
            "de tus autores favoritos."
        ),
    }
    return_loan(client, librarian_token, pending_favorite)
    restored = client.get("/me/recomendaciones", headers=auth(reader_token))
    assert [item["id_libro"] for item in restored.json()["libros"]] == [
        favorite_book
    ]

    for author_id in (favorite_1, favorite_2):
        assert client.delete(
            f"/me/autores-favoritos/{author_id}",
            headers=auth(reader_token),
        ).status_code == 204
    create_loan(
        client,
        librarian_token,
        socio_id,
        favorite_inventory,
        active_date,
    )
    create_loan(
        client,
        librarian_token,
        socio_id,
        general_inventory,
        active_date,
    )
    empty_general = client.get(
        "/me/recomendaciones", headers=auth(reader_token)
    )
    assert empty_general.json() == {
        "criterio": "popularidad",
        "libros": [],
        "mensaje": None,
    }
