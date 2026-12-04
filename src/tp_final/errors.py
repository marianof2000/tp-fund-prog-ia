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


class BookNotFoundError(ApplicationError):
    """El libro indicado no existe."""


class PublisherNotFoundError(ApplicationError):
    """La editorial indicada no existe."""


class AuthorsNotFoundError(ApplicationError):
    """Uno o más autores indicados no existen."""

    def __init__(self, author_ids: list[int]) -> None:
        """Construir el error con los autores faltantes.

        Precondiciones: ``author_ids`` contiene IDs no resueltos.
        Postcondiciones: conserva los IDs y un mensaje descriptivo.
        """

        self.author_ids = author_ids
        super().__init__(f"Autores inexistentes: {author_ids}")


class AuthorNotFoundError(ApplicationError):
    """El autor indicado no existe."""


class DuplicateFavoriteError(ApplicationError):
    """El autor ya está entre los favoritos del socio."""


class DuplicateISBNError(ApplicationError):
    """El ISBN canónico ya pertenece a otro libro, activo o inactivo."""


class InventoryNotFoundError(ApplicationError):
    """El ejemplar indicado no existe."""


class DuplicateInventoryCodeError(ApplicationError):
    """El código ya pertenece a otro ejemplar, activo o inactivo."""


class InactiveBookError(ApplicationError):
    """La operación exige que el libro esté activo."""


class PendingLoanError(ApplicationError):
    """La baja está bloqueada por al menos un préstamo pendiente."""


class InventoryUnavailableError(ApplicationError):
    """El ejemplar no cumple las condiciones de disponibilidad de RB-07."""


class InvalidLoanDueDateError(ApplicationError):
    """El vencimiento solicitado es anterior a la fecha operativa."""


class LoanNotFoundError(ApplicationError):
    """El préstamo indicado no existe."""


class LoanAlreadyReturnedError(ApplicationError):
    """El préstamo ya tiene registrada una devolución."""


class InvalidActivityRangeError(ApplicationError):
    """La fecha inicial del informe es posterior a la fecha final."""
