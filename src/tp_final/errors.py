"""Errores de aplicación independientes del transporte HTTP."""


class ApplicationError(Exception):
    """Base de errores esperables del dominio."""


class DuplicateEmailError(ApplicationError):
    """El correo ya pertenece a otra cuenta."""


class InvalidCredentialsError(ApplicationError):
    """Las credenciales no identifican una cuenta."""


class UserNotFoundError(ApplicationError):
    """La cuenta indicada no existe."""


class SocioNotFoundError(ApplicationError):
    """La ficha indicada no existe."""


class LinkConflictError(ApplicationError):
    """La cuenta o la ficha ya participa de otro vínculo."""
