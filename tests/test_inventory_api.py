"""Casos RB-03 y RB-06 a RB-09 para inventario y baja lógica."""

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def create_book(
    client: TestClient,
    token: str,
    *,
    isbn: str = "9780306406157",
    title: str = "Libro de inventario",
) -> int:
    publisher = client.post(
        "/admin/editoriales",
        json={"nombre": "Editorial Inventario"},
        headers=auth(token),
    ).json()
    author = client.post(
        "/admin/autores",
        json={"nombre": "Autora", "apellido": "Inventario"},
        headers=auth(token),
    ).json()
    response = client.post(
        "/admin/libros",
        json={
            "titulo": title,
            "isbn": isbn,
            "anio_publicacion": 2026,
            "id_editorial": publisher["id_editorial"],
            "autores": [author["id_autor"]],
        },
        headers=auth(token),
    )
    assert response.status_code == 201, response.text
    return response.json()["id_libro"]


def inventory_payload(
    code: str = "INV-001", state: str = "operativo"
) -> dict[str, str]:
    return {
        "codigo_inventario": code,
        "fecha_incorporacion": "2026-11-29",
        "estado": state,
    }


def create_inventory(
    client: TestClient, token: str, book_id: int, code: str = "INV-001"
) -> dict:
    response = client.post(
        f"/admin/libros/{book_id}/ejemplares",
        json=inventory_payload(code),
        headers=auth(token),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_inventory_routes_require_bibliotecario(
    client: TestClient, register_user
) -> None:
    assert client.get("/admin/ejemplares").status_code == 401
    _, email = register_user()
    token = client.post(
        "/login",
        json={"email": email, "password": "una-contraseña-segura"},
    ).json()["access_token"]
    response = client.get("/admin/ejemplares", headers=auth(token))
    assert response.status_code == 403


def test_create_list_detail_and_edit_inventory_without_reassigning_book(
    client: TestClient, bibliotecario_token
) -> None:
    token, _, _ = bibliotecario_token
    book_id = create_book(client, token)
    other_book_id = create_book(
        client,
        token,
        isbn="9783161484100",
        title="Otro libro",
    )
    created = create_inventory(client, token, book_id)
    inventory_id = created["id_ejemplar"]
    assert created["libro"]["id_libro"] == book_id
    assert created["is_active"] is True
    assert created["deleted_at"] is None

    detail = client.get(
        f"/admin/ejemplares/{inventory_id}", headers=auth(token)
    )
    listed = client.get(
        "/admin/ejemplares",
        params={
            "id_libro": book_id,
            "estado": "operativo",
            "codigo_inventario": "INV-001",
        },
        headers=auth(token),
    )
    assert detail.json() == created
    assert listed.json() == [created]

    forbidden_body = inventory_payload("INV-002", "en_reparacion")
    forbidden_body["id_libro"] = other_book_id
    assert client.put(
        f"/admin/ejemplares/{inventory_id}",
        json=forbidden_body,
        headers=auth(token),
    ).status_code == 422

    edited = client.put(
        f"/admin/ejemplares/{inventory_id}",
        json=inventory_payload("INV-002", "en_reparacion"),
        headers=auth(token),
    )
    assert edited.status_code == 200, edited.text
    assert edited.json()["libro"]["id_libro"] == book_id
    assert edited.json()["codigo_inventario"] == "INV-002"
    assert edited.json()["estado"] == "en_reparacion"


def test_inventory_validation_and_duplicate_code_survives_deactivation(
    client: TestClient, bibliotecario_token
) -> None:
    token, _, _ = bibliotecario_token
    book_id = create_book(client, token)
    inventory = create_inventory(client, token, book_id)
    duplicate = client.post(
        f"/admin/libros/{book_id}/ejemplares",
        json=inventory_payload(),
        headers=auth(token),
    )
    assert duplicate.status_code == 409
    assert client.delete(
        f"/admin/ejemplares/{inventory['id_ejemplar']}", headers=auth(token)
    ).status_code == 204
    assert client.post(
        f"/admin/libros/{book_id}/ejemplares",
        json=inventory_payload(),
        headers=auth(token),
    ).status_code == 409
    assert client.post(
        f"/admin/libros/{book_id}/ejemplares",
        json=inventory_payload("INV-NEW", "descartado"),
        headers=auth(token),
    ).status_code == 422


def test_operations_under_inactive_book_follow_the_plan(
    client: TestClient, bibliotecario_token
) -> None:
    token, _, _ = bibliotecario_token
    book_id = create_book(client, token)
    editable = create_inventory(client, token, book_id, "INV-EDIT")
    active = create_inventory(client, token, book_id, "INV-ACTIVE")
    assert client.delete(
        f"/admin/libros/{book_id}", headers=auth(token)
    ).status_code == 204

    assert client.get(
        f"/admin/ejemplares/{editable['id_ejemplar']}", headers=auth(token)
    ).status_code == 200
    edited = client.put(
        f"/admin/ejemplares/{editable['id_ejemplar']}",
        json=inventory_payload("INV-CORRECTED", "en_reparacion"),
        headers=auth(token),
    )
    assert edited.status_code == 200
    assert edited.json()["libro"]["is_active"] is False
    assert client.delete(
        f"/admin/ejemplares/{editable['id_ejemplar']}", headers=auth(token)
    ).status_code == 204

    assert client.post(
        f"/admin/libros/{book_id}/ejemplares",
        json=inventory_payload("INV-BLOCKED"),
        headers=auth(token),
    ).status_code == 409
    for inventory_id in (editable["id_ejemplar"], active["id_ejemplar"]):
        response = client.post(
            f"/admin/ejemplares/{inventory_id}/restore", headers=auth(token)
        )
        assert response.status_code == 409


def test_book_and_inventory_transitions_are_idempotent_and_independent(
    client: TestClient, bibliotecario_token
) -> None:
    token, _, _ = bibliotecario_token
    book_id = create_book(client, token)
    inactive_inventory = create_inventory(client, token, book_id, "INV-INACTIVE")
    active_inventory = create_inventory(client, token, book_id, "INV-ACTIVE")
    inactive_id = inactive_inventory["id_ejemplar"]

    assert client.delete(
        f"/admin/ejemplares/{inactive_id}", headers=auth(token)
    ).status_code == 204
    first_deleted_at = client.get(
        f"/admin/ejemplares/{inactive_id}", headers=auth(token)
    ).json()["deleted_at"]
    assert first_deleted_at is not None
    assert client.delete(
        f"/admin/ejemplares/{inactive_id}", headers=auth(token)
    ).status_code == 204
    assert client.get(
        f"/admin/ejemplares/{inactive_id}", headers=auth(token)
    ).json()["deleted_at"] == first_deleted_at

    first_book_delete = client.delete(
        f"/admin/libros/{book_id}", headers=auth(token)
    )
    assert first_book_delete.status_code == 204
    book_deleted_at = client.get(
        f"/admin/libros/{book_id}", headers=auth(token)
    ).json()["deleted_at"]
    assert client.delete(
        f"/admin/libros/{book_id}", headers=auth(token)
    ).status_code == 204
    assert client.get(
        f"/admin/libros/{book_id}", headers=auth(token)
    ).json()["deleted_at"] == book_deleted_at

    restored_book = client.post(
        f"/admin/libros/{book_id}/restore", headers=auth(token)
    )
    assert restored_book.status_code == 200
    assert client.post(
        f"/admin/libros/{book_id}/restore", headers=auth(token)
    ).status_code == 200
    assert client.get(
        f"/admin/ejemplares/{inactive_id}", headers=auth(token)
    ).json()["is_active"] is False
    assert client.get(
        f"/admin/ejemplares/{active_inventory['id_ejemplar']}",
        headers=auth(token),
    ).json()["is_active"] is True

    assert client.post(
        f"/admin/ejemplares/{inactive_id}/restore", headers=auth(token)
    ).json()["is_active"] is True
    second_restore = client.post(
        f"/admin/ejemplares/{inactive_id}/restore", headers=auth(token)
    )
    assert second_restore.status_code == 200
    assert second_restore.json()["deleted_at"] is None


def test_pending_loan_blocks_inventory_and_book_deactivation(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    seed_person,
) -> None:
    token, _, bibliotecario_id = bibliotecario_token
    socio_id = seed_person("socio")
    book_id = create_book(client, token)
    inventory = create_inventory(client, token, book_id)
    with admin_engine.begin() as connection:
        loan_id = connection.scalar(
            text(
                """
                INSERT INTO biblioteca.prestamo (
                    id_socio, id_ejemplar, id_bibliotecario,
                    fecha_prestamo, fecha_vencimiento_inicial,
                    fecha_vencimiento_actual
                ) VALUES (
                    :socio, :inventory, :bibliotecario,
                    CURRENT_DATE, CURRENT_DATE, CURRENT_DATE
                ) RETURNING id_prestamo
                """
            ),
            {
                "socio": socio_id,
                "inventory": inventory["id_ejemplar"],
                "bibliotecario": bibliotecario_id,
            },
        )

    assert client.delete(
        f"/admin/ejemplares/{inventory['id_ejemplar']}", headers=auth(token)
    ).status_code == 409
    assert client.delete(
        f"/admin/libros/{book_id}", headers=auth(token)
    ).status_code == 409

    with admin_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE biblioteca.prestamo SET fecha_devolucion = CURRENT_DATE "
                "WHERE id_prestamo = :loan_id"
            ),
            {"loan_id": loan_id},
        )
    assert client.delete(
        f"/admin/ejemplares/{inventory['id_ejemplar']}", headers=auth(token)
    ).status_code == 204
    assert client.delete(
        f"/admin/libros/{book_id}", headers=auth(token)
    ).status_code == 204
    with admin_engine.connect() as connection:
        assert connection.scalar(
            text(
                "SELECT count(*) FROM biblioteca.prestamo "
                "WHERE id_prestamo = :loan_id"
            ),
            {"loan_id": loan_id},
        ) == 1


