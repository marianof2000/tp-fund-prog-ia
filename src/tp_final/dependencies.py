"""Dependencias de autenticación y autorización de FastAPI."""

from collections.abc import Iterator

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session

from tp_final.repositories.accounts import AccountRepository
from tp_final.schemas import CurrentUser

bearer_scheme = HTTPBearer(
    bearerFormat="JWT",
    scheme_name="BearerAuth",
    description="Pegá el access_token devuelto por POST /login.",
    auto_error=False,
)


def get_session(request: Request) -> Iterator[Session]:
    """Abrir una sesión por solicitud.

    Precondiciones: la aplicación contiene ``state.session_factory``.
    Postcondiciones: entrega una sesión con zona operativa y luego la cierra.
    """

    with request.app.state.session_factory() as session:
        session.execute(
            text("SET LOCAL TIME ZONE 'America/Argentina/Buenos_Aires'")
        )
        yield session


def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: Session = Depends(get_session),
) -> CurrentUser:
    """Validar el JWT y releer los vínculos vigentes en PostgreSQL.

    Precondiciones: existe una sesión y se recibe un Bearer potencial.
    Postcondiciones: devuelve la cuenta vigente o responde ``401``.
    """

    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token inválido o vencido",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    try:
        user_id = request.app.state.tokens.subject(credentials.credentials)
    except jwt.PyJWTError as error:
        raise unauthorized from error
    user = AccountRepository().by_id(session, user_id)
    if user is None:
        raise unauthorized
    return CurrentUser.model_validate(user)


def require_linked_socio(
    user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """Exigir una ficha de socio vinculada actualmente (RB-02 y RB-04).

    Precondiciones: ``user`` fue autenticado por ``get_current_user``.
    Postcondiciones: devuelve el usuario con socio o responde ``403``.
    """

    if user.id_socio is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta no tiene una ficha de socio vinculada",
        )
    return user


def require_bibliotecario(
    user: CurrentUser = Depends(get_current_user),
) -> CurrentUser:
    """Exigir un bibliotecario vinculado actualmente (RB-03).

    Precondiciones: ``user`` fue autenticado por ``get_current_user``.
    Postcondiciones: devuelve el usuario bibliotecario o responde ``403``.
    """

    if user.id_bibliotecario is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Se requiere permiso de bibliotecario",
        )
    return user
