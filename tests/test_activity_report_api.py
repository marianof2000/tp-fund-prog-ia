"""Informe administrativo de actividad por libro (RB-03, RB-16 y RB-17)."""

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def seed_activity(
    admin_engine: Engine,
    socio_id: int,
    librarian_id: int,
) -> list[tuple[int, str]]:
    with admin_engine.begin() as connection:
        publisher_id = connection.scalar(
            text(
                "INSERT INTO biblioteca.editorial (nombre) "
                "VALUES ('Editorial Informes') RETURNING id_editorial"
            )
        )
        author_id = connection.scalar(
            text(
                "INSERT INTO biblioteca.autor (nombre, apellido) "
                "VALUES ('Autora', 'Informes') RETURNING id_autor"
            )
        )
        books: list[tuple[int, str]] = []
        book_specs = (
            ("Beta", "9780306406157"),
            ("Alfa", "9783161484100"),
            ("Alfa", "9781861972712"),
            ("Gamma", "9780134685991"),
        )
        for position, (title, isbn) in enumerate(book_specs, start=1):
            book_id = connection.scalar(
                text(
                    """
                    INSERT INTO biblioteca.libro
                        (titulo, isbn, id_editorial)
                    VALUES (:title, :isbn, :publisher_id)
                    RETURNING id_libro
                    """
                ),
                {
                    "title": title,
                    "isbn": isbn,
                    "publisher_id": publisher_id,
                },
            )
            connection.execute(
                text(
                    """
                    INSERT INTO biblioteca.libro_autor
                        (id_libro, id_autor, orden_autoria)
                    VALUES (:book_id, :author_id, 1)
                    """
                ),
                {"book_id": book_id, "author_id": author_id},
            )
            inventory_id = connection.scalar(
                text(
                    """
                    INSERT INTO biblioteca.ejemplar
                        (id_libro, codigo_inventario,
                         fecha_incorporacion, estado)
                    VALUES (:book_id, :inventory_code,
                            DATE '2025-12-01', 'operativo')
                    RETURNING id_ejemplar
                    """
                ),
                {
                    "book_id": book_id,
                    "inventory_code": f"INF-{position}",
                },
            )
            books.append((book_id, title))

            loan_dates: tuple[tuple[str, str | None], ...]
            if position == 1:
                loan_dates = (
                    ("2026-01-01", "2026-01-01"),
                    ("2026-01-31", "2026-02-01"),
                )
            elif position == 2:
                loan_dates = (
                    ("2026-01-10", "2026-01-11"),
                    ("2026-01-15", None),
                )
            elif position == 3:
                loan_dates = (
                    ("2026-01-11", "2026-01-12"),
                    ("2026-01-12", "2026-01-13"),
                )
            else:
                loan_dates = (
                    ("2025-12-31", "2026-01-01"),
                    ("2026-01-20", "2026-01-21"),
                )
            for loan_date, return_date in loan_dates:
                connection.execute(
                    text(
                        """
                        INSERT INTO biblioteca.prestamo (
                            id_socio, id_ejemplar, id_bibliotecario,
                            fecha_prestamo, fecha_vencimiento_inicial,
                            fecha_vencimiento_actual, fecha_devolucion
                        ) VALUES (
                            :socio_id, :inventory_id, :librarian_id,
                            CAST(:loan_date AS date), CAST(:loan_date AS date),
                            CAST(:loan_date AS date), CAST(:return_date AS date)
                        )
                        """
                    ),
                    {
                        "socio_id": socio_id,
                        "inventory_id": inventory_id,
                        "librarian_id": librarian_id,
                        "loan_date": loan_date,
                        "return_date": return_date,
                    },
                )

            if position == 4:
                connection.execute(
                    text(
                        """
                        UPDATE biblioteca.ejemplar
                        SET is_active = FALSE,
                            deleted_at = CURRENT_TIMESTAMP
                        WHERE id_ejemplar = :inventory_id
                        """
                    ),
                    {"inventory_id": inventory_id},
                )
                connection.execute(
                    text(
                        """
                        UPDATE biblioteca.libro
                        SET is_active = FALSE,
                            deleted_at = CURRENT_TIMESTAMP
                        WHERE id_libro = :book_id
                        """
                    ),
                    {"book_id": book_id},
                )
    return books


def test_activity_report_counts_boundaries_history_and_order(
    client: TestClient,
    admin_engine: Engine,
    app_engine: Engine,
    bibliotecario_token,
    seed_person,
) -> None:
    token, _, librarian_id = bibliotecario_token
    socio_id = seed_person("socio")
    books = seed_activity(admin_engine, socio_id, librarian_id)
    with app_engine.connect() as connection:
        assert connection.scalar(text("SELECT current_user")) == "fastapi_app"

    response = client.get(
        "/admin/informes/actividad",
        params={"fecha_desde": "2026-01-01", "fecha_hasta": "2026-01-31"},
        headers=auth(token),
    )

    assert response.status_code == 200, response.text
    assert response.json() == [
        {
            "id_libro": books[1][0],
            "titulo": "Alfa",
            "cantidad_prestamos": 2,
        },
        {
            "id_libro": books[2][0],
            "titulo": "Alfa",
            "cantidad_prestamos": 2,
        },
        {
            "id_libro": books[0][0],
            "titulo": "Beta",
            "cantidad_prestamos": 2,
        },
        {
            "id_libro": books[3][0],
            "titulo": "Gamma",
            "cantidad_prestamos": 1,
        },
    ]


def test_activity_report_empty_and_invalid_ranges(
    client: TestClient,
    bibliotecario_token,
) -> None:
    token, _, _ = bibliotecario_token
    headers = auth(token)
    empty = client.get(
        "/admin/informes/actividad",
        params={"fecha_desde": "2027-01-01", "fecha_hasta": "2027-01-31"},
        headers=headers,
    )
    assert empty.status_code == 200
    assert empty.json() == []

    inverted = client.get(
        "/admin/informes/actividad",
        params={"fecha_desde": "2027-02-01", "fecha_hasta": "2027-01-31"},
        headers=headers,
    )
    assert inverted.status_code == 422
    assert client.get(
        "/admin/informes/actividad", headers=headers
    ).status_code == 422


def test_activity_report_requires_bibliotecario(
    client: TestClient,
    register_user,
) -> None:
    _, email = register_user("informe-comun@example.com")
    token = client.post(
        "/login",
        json={"email": email, "password": "una-contraseña-segura"},
    ).json()["access_token"]
    response = client.get(
        "/admin/informes/actividad",
        params={"fecha_desde": "2026-01-01", "fecha_hasta": "2026-01-31"},
        headers=auth(token),
    )
    assert response.status_code == 403
