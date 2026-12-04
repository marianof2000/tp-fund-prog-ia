"""Consultas de solo lectura del catálogo."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from tp_final.schemas import CatalogItem

AVAILABLE_BOOK_SQL = """
    l.is_active = TRUE
    AND EXISTS (
        SELECT 1
        FROM biblioteca.ejemplar AS e
        WHERE e.id_libro = l.id_libro
          AND e.is_active = TRUE
          AND e.estado = 'operativo'
          AND NOT EXISTS (
              SELECT 1
              FROM biblioteca.prestamo AS p
              WHERE p.id_ejemplar = e.id_ejemplar
                AND p.fecha_devolucion IS NULL
          )
    )
"""

CATALOG_QUERY = text(
    f"""
    SELECT l.id_libro,
           l.titulo,
           l.isbn,
           ed.nombre AS editorial,
           ({AVAILABLE_BOOK_SQL}) AS disponible
    FROM biblioteca.libro AS l
    JOIN biblioteca.editorial AS ed ON ed.id_editorial = l.id_editorial
    WHERE l.is_active = TRUE
    ORDER BY l.titulo, l.id_libro
    """
)


class CatalogRepository:
    """Recuperar libros activos y su disponibilidad actual."""

    def list_active(self, session: Session) -> list[CatalogItem]:
        """Listar el catálogo público autenticado.

        Precondiciones: sesión activa con permiso de lectura.
        Postcondiciones: devuelve libros activos y disponibilidad actual.
        """

        rows = session.execute(CATALOG_QUERY).mappings()
        return [CatalogItem.model_validate(row) for row in rows]
