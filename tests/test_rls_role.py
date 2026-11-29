"""Verificación de permisos y RLS usando el rol real de FastAPI."""

import pytest
from sqlalchemy import Engine, text
from sqlalchemy.exc import ProgrammingError


def test_fastapi_role_has_rls_without_bypass(app_engine: Engine) -> None:
    with app_engine.connect() as connection:
        role = connection.execute(
            text(
                """
                SELECT current_user, rolsuper, rolbypassrls
                FROM pg_roles
                WHERE rolname = current_user
                """
            )
        ).one()
        assert role == ("fastapi_app", False, False)
        tables_without_rls = connection.scalar(
            text(
                """
                SELECT count(*)
                FROM pg_class AS c
                JOIN pg_namespace AS n ON n.oid = c.relnamespace
                WHERE n.nspname = 'biblioteca'
                  AND c.relkind = 'r'
                  AND NOT c.relrowsecurity
                """
            )
        )
        assert tables_without_rls == 0


def test_fastapi_role_cannot_delete_or_assign_bibliotecario(
    app_engine: Engine,
) -> None:
    with app_engine.connect() as connection:
        with pytest.raises(ProgrammingError):
            connection.execute(text("DELETE FROM biblioteca.users"))
        connection.rollback()
        with pytest.raises(ProgrammingError):
            connection.execute(
                text("UPDATE biblioteca.users SET id_bibliotecario = NULL")
            )
