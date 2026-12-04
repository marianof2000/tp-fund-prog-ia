"""Reglas transaccionales de circulación (RB-07 y RB-11 a RB-15)."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tp_final.errors import (
    BookNotFoundError,
    InvalidLoanDueDateError,
    InventoryNotFoundError,
    InventoryUnavailableError,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    SocioNotFoundError,
)
from tp_final.repositories.admin_catalog import AdminCatalogRepository
from tp_final.repositories.circulation import CirculationRepository
from tp_final.schemas import LoanCreate, LoanResponse, MemberLoanHistoryItem


class CirculationService:
    """Coordinar disponibilidad, bloqueos y escrituras de préstamos."""

    def __init__(
        self,
        repository: CirculationRepository,
        catalog_repository: AdminCatalogRepository,
    ) -> None:
        """Inicializar el servicio de circulación.

        Precondiciones: ambos repositorios implementan sus contratos de persistencia.
        Postcondiciones: el servicio conserva las dependencias recibidas.
        """
        self._repository = repository
        self._catalog_repository = catalog_repository

    def create_loan(
        self,
        session: Session,
        body: LoanCreate,
        librarian_id: int,
    ) -> LoanResponse:
        """Registrar un préstamo pendiente (RB-07 y RB-11 a RB-14).

        Precondiciones: socio, ejemplar y bibliotecario fueron identificados.
        Postcondiciones: confirma un único préstamo disponible o revierte el cambio.
        """
        try:
            if not self._repository.socio_exists(session, body.id_socio):
                raise SocioNotFoundError
            book_id = self._inventory_book_id(session, body.id_ejemplar)
            book_active = self._catalog_repository.book_activity_for_update(
                session, book_id
            )
            if book_active is None:
                raise BookNotFoundError
            inventory = self._catalog_repository.inventory_for_update(
                session, body.id_ejemplar
            )
            if inventory is None:
                raise InventoryNotFoundError
            if (
                not book_active
                or not inventory.is_active
                or inventory.estado != "operativo"
                or self._catalog_repository.has_pending_loans(
                    session, [body.id_ejemplar]
                )
            ):
                raise InventoryUnavailableError
            if body.fecha_vencimiento < self._repository.operational_date(
                session
            ):
                raise InvalidLoanDueDateError
            loan = self._repository.add_loan(
                session,
                socio_id=body.id_socio,
                inventory_id=body.id_ejemplar,
                librarian_id=librarian_id,
                due_date=body.fecha_vencimiento,
            )
            session.commit()
            return loan
        except IntegrityError as error:
            session.rollback()
            if _constraint_name(error) == "uq_prestamo_ejemplar_pendiente":
                raise InventoryUnavailableError from error
            raise
        except Exception:
            session.rollback()
            raise

    def list_member_loans(
        self, session: Session, socio_id: int
    ) -> list[MemberLoanHistoryItem]:
        """Consultar el historial del socio autenticado (RB-02/RB-04/RB-15).

        Precondiciones: ``socio_id`` proviene del vínculo vigente de la cuenta.
        Postcondiciones: devuelve solo préstamos del socio sin modificar la base.
        """

        return self._repository.list_member_loans(session, socio_id)

    def return_loan(self, session: Session, loan_id: int) -> LoanResponse:
        """Registrar la devolución única de un préstamo.

        Precondiciones: ``loan_id`` es un identificador validado.
        Postcondiciones: confirma la primera devolución o informa 404/409 y revierte.
        """
        try:
            inventory_id = self._repository.loan_inventory_id(session, loan_id)
            if inventory_id is None:
                raise LoanNotFoundError
            book_id = self._inventory_book_id(session, inventory_id)
            if self._catalog_repository.book_activity_for_update(
                session, book_id
            ) is None:
                raise BookNotFoundError
            if self._catalog_repository.inventory_for_update(
                session, inventory_id
            ) is None:
                raise InventoryNotFoundError

            loan = self._repository.return_pending_loan(session, loan_id)
            if loan is None:
                if self._repository.loan_exists(session, loan_id):
                    raise LoanAlreadyReturnedError
                raise LoanNotFoundError
            session.commit()
            return loan
        except Exception:
            session.rollback()
            raise

    def _inventory_book_id(self, session: Session, inventory_id: int) -> int:
        """Exigir el libro asociado a un ejemplar.

        Precondiciones: ``inventory_id`` identifica potencialmente un ejemplar.
        Postcondiciones: devuelve ``id_libro`` o eleva ``InventoryNotFoundError``.
        """
        book_id = self._catalog_repository.inventory_book_id(
            session, inventory_id
        )
        if book_id is None:
            raise InventoryNotFoundError
        return book_id


def _constraint_name(error: IntegrityError) -> str | None:
    """Extraer el nombre de una restricción PostgreSQL.

    Precondiciones: ``error`` proviene de una operación de integridad.
    Postcondiciones: devuelve el nombre informado o ``None`` si no está disponible.
    """
    diagnostic = getattr(error.orig, "diag", None)
    return getattr(diagnostic, "constraint_name", None)
