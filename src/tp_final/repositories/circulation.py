"""Persistencia transaccional de préstamos y devoluciones."""

from datetime import date

from sqlalchemy import Date, cast, func, insert, select, update
from sqlalchemy.orm import Session

from tp_final.models import Prestamo, Socio
from tp_final.schemas import LoanResponse

OPERATIONAL_TIME_ZONE = "America/Argentina/Buenos_Aires"


def _operational_date():
    return cast(
        func.timezone(OPERATIONAL_TIME_ZONE, func.current_timestamp()),
        Date,
    )


class CirculationRepository:
    """Ejecutar escrituras compatibles con los grants y RLS de 006."""

    def socio_exists(self, session: Session, socio_id: int) -> bool:
        statement = select(Socio.id_persona).where(
            Socio.id_persona == socio_id
        )
        return session.scalar(statement) is not None

    def operational_date(self, session: Session) -> date:
        value = session.scalar(select(_operational_date()))
        if not isinstance(value, date):
            raise RuntimeError("PostgreSQL no devolvió la fecha operativa")
        return value

    def add_loan(
        self,
        session: Session,
        *,
        socio_id: int,
        inventory_id: int,
        librarian_id: int,
        due_date: date,
    ) -> LoanResponse:
        statement = (
            insert(Prestamo)
            .values(
                id_socio=socio_id,
                id_ejemplar=inventory_id,
                id_bibliotecario=librarian_id,
                fecha_prestamo=_operational_date(),
                fecha_vencimiento_inicial=due_date,
                fecha_vencimiento_actual=due_date,
            )
            .returning(*Prestamo.__table__.columns)
        )
        row = session.execute(statement).one()
        return LoanResponse.model_validate(row._mapping)

    def loan_inventory_id(
        self, session: Session, loan_id: int
    ) -> int | None:
        statement = select(Prestamo.id_ejemplar).where(
            Prestamo.id_prestamo == loan_id
        )
        return session.scalar(statement)

    def return_pending_loan(
        self, session: Session, loan_id: int
    ) -> LoanResponse | None:
        statement = (
            update(Prestamo)
            .where(
                Prestamo.id_prestamo == loan_id,
                Prestamo.fecha_devolucion.is_(None),
            )
            .values(fecha_devolucion=_operational_date())
            .returning(*Prestamo.__table__.columns)
        )
        row = session.execute(statement).one_or_none()
        if row is None:
            return None
        return LoanResponse.model_validate(row._mapping)

    def loan_exists(self, session: Session, loan_id: int) -> bool:
        statement = select(Prestamo.id_prestamo).where(
            Prestamo.id_prestamo == loan_id
        )
        return session.scalar(statement) is not None
