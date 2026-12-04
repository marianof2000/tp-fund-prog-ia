"""Hash Argon2id y emisión/validación de JWT."""

from datetime import UTC, datetime, timedelta

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError


class PasswordManager:
    """Encapsular Argon2id y permitir actualizar costos en futuros logins."""

    def __init__(self) -> None:
        """Inicializar Argon2id.

        Precondiciones: la biblioteca Argon2 está disponible.
        Postcondiciones: el gestor contiene hasher y hash ficticio válidos.
        """

        self._hasher = PasswordHasher(type=Type.ID)
        self.dummy_hash = self.hash("contraseña-ficticia-no-utilizable")

    def hash(self, password: str) -> str:
        """Generar un hash Argon2id.

        Precondiciones: ``password`` es la contraseña ya validada por Pydantic.
        Postcondiciones: devuelve un hash verificable sin conservar el texto.
        """

        return self._hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        """Comparar una contraseña con su hash.

        Precondiciones: ambos valores son cadenas; el hash puede ser inválido.
        Postcondiciones: devuelve ``True`` sólo cuando Argon2 verifica el valor.
        """

        try:
            return self._hasher.verify(password_hash, password)
        except (InvalidHashError, VerificationError):
            return False

    def needs_rehash(self, password_hash: str) -> bool:
        """Detectar costos Argon2 desactualizados.

        Precondiciones: ``password_hash`` es una cadena potencialmente Argon2.
        Postcondiciones: devuelve ``False`` para hashes inválidos.
        """

        try:
            return self._hasher.check_needs_rehash(password_hash)
        except InvalidHashError:
            return False


class TokenManager:
    """Emitir y validar tokens HS256 de acceso."""

    def __init__(
        self,
        secret: str,
        algorithm: str = "HS256",
        expiration_minutes: int = 30,
    ) -> None:
        """Configurar la firma y vencimiento del token.

        Precondiciones: algoritmo HS256, secreto no vacío y minutos positivos.
        Postcondiciones: el gestor queda listo o lanza ``ValueError``.
        """

        if algorithm != "HS256":
            raise ValueError("Esta versión admite únicamente HS256")
        self._secret = secret
        self._algorithm = algorithm
        self._expiration = timedelta(minutes=expiration_minutes)

    def issue(self, user_id: int, now: datetime | None = None) -> str:
        """Emitir un JWT de acceso.

        Precondiciones: ``user_id`` identifica una cuenta y ``now`` tiene zona.
        Postcondiciones: devuelve un JWT con ``sub``, ``iat`` y ``exp``.
        """

        issued_at = now or datetime.now(UTC)
        payload = {
            "sub": str(user_id),
            "iat": issued_at,
            "exp": issued_at + self._expiration,
        }
        return jwt.encode(payload, self._secret, algorithm=self._algorithm)

    def subject(self, token: str) -> int:
        """Validar el JWT y extraer su sujeto.

        Precondiciones: ``token`` es una cadena JWT candidata.
        Postcondiciones: devuelve un ID positivo o lanza una excepción PyJWT.
        """

        payload = jwt.decode(
            token,
            self._secret,
            algorithms=[self._algorithm],
            options={"require": ["sub", "iat", "exp"]},
        )
        subject = payload["sub"]
        if not isinstance(subject, str) or not subject.isdecimal():
            raise jwt.InvalidSubjectError("El sujeto debe ser un entero positivo")
        user_id = int(subject)
        if user_id <= 0:
            raise jwt.InvalidSubjectError("El sujeto debe ser un entero positivo")
        return user_id
