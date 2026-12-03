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
        self._repository = repository

    def create_author(
        self, session: Session, body: AuthorCreate
    ) -> AuthorResponse:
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
        return self._repository.list_authors(session, query, limit, offset)

    def create_publisher(
        self, session: Session, body: PublisherCreate
    ) -> PublisherResponse:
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
        return self._repository.list_publishers(session, query, limit, offset)

    def create_book(self, session: Session, body: BookWrite) -> BookResponse:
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
        return self._required_book(session, book_id)

    def update_book(
        self, session: Session, book_id: int, body: BookWrite
    ) -> BookResponse:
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
        return self._required_inventory(session, inventory_id)

    def update_inventory(
        self, session: Session, inventory_id: int, body: InventoryWrite
    ) -> InventoryResponse:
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
        if not self._repository.publisher_exists(session, body.id_editorial):
            raise PublisherNotFoundError
        existing = self._repository.existing_author_ids(session, body.autores)
        missing = [author_id for author_id in body.autores if author_id not in existing]
        if missing:
            raise AuthorsNotFoundError(missing)

    def _required_book(self, session: Session, book_id: int) -> BookResponse:
        book = self._repository.book_detail(session, book_id)
        if book is None:
            raise BookNotFoundError
        return book

    def _required_inventory(
        self, session: Session, inventory_id: int
    ) -> InventoryResponse:
        inventory = self._repository.inventory_detail(session, inventory_id)
        if inventory is None:
            raise InventoryNotFoundError
        return inventory

    def _required_inventory_book_id(
        self, session: Session, inventory_id: int
    ) -> int:
        book_id = self._repository.inventory_book_id(session, inventory_id)
        if book_id is None:
            raise InventoryNotFoundError
        return book_id


def _constraint_name(error: IntegrityError) -> str | None:
    diagnostic = getattr(error.orig, "diag", None)
    return getattr(diagnostic, "constraint_name", None)
