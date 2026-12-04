"""Registro e inicio de sesión según RB-01."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tp_final.errors import DuplicateEmailError, InvalidCredentialsError
from tp_final.repositories.accounts import AccountRepository
from tp_final.schemas import Credentials, RegisteredUser, TokenResponse
from tp_final.security import PasswordManager, TokenManager


def normalize_email(email: str) -> str:
    """Aplicar el mismo criterio canónico en registro y login.

    Precondiciones: ``email`` es una cadena validada como correo.
    Postcondiciones: devuelve el valor sin bordes y en minúsculas.
    """

    return email.strip().lower()


class AuthService:
    """Coordinar credenciales, hashes y tokens."""

    def __init__(
        self,
        accounts: AccountRepository,
        passwords: PasswordManager,
        tokens: TokenManager,
    ) -> None:
        """Inyectar persistencia, hashing y tokens.

        Precondiciones: las tres dependencias están inicializadas.
        Postcondiciones: el servicio queda listo sin abrir transacciones.
        """

        self._accounts = accounts
        self._passwords = passwords
        self._tokens = tokens

    def register(self, session: Session, credentials: Credentials) -> RegisteredUser:
        """Registrar una cuenta según RB-01.

        Precondiciones: credenciales Pydantic válidas y sesión activa.
        Postcondiciones: confirma una cuenta o revierte y señala duplicado.
        """

        email = normalize_email(str(credentials.email))
        password_hash = self._passwords.hash(credentials.password)
        try:
            user = self._accounts.add(session, email, password_hash)
            session.commit()
        except IntegrityError as error:
            session.rollback()
            if _constraint_name(error) == "uq_users_email":
                raise DuplicateEmailError from error
            raise
        return RegisteredUser(id_user=user.id_user, email=user.email)

    def login(self, session: Session, credentials: Credentials) -> TokenResponse:
        """Autenticar una cuenta y emitir su token.

        Precondiciones: credenciales Pydantic válidas y sesión activa.
        Postcondiciones: devuelve JWT o lanza credenciales inválidas.
        """

        email = normalize_email(str(credentials.email))
        user = self._accounts.by_email(session, email)
        if user is None:
            self._passwords.verify(self._passwords.dummy_hash, credentials.password)
            raise InvalidCredentialsError
        if not self._passwords.verify(user.password_hash, credentials.password):
            raise InvalidCredentialsError
        if self._passwords.needs_rehash(user.password_hash):
            self._accounts.update_password_hash(
                session,
                user.id_user,
                self._passwords.hash(credentials.password),
            )
            session.commit()
        return TokenResponse(access_token=self._tokens.issue(user.id_user))


def _constraint_name(error: IntegrityError) -> str | None:
    """Extraer el nombre de una restricción PostgreSQL.

    Precondiciones: ``error`` proviene de SQLAlchemy.
    Postcondiciones: devuelve el nombre diagnosticado o ``None``.
    """

    diagnostic = getattr(error.orig, "diag", None)
    return getattr(diagnostic, "constraint_name", None)
