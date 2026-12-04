"""Persistencia de favoritos y recomendaciones personalizadas."""

from sqlalchemy import delete, insert, select, text
from sqlalchemy.orm import Session

from tp_final.models import Autor, SocioAutorFavorito
from tp_final.repositories.catalog import AVAILABLE_BOOK_SQL
from tp_final.schemas import AuthorResponse, CatalogItem

SET_ACCOUNT_CONTEXT = text(
    """
    SELECT set_config(
        'biblioteca.id_user',
        CAST(:id_user AS text),
        true
    )
    """
)

FAVORITE_RECOMMENDATIONS_QUERY = text(
    f"""
    SELECT DISTINCT l.id_libro,
           l.titulo,
           l.isbn,
           ed.nombre AS editorial,
           TRUE AS disponible
    FROM biblioteca.socio_autor_favorito AS f
    JOIN biblioteca.libro_autor AS la ON la.id_autor = f.id_autor
    JOIN biblioteca.libro AS l ON l.id_libro = la.id_libro
    JOIN biblioteca.editorial AS ed ON ed.id_editorial = l.id_editorial
    WHERE {AVAILABLE_BOOK_SQL}
    ORDER BY l.titulo ASC, l.id_libro ASC
    """
)

POPULAR_RECOMMENDATIONS_QUERY = text(
    f"""
    SELECT l.id_libro,
           l.titulo,
           l.isbn,
           ed.nombre AS editorial,
           TRUE AS disponible
    FROM biblioteca.libro AS l
    JOIN biblioteca.editorial AS ed ON ed.id_editorial = l.id_editorial
    LEFT JOIN biblioteca.ejemplar AS historical_e
      ON historical_e.id_libro = l.id_libro
    LEFT JOIN biblioteca.prestamo AS historical_p
      ON historical_p.id_ejemplar = historical_e.id_ejemplar
    WHERE {AVAILABLE_BOOK_SQL}
    GROUP BY l.id_libro, l.titulo, l.isbn, ed.nombre
    ORDER BY COUNT(historical_p.id_prestamo) DESC,
             l.titulo ASC,
             l.id_libro ASC
    """
)


class RecommendationRepository:
    """Ejecutar consultas bajo el contexto RLS de la cuenta autenticada."""

    def set_account_context(self, session: Session, user_id: int) -> None:
        """Establecer la identidad local para RLS.

        Precondiciones: transacción activa e ID tomado del JWT validado.
        Postcondiciones: el contexto dura sólo hasta commit o rollback.
        """

        session.execute(SET_ACCOUNT_CONTEXT, {"id_user": user_id})

    def author(self, session: Session, author_id: int) -> AuthorResponse | None:
        """Obtener un autor por ID.

        Precondiciones: sesión activa e ID positivo.
        Postcondiciones: devuelve el autor o ``None``.
        """

        author = session.get(Autor, author_id)
        if author is None:
            return None
        return AuthorResponse.model_validate(author, from_attributes=True)

    def list_favorites(self, session: Session) -> list[AuthorResponse]:
        """Listar favoritos visibles por el contexto RLS.

        Precondiciones: identidad configurada en la transacción.
        Postcondiciones: devuelve sólo favoritos propios y ordenados.
        """

        statement = (
            select(Autor)
            .join(
                SocioAutorFavorito,
                SocioAutorFavorito.id_autor == Autor.id_autor,
            )
            .order_by(Autor.apellido, Autor.nombre, Autor.id_autor)
        )
        return [
            AuthorResponse.model_validate(author, from_attributes=True)
            for author in session.scalars(statement)
        ]

    def add_favorite(
        self, session: Session, socio_id: int, author_id: int
    ) -> None:
        """Insertar un favorito propio.

        Precondiciones: contexto RLS, socio vinculado y autor existente.
        Postcondiciones: deja el alta pendiente o propaga unicidad/RLS.
        """

        session.execute(
            insert(SocioAutorFavorito).values(
                id_socio=socio_id,
                id_autor=author_id,
            )
        )

    def remove_favorite(
        self, session: Session, socio_id: int, author_id: int
    ) -> None:
        """Eliminar idempotentemente un favorito propio.

        Precondiciones: contexto RLS y socio vinculado.
        Postcondiciones: elimina sólo la asociación visible, sin confirmar.
        """

        session.execute(
            delete(SocioAutorFavorito).where(
                SocioAutorFavorito.id_socio == socio_id,
                SocioAutorFavorito.id_autor == author_id,
            )
        )

    def has_favorites(self, session: Session) -> bool:
        """Comprobar favoritos visibles.

        Precondiciones: contexto RLS configurado.
        Postcondiciones: devuelve si el socio posee al menos uno.
        """

        statement = select(SocioAutorFavorito.id_autor).limit(1)
        return session.scalar(statement) is not None

    def favorite_recommendations(self, session: Session) -> list[CatalogItem]:
        """Recomendar por autores favoritos.

        Precondiciones: contexto RLS y al menos un favorito visible.
        Postcondiciones: devuelve libros disponibles sin duplicados.
        """

        rows = session.execute(FAVORITE_RECOMMENDATIONS_QUERY).mappings()
        return [CatalogItem.model_validate(row) for row in rows]

    def popular_recommendations(self, session: Session) -> list[CatalogItem]:
        """Recomendar por popularidad histórica.

        Precondiciones: contexto RLS y ausencia de favoritos visibles.
        Postcondiciones: devuelve disponibles, incluidos conteos cero.
        """

        rows = session.execute(POPULAR_RECOMMENDATIONS_QUERY).mappings()
        return [CatalogItem.model_validate(row) for row in rows]