def test_catalog_reflects_inventory_and_book_transitions(
    client: TestClient, bibliotecario_token
) -> None:
    token, _, _ = bibliotecario_token
    headers = auth(token)
    book_id = create_book(client, token)

    def catalog() -> list[dict]:
        response = client.get("/catalogo", headers=headers)
        assert response.status_code == 200
        return response.json()

    assert catalog() == [
        {
            "id_libro": book_id,
            "titulo": "Libro de inventario",
            "isbn": "9780306406157",
            "editorial": "Editorial Inventario",
            "disponible": False,
        }
    ]
    inventory = create_inventory(client, token, book_id)
    assert catalog()[0]["disponible"] is True

    inventory_id = inventory["id_ejemplar"]
    for state, expected in (("en_reparacion", False), ("operativo", True)):
        response = client.put(
            f"/admin/ejemplares/{inventory_id}",
            json=inventory_payload(state=state),
            headers=headers,
        )
        assert response.status_code == 200
        assert catalog()[0]["disponible"] is expected

    assert client.delete(
        f"/admin/ejemplares/{inventory_id}", headers=headers
    ).status_code == 204
    assert catalog()[0]["disponible"] is False
    assert client.post(
        f"/admin/ejemplares/{inventory_id}/restore", headers=headers
    ).status_code == 200
    assert catalog()[0]["disponible"] is True

    assert client.delete(
        f"/admin/libros/{book_id}", headers=headers
    ).status_code == 204
    assert catalog() == []
    assert client.post(
        f"/admin/libros/{book_id}/restore", headers=headers
    ).status_code == 200
    assert catalog()[0]["disponible"] is True
