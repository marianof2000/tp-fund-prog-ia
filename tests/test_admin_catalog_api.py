"""Casos de aceptación del primer bloque administrativo de catálogo."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from tp_final.repositories.admin_catalog import AdminCatalogRepository
from tp_final.schemas import BookWrite
from tp_final.services.admin_catalog import AdminCatalogService


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_references(
    client: TestClient, token: str
) -> tuple[int, list[int]]:
    publisher = client.post(
        "/admin/editoriales",
        json={"nombre": "Editorial de prueba"},
        headers=auth(token),
    )
    assert publisher.status_code == 201, publisher.text
    author_ids = []
    for nombre, apellido in (("Ada", "Lovelace"), ("Jorge", "Borges")):
        response = client.post(
            "/admin/autores",
            json={"nombre": nombre, "apellido": apellido},
            headers=auth(token),
        )
        assert response.status_code == 201, response.text
        author_ids.append(response.json()["id_autor"])
    return publisher.json()["id_editorial"], author_ids


def book_payload(publisher_id: int, author_ids: list[int]) -> dict:
    return {
        "titulo": "Estructuras de prueba",
        "isbn": "0-306-40615-2",
        "anio_publicacion": 1970,
        "id_editorial": publisher_id,
        "autores": author_ids,
    }


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/admin/autores"),
        ("post", "/admin/editoriales"),
        ("post", "/admin/libros"),
    ],
)
def test_admin_routes_require_a_token(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, path, json={})
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_regular_account_cannot_manage_catalog(
    client: TestClient, register_user
) -> None:
    _, email = register_user()
    token = client.post(
        "/login",
        json={"email": email, "password": "una-contraseña-segura"},
    ).json()["access_token"]
    response = client.post(
        "/admin/autores",
        json={"nombre": "Ada", "apellido": "Lovelace"},
        headers=auth(token),
    )
    assert response.status_code == 403


def test_homonyms_can_be_created_and_found(
    client: TestClient, bibliotecario_token
) -> None:
    token, _, _ = bibliotecario_token
    for _ in range(2):
        assert client.post(
            "/admin/autores",
            json={"nombre": "Ana", "apellido": "Pérez"},
            headers=auth(token),
        ).status_code == 201
        assert client.post(
            "/admin/editoriales",
            json={"nombre": "Sur"},
            headers=auth(token),
        ).status_code == 201

    authors = client.get(
        "/admin/autores", params={"q": "Pérez"}, headers=auth(token)
    )
    publishers = client.get(
        "/admin/editoriales", params={"q": "Sur"}, headers=auth(token)
    )
    assert authors.status_code == publishers.status_code == 200
    assert len(authors.json()) == len(publishers.json()) == 2


def test_create_list_detail_and_edit_book_with_ordered_authors(
    client: TestClient, bibliotecario_token
) -> None:
    token, _, _ = bibliotecario_token
    publisher_id, author_ids = create_references(client, token)
    created = client.post(
        "/admin/libros",
        json=book_payload(publisher_id, author_ids),
        headers=auth(token),
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["isbn"] == "9780306406157"
    assert body["is_active"] is True
    assert body["deleted_at"] is None
    assert [(item["id_autor"], item["orden_autoria"]) for item in body["autores"]] == [
        (author_ids[0], 1),
        (author_ids[1], 2),
    ]

    book_id = body["id_libro"]
    detail = client.get(f"/admin/libros/{book_id}", headers=auth(token))
    filtered = client.get(
        "/admin/libros",
        params={"isbn": "978-0-306-40615-7"},
        headers=auth(token),
    )
    assert detail.json() == body
    assert filtered.json() == [body]

    payload = book_payload(publisher_id, list(reversed(author_ids)))
    payload.update(
        titulo="Estructuras corregidas",
        isbn="978-3-16-148410-0",
        anio_publicacion=None,
    )
    edited = client.put(
        f"/admin/libros/{book_id}", json=payload, headers=auth(token)
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["isbn"] == "9783161484100"
    assert [item["id_autor"] for item in edited.json()["autores"]] == list(
        reversed(author_ids)
    )


@pytest.mark.parametrize(
    "isbn",
    ["0-306-40615-3", "9780306406158", "ISBN 9780306406157"],
)
def test_invalid_isbn_is_rejected_in_body_and_filter(
    client: TestClient, bibliotecario_token, isbn: str
) -> None:
    token, _, _ = bibliotecario_token
    publisher_id, author_ids = create_references(client, token)
    payload = book_payload(publisher_id, author_ids)
    payload["isbn"] = isbn
    assert client.post(
        "/admin/libros", json=payload, headers=auth(token)
    ).status_code == 422
    assert client.get(
        "/admin/libros", params={"isbn": isbn}, headers=auth(token)
    ).status_code == 422


@pytest.mark.parametrize("authors", [[], [1, 1], [0]])
def test_invalid_author_lists_are_rejected(
    client: TestClient, bibliotecario_token, authors: list[int]
) -> None:
    token, _, _ = bibliotecario_token
    publisher_id, _ = create_references(client, token)
    payload = book_payload(publisher_id, authors)
    assert client.post(
        "/admin/libros", json=payload, headers=auth(token)
    ).status_code == 422


def test_equivalent_and_inactive_isbn_remain_duplicate(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
) -> None:
    token, _, _ = bibliotecario_token
    publisher_id, author_ids = create_references(client, token)
    payload = book_payload(publisher_id, author_ids)
    first = client.post("/admin/libros", json=payload, headers=auth(token))
    assert first.status_code == 201

    payload["isbn"] = "9780306406157"
    assert client.post(
        "/admin/libros", json=payload, headers=auth(token)
    ).status_code == 409
    with admin_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE biblioteca.libro "
                "SET is_active = FALSE, deleted_at = CURRENT_TIMESTAMP "
                "WHERE id_libro = :book_id"
            ),
            {"book_id": first.json()["id_libro"]},
        )
    assert client.post(
        "/admin/libros", json=payload, headers=auth(token)
    ).status_code == 409


class FailingAuthorLinksRepository(AdminCatalogRepository):
    """Persistir una asociación y simular el fallo de la siguiente."""

    def add_author_links(self, session, book_id, author_ids) -> None:
        super().add_author_links(session, book_id, author_ids[:1])
        raise RuntimeError("fallo simulado al guardar autorías")


def test_create_book_rolls_back_after_partial_author_write(
    app,
    admin_engine: Engine,
    bibliotecario_token,
    client: TestClient,
) -> None:
    token, _, _ = bibliotecario_token
    publisher_id, author_ids = create_references(client, token)
    service = AdminCatalogService(FailingAuthorLinksRepository())
    body = BookWrite.model_validate(book_payload(publisher_id, author_ids))

    with app.state.session_factory() as session:
        with pytest.raises(RuntimeError):
            service.create_book(session, body)

    with admin_engine.connect() as connection:
        assert connection.scalar(
            text("SELECT count(*) FROM biblioteca.libro WHERE isbn = :isbn"),
            {"isbn": body.isbn},
        ) == 0
        link_count = connection.scalar(
            text("SELECT count(*) FROM biblioteca.libro_autor")
        )
        assert link_count == 0


def test_edit_book_rolls_back_fields_and_authors(
    app,
    admin_engine: Engine,
    bibliotecario_token,
    client: TestClient,
) -> None:
    token, _, _ = bibliotecario_token
    publisher_id, author_ids = create_references(client, token)
    original = client.post(
        "/admin/libros",
        json=book_payload(publisher_id, author_ids),
        headers=auth(token),
    ).json()
    replacement = book_payload(publisher_id, list(reversed(author_ids)))
    replacement.update(titulo="No debe quedar", isbn="9783161484100")
    service = AdminCatalogService(FailingAuthorLinksRepository())

    with app.state.session_factory() as session:
        with pytest.raises(RuntimeError):
            service.update_book(
                session,
                original["id_libro"],
                BookWrite.model_validate(replacement),
            )

    with admin_engine.connect() as connection:
        book = connection.execute(
            text(
                "SELECT titulo, isbn FROM biblioteca.libro "
                "WHERE id_libro = :book_id"
            ),
            {"book_id": original["id_libro"]},
        ).one()
        links = connection.execute(
            text(
                "SELECT id_autor, orden_autoria FROM biblioteca.libro_autor "
                "WHERE id_libro = :book_id ORDER BY orden_autoria"
            ),
            {"book_id": original["id_libro"]},
        ).all()
    assert book == ("Estructuras de prueba", "9780306406157")
    assert links == [(author_ids[0], 1), (author_ids[1], 2)]
