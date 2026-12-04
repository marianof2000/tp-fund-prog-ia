"""Reglas administrativas de catálogo e inventario (RB-03 y RB-05 a RB-10)."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tp_final.errors import (
    AuthorsNotFoundError,
    BookNotFoundError,
    DuplicateInventoryCodeError,
    DuplicateISBNError,
    InactiveBookError,
    InventoryNotFoundError,
    PendingLoanError,
    PublisherNotFoundError,
)
from tp_final.repositories.admin_catalog import AdminCatalogRepository
from tp_final.schemas import (
    AuthorCreate,
    AuthorResponse,
    BookResponse,
    BookWrite,
    InventoryResponse,
    InventoryWrite,
    PhysicalState,
    PublisherCreate,
    PublisherResponse,
)


class AdminCatalogService:
    """Coordinar validaciones y transacciones de autores, editoriales y libros."""

    def __init__(self, repository: AdminCatalogRepository) -> None:
        """Inicializar el servicio.

        Precondiciones: ``repository`` implementa la persistencia administrativa.
        Postcondiciones: el servicio conserva la dependencia recibida.
        """
        self._repository = repository

    def create_author(
        self, session: Session, body: AuthorCreate
    ) -> AuthorResponse:
        """Crear un autor.

        Precondiciones: ``body`` fue validado por el esquema de entrada.
        Postcondiciones: confirma y devuelve el autor, o revierte la transacción.
        """
        try:
            author = self._repository.add_author(session, body)
            session.commit()
            return author
        except Exception:
            session.rollback()
            raise

    def list_authors(
        self, session: Session, query: str | None, limit: int, offset: int
    ) -> list[AuthorResponse]:
        """Buscar autores con paginación.

        Precondiciones: ``limit`` y ``offset`` respetan el contrato HTTP.
        Postcondiciones: devuelve autores sin modificar la base.
        """
        return self._repository.list_authors(session, query, limit, offset)

    def create_publisher(
        self, session: Session, body: PublisherCreate
    ) -> PublisherResponse:
        """Crear una editorial.

        Precondiciones: ``body`` fue validado por el esquema de entrada.
        Postcondiciones: confirma y devuelve la editorial, o revierte la transacción.
        """
        try:
            publisher = self._repository.add_publisher(session, body)
            session.commit()
            return publisher
        except Exception:
            session.rollback()
            raise

    def list_publishers(
        self, session: Session, query: str | None, limit: int, offset: int
    ) -> list[PublisherResponse]:
        """Buscar editoriales con paginación.

        Precondiciones: ``limit`` y ``offset`` respetan el contrato HTTP.
        Postcondiciones: devuelve editoriales sin modificar la base.
        """
        return self._repository.list_publishers(session, query, limit, offset)

    def create_book(self, session: Session, body: BookWrite) -> BookResponse:
        """Crear un libro y sus autorías en una transacción.

        Precondiciones: el ISBN y la lista ordenada de autores fueron validados.
        Postcondiciones: confirma el agregado completo o revierte todo cambio.
        """
        try:
            self._validate_references(session, body)
            book_id = self._repository.add_book(session, body)
            self._repository.add_author_links(session, book_id, body.autores)
            book = self._required_book(session, book_id)
            session.commit()
            return book
        except IntegrityError as error:
            session.rollback()
            if _constraint_name(error) == "libro_isbn_key":
                raise DuplicateISBNError from error
            raise
        except Exception:
            session.rollback()
            raise

    def list_books(
        self,
        session: Session,
        *,
        is_active: bool | None,
        isbn: str | None,
        query: str | None,
        publisher_id: int | None,
        limit: int,
        offset: int,
    ) -> list[BookResponse]:
        """Listar libros que satisfacen los filtros administrativos.

        Precondiciones: los filtros y la paginación fueron validados.
        Postcondiciones: devuelve detalles sin modificar la base.
        """
        book_ids = self._repository.list_book_ids(
            session,
            is_active=is_active,
            isbn=isbn,
            query=query,
            publisher_id=publisher_id,
            limit=limit,
            offset=offset,
        )
        return [self._required_book(session, book_id) for book_id in book_ids]

    def get_book(self, session: Session, book_id: int) -> BookResponse:
        """Obtener un libro por identificador.

        Precondiciones: ``book_id`` es un entero positivo validado por FastAPI.
        Postcondiciones: devuelve el libro o eleva ``BookNotFoundError``.
        """
        return self._required_book(session, book_id)

    def update_book(
        self, session: Session, book_id: int, body: BookWrite
    ) -> BookResponse:
        """Editar un libro y reemplazar sus autorías atómicamente.

        Precondiciones: el libro existe y ``body`` cumple el contrato de escritura.
        Postcondiciones: confirma todos los cambios o revierte la transacción.
        """
        try:
            if self._repository.book_for_update(session, book_id) is None:
                raise BookNotFoundError
            self._validate_references(session, body)
            self._repository.update_book(session, book_id, body)
            self._repository.replace_author_links(session, book_id, body.autores)
            book = self._required_book(session, book_id)
            session.commit()
            return book
        except IntegrityError as error:
            session.rollback()
            if _constraint_name(error) == "libro_isbn_key":
                raise DuplicateISBNError from error
            raise
        except Exception:
            session.rollback()
            raise

    def deactivate_book(self, session: Session, book_id: int) -> None:
        """Dar de baja lógica un libro sin préstamos pendientes.

        Precondiciones: el identificador corresponde a un libro existente.
        Postcondiciones: libro inactivo, operación idempotente o transacción revertida.
        """
        try:
            activity = self._repository.book_activity_for_update(session, book_id)
            if activity is None:
                raise BookNotFoundError
            inventory_ids = self._repository.lock_book_inventory(session, book_id)
            if self._repository.has_pending_loans(session, inventory_ids):
                raise PendingLoanError
            if activity:
                self._repository.deactivate_book(session, book_id)
            session.commit()
        except Exception:
            session.rollback()
            raise

    def restore_book(self, session: Session, book_id: int) -> BookResponse:
        """Restaurar lógicamente un libro.

        Precondiciones: el identificador corresponde a un libro existente.
        Postcondiciones: devuelve el libro activo; repetir la operación no lo altera.
        """
        try:
            activity = self._repository.book_activity_for_update(session, book_id)
            if activity is None:
                raise BookNotFoundError
            if not activity:
                self._repository.restore_book(session, book_id)
            book = self._required_book(session, book_id)
            session.commit()
            return book
        except Exception:
            session.rollback()
            raise

    def create_inventory(
        self, session: Session, book_id: int, body: InventoryWrite
    ) -> InventoryResponse:
        """Crear un ejemplar asociado a un libro activo.

        Precondiciones: el libro existe, está activo y ``body`` fue validado.
        Postcondiciones: confirma y devuelve el ejemplar, o revierte la transacción.
        """
        try:
            activity = self._repository.book_activity_for_update(session, book_id)
            if activity is None:
                raise BookNotFoundError
            if not activity:
                raise InactiveBookError
            inventory_id = self._repository.add_inventory(session, book_id, body)
            inventory = self._required_inventory(session, inventory_id)
            session.commit()
            return inventory
        except IntegrityError as error:
            session.rollback()
            if _constraint_name(error) == "ejemplar_codigo_inventario_key":
                raise DuplicateInventoryCodeError from error
            raise
        except Exception:
            session.rollback()
            raise

    def list_inventory(
        self,
        session: Session,
        *,
        book_id: int | None,
        is_active: bool | None,
        state: PhysicalState | None,
        inventory_code: str | None,
        limit: int,
        offset: int,
    ) -> list[InventoryResponse]:
        """Listar ejemplares que satisfacen los filtros administrativos.

        Precondiciones: filtros y paginación fueron validados.
        Postcondiciones: devuelve detalles sin modificar la base.
        """
        inventory_ids = self._repository.list_inventory_ids(
            session,
            book_id=book_id,
            is_active=is_active,
            state=state,
            inventory_code=inventory_code,
            limit=limit,
            offset=offset,
        )
        return [
            self._required_inventory(session, inventory_id)
            for inventory_id in inventory_ids
        ]

    def get_inventory(
        self, session: Session, inventory_id: int
    ) -> InventoryResponse:
        """Obtener un ejemplar por identificador.

        Precondiciones: ``inventory_id`` es un entero positivo validado.
        Postcondiciones: devuelve el ejemplar o eleva ``InventoryNotFoundError``.
        """
        return self._required_inventory(session, inventory_id)

    def update_inventory(
        self, session: Session, inventory_id: int, body: InventoryWrite
    ) -> InventoryResponse:
        """Corregir los datos editables de un ejemplar.

        Precondiciones: ejemplar y libro asociado existen; ``id_libro`` no cambia.
        Postcondiciones: confirma la edición o revierte toda la transacción.
        """
        try:
            book_id = self._required_inventory_book_id(session, inventory_id)
            if self._repository.book_activity_for_update(session, book_id) is None:
                raise BookNotFoundError
            if self._repository.inventory_for_update(session, inventory_id) is None:
                raise InventoryNotFoundError
            self._repository.update_inventory(session, inventory_id, body)
            inventory = self._required_inventory(session, inventory_id)
            session.commit()
            return inventory
        except IntegrityError as error:
            session.rollback()
            if _constraint_name(error) == "ejemplar_codigo_inventario_key":
                raise DuplicateInventoryCodeError from error
            raise
        except Exception:
            session.rollback()
            raise

    def deactivate_inventory(self, session: Session, inventory_id: int) -> None:
        """Dar de baja lógica un ejemplar sin préstamo pendiente.

        Precondiciones: ejemplar y libro asociado existen.
        Postcondiciones: ejemplar inactivo, operación idempotente o cambio revertido.
        """
        try:
            book_id = self._required_inventory_book_id(session, inventory_id)
            if self._repository.book_activity_for_update(session, book_id) is None:
                raise BookNotFoundError
            if self._repository.inventory_for_update(session, inventory_id) is None:
                raise InventoryNotFoundError
            if self._repository.has_pending_loans(session, [inventory_id]):
                raise PendingLoanError
            self._repository.deactivate_inventory(session, inventory_id)
            session.commit()
        except Exception:
            session.rollback()
            raise

    def restore_inventory(
        self, session: Session, inventory_id: int
    ) -> InventoryResponse:
        """Restaurar un ejemplar cuando su libro está activo.

        Precondiciones: ejemplar y libro existen, y el libro está activo.
        Postcondiciones: devuelve el ejemplar activo o revierte la transacción.
        """
        try:
            book_id = self._required_inventory_book_id(session, inventory_id)
            book_activity = self._repository.book_activity_for_update(
                session, book_id
            )
            if book_activity is None:
                raise BookNotFoundError
            if not book_activity:
                raise InactiveBookError
            inventory = self._repository.inventory_for_update(session, inventory_id)
            if inventory is None:
                raise InventoryNotFoundError
            if not inventory.is_active:
                self._repository.restore_inventory(session, inventory_id)
            response = self._required_inventory(session, inventory_id)
            session.commit()
            return response
        except Exception:
            session.rollback()
            raise

    def _validate_references(self, session: Session, body: BookWrite) -> None:
        """Validar referencias de editorial y autores.

        Precondiciones: ``body`` contiene al menos un autor sin repetidos.
        Postcondiciones: retorna sin cambios o informa todas las referencias ausentes.
        """
        if not self._repository.publisher_exists(session, body.id_editorial):
            raise PublisherNotFoundError
        existing = self._repository.existing_author_ids(session, body.autores)
        missing = [author_id for author_id in body.autores if author_id not in existing]
        if missing:
            raise AuthorsNotFoundError(missing)

    def _required_book(self, session: Session, book_id: int) -> BookResponse:
        """Exigir y devolver el detalle de un libro.

        Precondiciones: ``session`` permite consultar el catálogo.
        Postcondiciones: devuelve el libro o eleva ``BookNotFoundError``.
        """
        book = self._repository.book_detail(session, book_id)
        if book is None:
            raise BookNotFoundError
        return book

    def _required_inventory(
        self, session: Session, inventory_id: int
    ) -> InventoryResponse:
        """Exigir y devolver el detalle de un ejemplar.

        Precondiciones: ``session`` permite consultar inventario.
        Postcondiciones: devuelve el ejemplar o eleva ``InventoryNotFoundError``.
        """
        inventory = self._repository.inventory_detail(session, inventory_id)
        if inventory is None:
            raise InventoryNotFoundError
        return inventory

    def _required_inventory_book_id(
        self, session: Session, inventory_id: int
    ) -> int:
        """Exigir y devolver el libro asociado a un ejemplar.

        Precondiciones: ``inventory_id`` identifica potencialmente un ejemplar.
        Postcondiciones: devuelve ``id_libro`` o eleva ``InventoryNotFoundError``.
        """
        book_id = self._repository.inventory_book_id(session, inventory_id)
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
