"""Validaciones de aplicación para informes administrativos."""

from datetime import date

from sqlalchemy.orm import Session

from tp_final.errors import InvalidActivityRangeError
from tp_final.repositories.reports import ReportRepository
from tp_final.schemas import ActivityReportItem


class ReportService:
    """Aplicar RB-16 antes de delegar la consulta analítica."""

    def __init__(self, repository: ReportRepository) -> None:
        """Inyectar la persistencia del informe.

        Precondiciones: ``repository`` está inicializado.
        Postcondiciones: el servicio queda listo sin consultar la base.
        """

        self._repository = repository

    def activity_by_book(
        self,
        session: Session,
        start_date: date,
        end_date: date,
    ) -> list[ActivityReportItem]:
        """Validar y generar el informe RB-16/RB-17.

        Precondiciones: sesión activa y dos fechas recibidas.
        Postcondiciones: devuelve el informe o rechaza un rango invertido.
        """

        if start_date > end_date:
            raise InvalidActivityRangeError
        return self._repository.activity_by_book(
            session, start_date, end_date
        )
