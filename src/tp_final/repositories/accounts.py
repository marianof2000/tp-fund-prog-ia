"""Persistencia de cuentas y vínculos."""

from sqlalchemy import exists, func, select, update
from sqlalchemy.orm import Session

from tp_final.models import Socio, User


class AccountRepository:
    """Consultas SQLAlchemy para `biblioteca.users`."""

    def add(self, session: Session, email: str, password_hash: str) -> User:
        user = User(email=email, password_hash=password_hash)
        session.add(user)
        session.flush()
        return user

    def by_email(self, session: Session, email: str) -> User | None:
        statement = select(User).where(func.lower(User.email) == email.lower())
        return session.scalar(statement)

    def by_id(self, session: Session, user_id: int) -> User | None:
        return session.get(User, user_id)

    def update_password_hash(
        self, session: Session, user_id: int, password_hash: str
    ) -> None:
        session.execute(
            update(User)
            .where(User.id_user == user_id)
            .values(password_hash=password_hash)
        )

    def socio_exists(self, session: Session, socio_id: int) -> bool:
        return (
            session.scalar(select(exists().where(Socio.id_persona == socio_id))) is True
        )

    def link_socio_conditionally(
        self, session: Session, user_id: int, socio_id: int
    ) -> tuple[int, int] | None:
        occupied = exists(select(User.id_user).where(User.id_socio == socio_id))
        statement = (
            update(User)
            .where(
                User.id_user == user_id,
                User.id_socio.is_(None),
                ~occupied,
            )
            .values(id_socio=socio_id)
            .returning(User.id_user, User.id_socio)
        )
        row = session.execute(statement).one_or_none()
        if row is None:
            return None
        return row.id_user, row.id_socio
