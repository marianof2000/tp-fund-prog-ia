"""Consultas analíticas de solo lectura (RB-16 y RB-17)."""

from datetime import date

from sqlalchemy import text
from sqlalchemy.orm import Session

from tp_final.schemas import ActivityReportItem

ACTIVITY_REPORT_QUERY = text(
    """
    SELECT l.id_libro,
           l.titulo,
           COUNT(p.id_prestamo) AS cantidad_prestamos
    FROM biblioteca.prestamo AS p
    JOIN biblioteca.ejemplar AS e
      ON e.id_ejemplar = p.id_ejemplar
    JOIN biblioteca.libro AS l
      ON l.id_libro = e.id_libro
    WHERE p.fecha_prestamo BETWEEN :fecha_desde AND :fecha_hasta
    GROUP BY l.id_libro, l.titulo
    ORDER BY cantidad_prestamos DESC, l.titulo ASC, l.id_libro ASC
    """
)


class ReportRepository:
    """Ejecutar informes con parámetros tipados sobre el historial completo."""

    def activity_by_book(
        self,
        session: Session,
        start_date: date,
        end_date: date,
    ) -> list[ActivityReportItem]:
        """Agrupar préstamos por libro en un rango inclusivo.

        Precondiciones: fechas ordenadas y sesión con permisos de lectura.
        Postcondiciones: devuelve el agregado ordenado, incluido historial.
        """

        rows = session.execute(
            ACTIVITY_REPORT_QUERY,
            {"fecha_desde": start_date, "fecha_hasta": end_date},
        ).mappings()
        return [ActivityReportItem.model_validate(row) for row in rows]
