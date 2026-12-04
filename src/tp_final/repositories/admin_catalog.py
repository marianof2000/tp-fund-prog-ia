"""Persistencia administrativa de autores, editoriales y libros."""

from collections.abc import Sequence

from sqlalchemy import delete, exists, func, insert, or_, select, update
from sqlalchemy.orm import Session

from tp_final.models import (
    Autor,
    Editorial,
    Ejemplar,
    Libro,
    LibroAutor,
    Prestamo,
)
from tp_final.schemas import (
    AuthorCreate,
    AuthorResponse,
    BookAuthorResponse,
    BookResponse,
    BookWrite,
    InventoryBookSummary,
    InventoryResponse,
    InventoryWrite,
    PhysicalState,
    PublisherCreate,
    PublisherResponse,
)


def _contains(value: str) -> str:
    """Escapar un fragmento para ``ILIKE``.

    Precondiciones: ``value`` es una cadena.
    Postcondiciones: devuelve un patrón literal rodeado por ``%``.
    """

    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


class AdminCatalogRepository:
    """Consultas SQLAlchemy compatibles con los grants de la migración 004."""

    def add_author(self, session: Session, body: AuthorCreate) -> AuthorResponse:
        """Insertar un autor.

        Precondiciones: sesión activa y cuerpo validado.
        Postcondiciones: devuelve el autor generado sin confirmar.
        """

        statement = (
            insert(Autor)
            .values(nombre=body.nombre, apellido=body.apellido)
            .returning(Autor.id_autor, Autor.nombre, Autor.apellido)
        )
        return AuthorResponse.model_validate(session.execute(statement).one()._mapping)

    def list_authors(
        self, session: Session, query: str | None, limit: int, offset: int
    ) -> list[AuthorResponse]:
        """Buscar autores con paginación.

        Precondiciones: límite y desplazamiento no negativos.
        Postcondiciones: devuelve autores ordenados sin modificar datos.
        """

        statement = select(Autor).order_by(
            Autor.apellido, Autor.nombre, Autor.id_autor
        )
        if query:
            pattern = _contains(query.strip())
            statement = statement.where(
                or_(
                    Autor.nombre.ilike(pattern, escape="\\"),
                    Autor.apellido.ilike(pattern, escape="\\"),
                )
            )
        authors = session.scalars(statement.limit(limit).offset(offset))
        return [
            AuthorResponse.model_validate(author, from_attributes=True)
            for author in authors
        ]

    def add_publisher(
        self, session: Session, body: PublisherCreate
    ) -> PublisherResponse:
        """Insertar una editorial.

        Precondiciones: sesión activa y cuerpo validado.
        Postcondiciones: devuelve la editorial generada sin confirmar.
        """

        statement = (
            insert(Editorial)
            .values(nombre=body.nombre)
            .returning(Editorial.id_editorial, Editorial.nombre)
        )
        return PublisherResponse.model_validate(
            session.execute(statement).one()._mapping
        )

    def list_publishers(
        self, session: Session, query: str | None, limit: int, offset: int
    ) -> list[PublisherResponse]:
        """Buscar editoriales con paginación.

        Precondiciones: límite y desplazamiento no negativos.
        Postcondiciones: devuelve editoriales ordenadas sin modificar datos.
        """

        statement = select(Editorial).order_by(
            Editorial.nombre, Editorial.id_editorial
        )
        if query:
            statement = statement.where(
                Editorial.nombre.ilike(_contains(query.strip()), escape="\\")
            )
        publishers = session.scalars(statement.limit(limit).offset(offset))
        return [
            PublisherResponse.model_validate(publisher, from_attributes=True)
            for publisher in publishers
        ]

    def publisher_exists(self, session: Session, publisher_id: int) -> bool:
        """Comprobar una editorial.

        Precondiciones: sesión activa e ID positivo.
        Postcondiciones: devuelve existencia sin modificar datos.
        """

        statement = select(func.count()).select_from(Editorial).where(
            Editorial.id_editorial == publisher_id
        )
        return session.scalar(statement) == 1

    def existing_author_ids(
        self, session: Session, author_ids: Sequence[int]
    ) -> set[int]:
        """Resolver los IDs de autores existentes.

        Precondiciones: IDs positivos y sesión activa.
        Postcondiciones: devuelve el subconjunto existente sin duplicados.
        """

        statement = select(Autor.id_autor).where(Autor.id_autor.in_(author_ids))
        return set(session.scalars(statement))

    def add_book(self, session: Session, body: BookWrite) -> int:
        """Insertar los datos principales de un libro.

        Precondiciones: referencias validadas y cuerpo normalizado.
        Postcondiciones: devuelve el ID generado sin confirmar.
        """

        statement = (
            insert(Libro)
            .values(
                titulo=body.titulo,
                isbn=body.isbn,
                anio_publicacion=body.anio_publicacion,
                id_editorial=body.id_editorial,
            )
            .returning(Libro.id_libro)
        )
        return session.scalar(statement)

    def book_for_update(self, session: Session, book_id: int) -> int | None:
        """Bloquear un libro para escritura.

        Precondiciones: transacción activa e ID positivo.
        Postcondiciones: devuelve el ID bloqueado o ``None``.
        """

        statement = (
            select(Libro.id_libro)
            .where(Libro.id_libro == book_id)
            .with_for_update()
        )
        return session.scalar(statement)

    def update_book(self, session: Session, book_id: int, body: BookWrite) -> None:
        """Actualizar los datos principales de un libro.

        Precondiciones: libro bloqueado y cuerpo validado.
        Postcondiciones: deja la actualización pendiente sin confirmar.
        """

        session.execute(
            update(Libro)
            .where(Libro.id_libro == book_id)
            .values(
                titulo=body.titulo,
                isbn=body.isbn,
                anio_publicacion=body.anio_publicacion,
                id_editorial=body.id_editorial,
            )
        )

    def add_author_links(
        self, session: Session, book_id: int, author_ids: Sequence[int]
    ) -> None:
        """Insertar autorías ordenadas.

        Precondiciones: libro y autores existen; la lista es única y no vacía.
        Postcondiciones: crea posiciones desde uno, sin confirmar.
        """

        session.execute(
            insert(LibroAutor),
            [
                {
                    "id_libro": book_id,
                    "id_autor": author_id,
                    "orden_autoria": order,
                }
                for order, author_id in enumerate(author_ids, start=1)
            ],
        )

    def replace_author_links(
        self, session: Session, book_id: int, author_ids: Sequence[int]
    ) -> None:
        """Reemplazar todas las autorías de un libro.

        Precondiciones: libro bloqueado y autores validados.
        Postcondiciones: deja sólo las asociaciones nuevas, sin confirmar.
        """

        session.execute(delete(LibroAutor).where(LibroAutor.id_libro == book_id))
        self.add_author_links(session, book_id, author_ids)

    def list_book_ids(
        self,
        session: Session,
        *,
        is_active: bool | None,
        isbn: str | None,
        query: str | None,
        publisher_id: int | None,
        limit: int,
        offset: int,
    ) -> list[int]:
        """Listar IDs de libros según filtros.

        Precondiciones: filtros y paginación ya fueron validados.
        Postcondiciones: devuelve IDs ordenados sin modificar datos.
        """

        statement = select(Libro.id_libro).order_by(Libro.titulo, Libro.id_libro)
        if is_active is not None:
            statement = statement.where(Libro.is_active == is_active)
        if isbn is not None:
            statement = statement.where(Libro.isbn == isbn)
        if query:
            statement = statement.where(
                Libro.titulo.ilike(_contains(query.strip()), escape="\\")
            )
        if publisher_id is not None:
            statement = statement.where(Libro.id_editorial == publisher_id)
        return list(session.scalars(statement.limit(limit).offset(offset)))

    def book_detail(self, session: Session, book_id: int) -> BookResponse | None:
        """Construir el detalle completo de un libro.

        Precondiciones: sesión activa e ID positivo.
        Postcondiciones: devuelve libro con autorías o ``None``.
        """

        statement = (
            select(
                Libro.id_libro,
                Libro.titulo,
                Libro.isbn,
                Libro.anio_publicacion,
                Libro.is_active,
                Libro.deleted_at,
                Editorial.id_editorial,
                Editorial.nombre.label("editorial_nombre"),
            )
            .join(Editorial, Editorial.id_editorial == Libro.id_editorial)
            .where(Libro.id_libro == book_id)
        )
        row = session.execute(statement).one_or_none()
        if row is None:
            return None
        author_statement = (
            select(
                Autor.id_autor,
                Autor.nombre,
                Autor.apellido,
                LibroAutor.orden_autoria,
            )
            .join(LibroAutor, LibroAutor.id_autor == Autor.id_autor)
            .where(LibroAutor.id_libro == book_id)
            .order_by(LibroAutor.orden_autoria)
        )
        authors = [
            BookAuthorResponse.model_validate(author._mapping)
            for author in session.execute(author_statement)
        ]
        return BookResponse(
            id_libro=row.id_libro,
            titulo=row.titulo,
            isbn=row.isbn,
            anio_publicacion=row.anio_publicacion,
            editorial=PublisherResponse(
                id_editorial=row.id_editorial,
                nombre=row.editorial_nombre,
            ),
            autores=authors,
            is_active=row.is_active,
            deleted_at=row.deleted_at,
        )

    def book_activity_for_update(
        self, session: Session, book_id: int
    ) -> bool | None:
        """Bloquear un libro y leer su actividad.

        Precondiciones: transacción activa e ID positivo.
        Postcondiciones: devuelve actividad o ``None`` manteniendo el lock.
        """

        statement = (
            select(Libro.is_active)
            .where(Libro.id_libro == book_id)
            .with_for_update()
        )
        row = session.execute(statement).one_or_none()
        return None if row is None else row.is_active

    def lock_book_inventory(self, session: Session, book_id: int) -> list[int]:
        """Bloquear los ejemplares de un libro en orden estable.

        Precondiciones: el libro ya fue bloqueado.
        Postcondiciones: devuelve IDs ascendentes manteniendo sus locks.
        """

        statement = (
            select(Ejemplar.id_ejemplar)
            .where(Ejemplar.id_libro == book_id)
            .order_by(Ejemplar.id_ejemplar)
            .with_for_update()
        )
        return list(session.scalars(statement))

    def has_pending_loans(
        self, session: Session, inventory_ids: Sequence[int]
    ) -> bool:
        """Comprobar préstamos pendientes de varios ejemplares.

        Precondiciones: sesión activa e IDs previamente bloqueados.
        Postcondiciones: devuelve si existe al menos un préstamo abierto.
        """

        if not inventory_ids:
            return False
        statement = select(
            exists().where(
                Prestamo.id_ejemplar.in_(inventory_ids),
                Prestamo.fecha_devolucion.is_(None),
            )
        )
        return session.scalar(statement) is True

    def deactivate_book(self, session: Session, book_id: int) -> None:
        """Aplicar baja lógica al libro.

        Precondiciones: libro bloqueado y sin préstamos pendientes.
        Postcondiciones: actualiza juntos actividad y fecha, sin confirmar.
        """

        session.execute(
            update(Libro)
            .where(Libro.id_libro == book_id, Libro.is_active.is_(True))
            .values(is_active=False, deleted_at=func.current_timestamp())
        )

    def restore_book(self, session: Session, book_id: int) -> None:
        """Restaurar lógicamente un libro.

        Precondiciones: libro bloqueado y existente.
        Postcondiciones: activa y limpia ``deleted_at``, sin confirmar.
        """

        session.execute(
            update(Libro)
            .where(Libro.id_libro == book_id, Libro.is_active.is_(False))
            .values(is_active=True, deleted_at=None)
        )

    def add_inventory(
        self, session: Session, book_id: int, body: InventoryWrite
    ) -> int:
        """Insertar un ejemplar para un libro.

        Precondiciones: libro activo y cuerpo validado.
        Postcondiciones: devuelve el ID generado sin confirmar.
        """

        statement = (
            insert(Ejemplar)
            .values(
                id_libro=book_id,
                codigo_inventario=body.codigo_inventario,
                fecha_incorporacion=body.fecha_incorporacion,
                estado=body.estado.value,
            )
            .returning(Ejemplar.id_ejemplar)
        )
        return session.scalar(statement)

    def inventory_book_id(
        self, session: Session, inventory_id: int
    ) -> int | None:
        """Resolver el libro de un ejemplar.

        Precondiciones: sesión activa e ID positivo.
        Postcondiciones: devuelve el ID del libro o ``None``.
        """

        return session.scalar(
            select(Ejemplar.id_libro).where(Ejemplar.id_ejemplar == inventory_id)
        )

    def inventory_for_update(
        self, session: Session, inventory_id: int
    ) -> Ejemplar | None:
        """Bloquear un ejemplar para escritura.

        Precondiciones: su libro se bloqueó primero.
        Postcondiciones: devuelve el ejemplar bloqueado o ``None``.
        """

        statement = (
            select(Ejemplar)
            .where(Ejemplar.id_ejemplar == inventory_id)
            .with_for_update()
        )
        return session.scalar(statement)

    def update_inventory(
        self, session: Session, inventory_id: int, body: InventoryWrite
    ) -> None:
        """Actualizar los campos mutables de un ejemplar.

        Precondiciones: ejemplar bloqueado y cuerpo validado.
        Postcondiciones: conserva ``id_libro`` y no confirma la transacción.
        """

        session.execute(
            update(Ejemplar)
            .where(Ejemplar.id_ejemplar == inventory_id)
            .values(
                codigo_inventario=body.codigo_inventario,
                fecha_incorporacion=body.fecha_incorporacion,
                estado=body.estado.value,
            )
        )

    def deactivate_inventory(self, session: Session, inventory_id: int) -> None:
        """Aplicar baja lógica a un ejemplar.

        Precondiciones: ejemplar bloqueado y sin préstamo pendiente.
        Postcondiciones: actualiza actividad y fecha juntas, sin confirmar.
        """

        session.execute(
            update(Ejemplar)
            .where(
                Ejemplar.id_ejemplar == inventory_id,
                Ejemplar.is_active.is_(True),
            )
            .values(is_active=False, deleted_at=func.current_timestamp())
        )

    def restore_inventory(self, session: Session, inventory_id: int) -> None:
        """Restaurar lógicamente un ejemplar.

        Precondiciones: ejemplar bloqueado y libro activo.
        Postcondiciones: activa y limpia ``deleted_at``, sin confirmar.
        """

        session.execute(
            update(Ejemplar)
            .where(
                Ejemplar.id_ejemplar == inventory_id,
                Ejemplar.is_active.is_(False),
            )
            .values(is_active=True, deleted_at=None)
        )

    def list_inventory_ids(
        self,
        session: Session,
        *,
        book_id: int | None,
        is_active: bool | None,
        state: PhysicalState | None,
        inventory_code: str | None,
        limit: int,
        offset: int,
    ) -> list[int]:
        """Listar IDs de ejemplares según filtros.

        Precondiciones: filtros y paginación validados.
        Postcondiciones: devuelve IDs ordenados sin modificar datos.
        """

        statement = select(Ejemplar.id_ejemplar).order_by(
            Ejemplar.codigo_inventario, Ejemplar.id_ejemplar
        )
        if book_id is not None:
            statement = statement.where(Ejemplar.id_libro == book_id)
        if is_active is not None:
            statement = statement.where(Ejemplar.is_active == is_active)
        if state is not None:
            statement = statement.where(Ejemplar.estado == state.value)
        if inventory_code is not None:
            statement = statement.where(
                Ejemplar.codigo_inventario == inventory_code.strip()
            )
        return list(session.scalars(statement.limit(limit).offset(offset)))

    def inventory_detail(
        self, session: Session, inventory_id: int
    ) -> InventoryResponse | None:
        """Construir el detalle de un ejemplar y su libro.

        Precondiciones: sesión activa e ID positivo.
        Postcondiciones: devuelve el detalle o ``None``.
        """

        statement = (
            select(
                Ejemplar.id_ejemplar,
                Ejemplar.codigo_inventario,
                Ejemplar.fecha_incorporacion,
                Ejemplar.estado,
                Ejemplar.is_active,
                Ejemplar.deleted_at,
                Libro.id_libro,
                Libro.titulo,
                Libro.isbn,
                Libro.is_active.label("book_is_active"),
            )
            .join(Libro, Libro.id_libro == Ejemplar.id_libro)
            .where(Ejemplar.id_ejemplar == inventory_id)
        )
        row = session.execute(statement).one_or_none()
        if row is None:
            return None
        return InventoryResponse(
            id_ejemplar=row.id_ejemplar,
            codigo_inventario=row.codigo_inventario,
            fecha_incorporacion=row.fecha_incorporacion,
            estado=row.estado,
            libro=InventoryBookSummary(
                id_libro=row.id_libro,
                titulo=row.titulo,
                isbn=row.isbn,
                is_active=row.book_is_active,
            ),
            is_active=row.is_active,
            deleted_at=row.deleted_at,
        )
