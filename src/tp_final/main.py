"""Punto de entrada de la aplicación."""

import uvicorn

from tp_final.api import create_app


def main() -> None:
    """Ejecutar el servidor usando configuración del entorno.

    Precondiciones: ``DATABASE_URL`` y ``JWT_SECRET`` están configurados.
    Postcondiciones: Uvicorn queda atendiendo en ``127.0.0.1:8000``.
    """

    uvicorn.run(create_app(), host="127.0.0.1", port=8000)
