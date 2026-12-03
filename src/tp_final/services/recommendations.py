"""Reglas de favoritos y recomendaciones (RB-02, RB-04 y RB-18 a RB-20)."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tp_final.errors import AuthorNotFoundError, DuplicateFavoriteError
from tp_final.repositories.recommendations import RecommendationRepository
from tp_final.schemas import AuthorResponse, CurrentUser, RecommendationResponse

NO_FAVORITE_TITLES_MESSAGE = (
    "En este momento no hay títulos disponibles de tus autores favoritos."
)


class RecommendationService:
    """Coordinar el contexto RLS y las operaciones del socio autenticado."""

    def __init__(self, repository: RecommendationRepository) -> None:
        self._repository = repository

    def list_favorites(
        self, session: Session, user: CurrentUser
    ) -> list[AuthorResponse]:
        self._set_context(session, user)
        return self._repository.list_favorites(session)

    def add_favorite(
        self, session: Session, user: CurrentUser, author_id: int
    ) -> AuthorResponse:
        try:
            socio_id = self._set_context(session, user)
            author = self._repository.author(session, author_id)
            if author is None:
                raise AuthorNotFoundError
            self._repository.add_favorite(session, socio_id, author_id)
            session.commit()
            return author
        except IntegrityError as error:
            session.rollback()
            if _constraint_name(error) == "pk_socio_autor_favorito":
                raise DuplicateFavoriteError from error
            raise
        except Exception:
            session.rollback()
            raise

    def remove_favorite(
        self, session: Session, user: CurrentUser, author_id: int
    ) -> None:
        try:
            socio_id = self._set_context(session, user)
            if self._repository.author(session, author_id) is None:
                raise AuthorNotFoundError
            self._repository.remove_favorite(session, socio_id, author_id)
            session.commit()
        except Exception:
            session.rollback()
            raise

    def recommendations(
        self, session: Session, user: CurrentUser
    ) -> RecommendationResponse:
        self._set_context(session, user)
        if self._repository.has_favorites(session):
            books = self._repository.favorite_recommendations(session)
            return RecommendationResponse(
                criterio="autores_favoritos",
                libros=books,
                mensaje=None if books else NO_FAVORITE_TITLES_MESSAGE,
            )
        return RecommendationResponse(
            criterio="popularidad",
            libros=self._repository.popular_recommendations(session),
            mensaje=None,
        )

    def _set_context(self, session: Session, user: CurrentUser) -> int:
        socio_id = user.id_socio
        if socio_id is None:
            raise ValueError("La cuenta no tiene una ficha de socio vinculada")
        self._repository.set_account_context(session, user.id_user)
        return socio_id


def _constraint_name(error: IntegrityError) -> str | None:
    diagnostic = getattr(error.orig, "diag", None)
    return getattr(diagnostic, "constraint_name", None)
