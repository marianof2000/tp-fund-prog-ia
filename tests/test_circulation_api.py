"""Integración y concurrencia de circulación (RB-03 y RB-07 a RB-15)."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Barrier, Event, Lock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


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


def create_available_inventory(
    client: TestClient,
    token: str,
    active_date: date,
) -> tuple[int, int]:
    headers = auth(token)
    publisher = client.post(
        "/admin/editoriales",
        json={"nombre": "Editorial Circulación"},
        headers=headers,
    ).json()
    author = client.post(
        "/admin/autores",
        json={"nombre": "Autora", "apellido": "Circulación"},
        headers=headers,
    ).json()
    book_response = client.post(
        "/admin/libros",
        json={
            "titulo": "Libro de circulación",
            "isbn": "9780306406157",
            "anio_publicacion": 2026,
            "id_editorial": publisher["id_editorial"],
            "autores": [author["id_autor"]],
        },
        headers=headers,
    )
    assert book_response.status_code == 201, book_response.text
    book_id = book_response.json()["id_libro"]
    inventory_response = client.post(
        f"/admin/libros/{book_id}/ejemplares",
        json={
            "codigo_inventario": "CIRC-001",
            "fecha_incorporacion": active_date.isoformat(),
            "estado": "operativo",
        },
        headers=headers,
    )
    assert inventory_response.status_code == 201, inventory_response.text
    return book_id, inventory_response.json()["id_ejemplar"]


def loan_payload(
    socio_id: int, inventory_id: int, due_date: date
) -> dict[str, int | str]:
    return {
        "id_socio": socio_id,
        "id_ejemplar": inventory_id,
        "fecha_vencimiento": due_date.isoformat(),
    }


def test_loan_and_return_contracts_and_validation(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    seed_person,
) -> None:
    token, _, librarian_id = bibliotecario_token
    headers = auth(token)
    active_date = operational_date(admin_engine)
    socio_id = seed_person("socio")
    _, inventory_id = create_available_inventory(client, token, active_date)

    missing_socio = client.post(
        "/admin/prestamos",
        json=loan_payload(99999, inventory_id, active_date),
        headers=headers,
    )
    assert missing_socio.status_code == 404
    missing_inventory = client.post(
        "/admin/prestamos",
        json=loan_payload(socio_id, 99999, active_date),
        headers=headers,
    )
    assert missing_inventory.status_code == 404
    repair_body = {
        "codigo_inventario": "CIRC-001",
        "fecha_incorporacion": active_date.isoformat(),
        "estado": "en_reparacion",
    }
    assert client.put(
        f"/admin/ejemplares/{inventory_id}",
        json=repair_body,
        headers=headers,
    ).status_code == 200
    assert client.post(
        "/admin/prestamos",
        json=loan_payload(socio_id, inventory_id, active_date),
        headers=headers,
    ).status_code == 409
    repair_body["estado"] = "operativo"
    assert client.put(
        f"/admin/ejemplares/{inventory_id}",
        json=repair_body,
        headers=headers,
    ).status_code == 200
    invalid_due_date = client.post(
        "/admin/prestamos",
        json=loan_payload(
            socio_id, inventory_id, active_date - timedelta(days=1)
        ),
        headers=headers,
    )
    assert invalid_due_date.status_code == 422

    created = client.post(
        "/admin/prestamos",
        json=loan_payload(socio_id, inventory_id, active_date),
        headers=headers,
    )
    assert created.status_code == 201, created.text
    loan = created.json()
    assert loan == {
        "id_prestamo": loan["id_prestamo"],
        "id_socio": socio_id,
        "id_ejemplar": inventory_id,
        "id_bibliotecario": librarian_id,
        "fecha_prestamo": active_date.isoformat(),
        "fecha_vencimiento_inicial": active_date.isoformat(),
        "fecha_vencimiento_actual": active_date.isoformat(),
        "fecha_devolucion": None,
    }

    returned = client.post(
        f"/admin/prestamos/{loan['id_prestamo']}/devolucion",
        headers=headers,
    )
    assert returned.status_code == 200, returned.text
    assert returned.json()["fecha_devolucion"] == active_date.isoformat()
    assert client.post(
        f"/admin/prestamos/{loan['id_prestamo']}/devolucion",
        headers=headers,
    ).status_code == 409
    assert client.post(
        "/admin/prestamos/99999/devolucion", headers=headers
    ).status_code == 404


def test_regular_account_cannot_create_or_return_loans(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    librarian_token, _, _ = bibliotecario_token
    active_date = operational_date(admin_engine)
    socio_id = seed_person("socio")
    _, inventory_id = create_available_inventory(
        client, librarian_token, active_date
    )
    _, email = register_user("cuenta-comun@example.com")
    regular_token = client.post(
        "/login",
        json={"email": email, "password": "una-contraseña-segura"},
    ).json()["access_token"]

    assert client.post(
        "/admin/prestamos",
        json=loan_payload(socio_id, inventory_id, active_date),
        headers=auth(regular_token),
    ).status_code == 403
    loan = client.post(
        "/admin/prestamos",
        json=loan_payload(socio_id, inventory_id, active_date),
        headers=auth(librarian_token),
    ).json()
    assert client.post(
        f"/admin/prestamos/{loan['id_prestamo']}/devolucion",
        headers=auth(regular_token),
    ).status_code == 403


def test_two_simultaneous_loans_leave_one_pending(
    app,
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    seed_person,
) -> None:
    token, _, _ = bibliotecario_token
    active_date = operational_date(admin_engine)
    socio_id = seed_person("socio")
    _, inventory_id = create_available_inventory(client, token, active_date)
    start = Barrier(2)

    def create_loan() -> int:
        with TestClient(app) as concurrent_client:
            start.wait(timeout=5)
            response = concurrent_client.post(
                "/admin/prestamos",
                json=loan_payload(socio_id, inventory_id, active_date),
                headers=auth(token),
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: create_loan(), range(2)))

    assert sorted(statuses) == [201, 409]
    with admin_engine.connect() as connection:
        pending = connection.scalar(
            text(
                "SELECT count(*) FROM biblioteca.prestamo "
                "WHERE id_ejemplar = :inventory_id "
                "AND fecha_devolucion IS NULL"
            ),
            {"inventory_id": inventory_id},
        )
    assert pending == 1


@pytest.mark.parametrize(
    ("target", "first_operation"),
    [
        ("inventory", "loan"),
        ("inventory", "deactivate"),
        ("book", "loan"),
        ("book", "deactivate"),
    ],
)
def test_loan_and_deactivation_share_lock_order(
    app,
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    seed_person,
    monkeypatch,
    target: str,
    first_operation: str,
) -> None:
    token, _, _ = bibliotecario_token
    active_date = operational_date(admin_engine)
    socio_id = seed_person("socio")
    book_id, inventory_id = create_available_inventory(
        client, token, active_date
    )
    repository = app.state.admin_catalog_service._repository
    original_lock = repository.book_activity_for_update
    first_locked = Event()
    second_attempted = Event()
    release_first = Event()
    counter_lock = Lock()
    calls = 0

    def coordinated_lock(session, active_book_id):
        nonlocal calls
        with counter_lock:
            call_number = calls
            calls += 1
        if call_number == 0:
            result = original_lock(session, active_book_id)
            first_locked.set()
            assert release_first.wait(timeout=5)
            return result
        second_attempted.set()
        return original_lock(session, active_book_id)

    monkeypatch.setattr(
        repository, "book_activity_for_update", coordinated_lock
    )

    def request(operation: str) -> int:
        with TestClient(app) as concurrent_client:
            if operation == "loan":
                response = concurrent_client.post(
                    "/admin/prestamos",
                    json=loan_payload(socio_id, inventory_id, active_date),
                    headers=auth(token),
                )
            else:
                resource = (
                    f"/admin/ejemplares/{inventory_id}"
                    if target == "inventory"
                    else f"/admin/libros/{book_id}"
                )
                response = concurrent_client.delete(
                    resource, headers=auth(token)
                )
            return response.status_code

    second_operation = (
        "deactivate" if first_operation == "loan" else "loan"
    )
    with ThreadPoolExecutor(max_workers=2) as executor:
        first = executor.submit(request, first_operation)
        assert first_locked.wait(timeout=5)
        second = executor.submit(request, second_operation)
        assert second_attempted.wait(timeout=5)
        release_first.set()
        results = {
            first_operation: first.result(timeout=5),
            second_operation: second.result(timeout=5),
        }

    with admin_engine.connect() as connection:
        state = connection.execute(
            text(
                """
                SELECT l.is_active AS book_active,
                       e.is_active AS inventory_active,
                       (SELECT count(*) FROM biblioteca.prestamo p
                        WHERE p.id_ejemplar = e.id_ejemplar
                          AND p.fecha_devolucion IS NULL) AS pending
                FROM biblioteca.libro l
                JOIN biblioteca.ejemplar e ON e.id_libro = l.id_libro
                WHERE l.id_libro = :book_id
                  AND e.id_ejemplar = :inventory_id
                """
            ),
            {"book_id": book_id, "inventory_id": inventory_id},
        ).one()

    if first_operation == "loan":
        assert results == {"loan": 201, "deactivate": 409}
        assert state == (True, True, 1)
    elif target == "inventory":
        assert results == {"deactivate": 204, "loan": 409}
        assert state == (True, False, 0)
    else:
        assert results == {"deactivate": 204, "loan": 409}
        assert state == (False, True, 0)


def test_two_simultaneous_returns_modify_once(
    app,
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    seed_person,
) -> None:
    token, _, _ = bibliotecario_token
    active_date = operational_date(admin_engine)
    socio_id = seed_person("socio")
    _, inventory_id = create_available_inventory(client, token, active_date)
    loan = client.post(
        "/admin/prestamos",
        json=loan_payload(socio_id, inventory_id, active_date),
        headers=auth(token),
    ).json()
    start = Barrier(2)

    def return_loan() -> int:
        with TestClient(app) as concurrent_client:
            start.wait(timeout=5)
            response = concurrent_client.post(
                f"/admin/prestamos/{loan['id_prestamo']}/devolucion",
                headers=auth(token),
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        statuses = list(executor.map(lambda _: return_loan(), range(2)))

    assert sorted(statuses) == [200, 409]
    with admin_engine.connect() as connection:
        row = connection.execute(
            text(
                "SELECT fecha_devolucion FROM biblioteca.prestamo "
                "WHERE id_prestamo = :loan_id"
            ),
            {"loan_id": loan["id_prestamo"]},
        ).one()
    assert row.fecha_devolucion == active_date


def test_catalog_availability_follows_loan_and_return(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    seed_person,
) -> None:
    token, _, _ = bibliotecario_token
    headers = auth(token)
    active_date = operational_date(admin_engine)
    socio_id = seed_person("socio")
    book_id, inventory_id = create_available_inventory(
        client, token, active_date
    )

    def available() -> bool:
        response = client.get("/catalogo", headers=headers)
        assert response.status_code == 200
        item = next(
            item for item in response.json() if item["id_libro"] == book_id
        )
        return item["disponible"]

    assert available() is True
    loan = client.post(
        "/admin/prestamos",
        json=loan_payload(socio_id, inventory_id, active_date),
        headers=headers,
    )
    assert loan.status_code == 201, loan.text
    assert available() is False
    returned = client.post(
        f"/admin/prestamos/{loan.json()['id_prestamo']}/devolucion",
        headers=headers,
    )
    assert returned.status_code == 200, returned.text
    assert available() is True
