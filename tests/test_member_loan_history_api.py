"""Historial propio de préstamos (RB-02, RB-04 y RB-15)."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text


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
) -> tuple[str, int]:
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
    return login(client, active_email), socio_id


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


def create_catalog_reference(
    client: TestClient, token: str
) -> tuple[int, int]:
    headers = auth(token)
    publisher = client.post(
        "/admin/editoriales",
        json={"nombre": "Editorial Historial"},
        headers=headers,
    )
    assert publisher.status_code == 201, publisher.text
    author = client.post(
        "/admin/autores",
        json={"nombre": "Autora", "apellido": "Historial"},
        headers=headers,
    )
    assert author.status_code == 201, author.text
    return publisher.json()["id_editorial"], author.json()["id_autor"]


def create_book_and_inventory(
    client: TestClient,
    token: str,
    *,
    title: str,
    isbn: str,
    inventory_code: str,
    publisher_id: int,
    author_id: int,
    active_date: date,
) -> tuple[int, int]:
    headers = auth(token)
    book = client.post(
        "/admin/libros",
        json={
            "titulo": title,
            "isbn": isbn,
            "anio_publicacion": 2026,
            "id_editorial": publisher_id,
            "autores": [author_id],
        },
        headers=headers,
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
        headers=headers,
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


def test_members_only_see_their_own_complete_history(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    librarian_token, _, _ = bibliotecario_token
    active_date = operational_date(admin_engine)
    token_1, socio_1 = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "historial-uno@example.com",
    )
    token_2, socio_2 = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "historial-dos@example.com",
    )
    empty_token, _ = linked_account(
        client,
        admin_engine,
        register_user,
        seed_person,
        "historial-vacio@example.com",
    )
    publisher_id, author_id = create_catalog_reference(
        client, librarian_token
    )
    book_1, inventory_1 = create_book_and_inventory(
        client,
        librarian_token,
        title="Historia dada de baja",
        isbn="9780306406157",
        inventory_code="HIST-001",
        publisher_id=publisher_id,
        author_id=author_id,
        active_date=active_date,
    )
    _, inventory_2 = create_book_and_inventory(
        client,
        librarian_token,
        title="Historia pendiente",
        isbn="9783161484100",
        inventory_code="HIST-002",
        publisher_id=publisher_id,
        author_id=author_id,
        active_date=active_date,
    )
    _, inventory_3 = create_book_and_inventory(
        client,
        librarian_token,
        title="Historia de otro socio",
        isbn="9781861972712",
        inventory_code="HIST-003",
        publisher_id=publisher_id,
        author_id=author_id,
        active_date=active_date,
    )

    loan_1 = create_loan(
        client, librarian_token, socio_1, inventory_1, active_date
    )
    other_loan = create_loan(
        client, librarian_token, socio_2, inventory_3, active_date
    )
    loan_2 = create_loan(
        client, librarian_token, socio_1, inventory_2, active_date
    )
    returned = client.post(
        f"/admin/prestamos/{loan_1}/devolucion",
        headers=auth(librarian_token),
    )
    assert returned.status_code == 200, returned.text
    assert client.delete(
        f"/admin/ejemplares/{inventory_1}",
        headers=auth(librarian_token),
    ).status_code == 204
    assert client.delete(
        f"/admin/libros/{book_1}",
        headers=auth(librarian_token),
    ).status_code == 204

    response_1 = client.get("/me/prestamos", headers=auth(token_1))
    response_2 = client.get("/me/prestamos", headers=auth(token_2))
    empty = client.get("/me/prestamos", headers=auth(empty_token))

    assert response_1.status_code == 200
    assert response_2.status_code == 200
    assert [item["id_prestamo"] for item in response_1.json()] == [
        loan_2,
        loan_1,
    ]
    assert response_1.json() == [
        {
            "id_prestamo": loan_2,
            "titulo": "Historia pendiente",
            "fecha_prestamo": active_date.isoformat(),
            "fecha_vencimiento": active_date.isoformat(),
            "fecha_devolucion": None,
        },
        {
            "id_prestamo": loan_1,
            "titulo": "Historia dada de baja",
            "fecha_prestamo": active_date.isoformat(),
            "fecha_vencimiento": active_date.isoformat(),
            "fecha_devolucion": active_date.isoformat(),
        },
    ]
    assert [item["id_prestamo"] for item in response_2.json()] == [other_loan]
    assert empty.status_code == 200
    assert empty.json() == []


def test_member_loan_history_requires_a_linked_socio(
    client: TestClient,
    register_user,
) -> None:
    assert client.get("/me/prestamos").status_code == 401
    _, email = register_user("historial-sin-vinculo@example.com")

    response = client.get(
        "/me/prestamos",
        headers=auth(login(client, email)),
    )

    assert response.status_code == 403
    assert response.json() == {
        "detail": "La cuenta no tiene una ficha de socio vinculada"
    }
