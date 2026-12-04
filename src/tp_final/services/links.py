"""Vinculación atómica de cuentas y fichas según RB-02 y RB-03."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tp_final.errors import (
    LinkConflictError,
    SocioNotFoundError,
    UserNotFoundError,
)
from tp_final.repositories.accounts import AccountRepository
from tp_final.schemas import LinkSocioResponse


class LinkService:
    """Aplicar la cardinalidad uno a uno dentro de una transacción."""

    def __init__(self, accounts: AccountRepository) -> None:
        """Inyectar la persistencia de cuentas.

        Precondiciones: ``accounts`` está inicializado.
        Postcondiciones: el servicio queda listo sin modificar datos.
        """

        self._accounts = accounts

    def link_socio(
        self, session: Session, user_id: int, socio_id: int
    ) -> LinkSocioResponse:
        """Vincular una cuenta y una ficha según RB-02.

        Precondiciones: IDs positivos, sesión activa y permiso bibliotecario.
        Postcondiciones: confirma un vínculo o lanza el error de dominio.
        """

        try:
            linked = self._accounts.link_socio_conditionally(session, user_id, socio_id)
            if linked is not None:
                session.commit()
                return LinkSocioResponse(id_user=linked[0], id_socio=linked[1])
        except IntegrityError as error:
            session.rollback()
            raise LinkConflictError from error

        if self._accounts.by_id(session, user_id) is None:
            raise UserNotFoundError
        if not self._accounts.socio_exists(session, socio_id):
            raise SocioNotFoundError
        raise LinkConflictError
