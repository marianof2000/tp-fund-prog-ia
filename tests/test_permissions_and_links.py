"""Casos RB-02 a RB-04, incluidos los dos escenarios concurrentes."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from fastapi.testclient import TestClient
from sqlalchemy import Engine, text


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_regular_account_cannot_link_socio(
    client: TestClient, register_user, seed_person
) -> None:
    user_id, email = register_user()
    socio_id = seed_person("socio")
    token = client.post(
        "/login",
        json={"email": email, "password": "una-contraseña-segura"},
    ).json()["access_token"]
    response = client.put(
        f"/admin/users/{user_id}/socio",
        json={"id_socio": socio_id},
        headers=auth(token),
    )
    assert response.status_code == 403


def test_bibliotecario_permission_is_resolved_from_current_link(
    client: TestClient,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    token, bibliotecario_user_id, _ = bibliotecario_token
    target_id, _ = register_user()
    socio_id = seed_person("socio")
    first = client.put(
        f"/admin/users/{target_id}/socio",
        json={"id_socio": socio_id},
        headers=auth(token),
    )
    assert first.status_code == 200

    with admin_engine.begin() as connection:
        connection.execute(
            text(
                "UPDATE biblioteca.users SET id_bibliotecario = NULL "
                "WHERE id_user = :user_id"
            ),
            {"user_id": bibliotecario_user_id},
        )
    another_user, _ = register_user()
    another_socio = seed_person("socio")
    second = client.put(
        f"/admin/users/{another_user}/socio",
        json={"id_socio": another_socio},
        headers=auth(token),
    )
    assert second.status_code == 403


def _concurrent_links(
    app,
    token: str,
    pairs: list[tuple[int, int]],
) -> list[int]:
    start = Barrier(len(pairs))

    def request_link(pair: tuple[int, int]) -> int:
        with TestClient(app) as concurrent_client:
            start.wait(timeout=5)
            response = concurrent_client.put(
                f"/admin/users/{pair[0]}/socio",
                json={"id_socio": pair[1]},
                headers=auth(token),
            )
            return response.status_code

    with ThreadPoolExecutor(max_workers=len(pairs)) as executor:
        return list(executor.map(request_link, pairs))


def test_concurrent_two_socios_for_same_account(
    app,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    token, _, _ = bibliotecario_token
    user_id, _ = register_user()
    socios = [seed_person("socio"), seed_person("socio")]
    statuses = _concurrent_links(
        app, token, [(user_id, socios[0]), (user_id, socios[1])]
    )
    assert sorted(statuses) == [200, 409]
    with admin_engine.connect() as connection:
        linked = connection.scalar(
            text("SELECT id_socio FROM biblioteca.users WHERE id_user = :id"),
            {"id": user_id},
        )
    assert linked in socios


def test_concurrent_same_socio_for_two_accounts(
    app,
    admin_engine: Engine,
    bibliotecario_token,
    register_user,
    seed_person,
) -> None:
    token, _, _ = bibliotecario_token
    users = [register_user()[0], register_user()[0]]
    socio_id = seed_person("socio")
    statuses = _concurrent_links(
        app, token, [(users[0], socio_id), (users[1], socio_id)]
    )
    assert sorted(statuses) == [200, 409]
    with admin_engine.connect() as connection:
        count = connection.scalar(
            text("SELECT count(*) FROM biblioteca.users WHERE id_socio = :id"),
            {"id": socio_id},
        )
    assert count == 1
