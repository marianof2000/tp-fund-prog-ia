"""Aplicación web y API de la biblioteca."""

from datetime import date
from pathlib import Path as FilePath

from fastapi import (
    Depends,
    FastAPI,
    HTTPException,
    Path,
    Query,
    Request,
    Response,
    status,
)
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from tp_final.config import Settings
from tp_final.database import create_database_engine, create_session_factory
from tp_final.dependencies import (
    get_current_user,
    get_session,
    require_bibliotecario,
    require_linked_socio,
)
from tp_final.errors import (
    AuthorNotFoundError,
    AuthorsNotFoundError,
    BookNotFoundError,
    DuplicateEmailError,
    DuplicateFavoriteError,
    DuplicateInventoryCodeError,
    DuplicateISBNError,
    InactiveBookError,
    InvalidActivityRangeError,
    InvalidCredentialsError,
    InvalidLoanDueDateError,
    InventoryNotFoundError,
    InventoryUnavailableError,
    LinkConflictError,
    LoanAlreadyReturnedError,
    LoanNotFoundError,
    PendingLoanError,
    PublisherNotFoundError,
    SocioNotFoundError,
    UserNotFoundError,
)
from tp_final.isbn import normalize_isbn
from tp_final.repositories.accounts import AccountRepository
from tp_final.repositories.admin_catalog import AdminCatalogRepository
from tp_final.repositories.catalog import CatalogRepository
from tp_final.repositories.circulation import CirculationRepository
from tp_final.repositories.recommendations import RecommendationRepository
from tp_final.repositories.reports import ReportRepository
from tp_final.schemas import (
    ActivityReportItem,
    AuthorCreate,
    AuthorResponse,
    BookResponse,
    BookWrite,
    CatalogItem,
    Credentials,
    CurrentUser,
    InventoryResponse,
    InventoryWrite,
    LinkSocioRequest,
    LinkSocioResponse,
    LoanCreate,
    LoanResponse,
    MemberLoanHistoryItem,
    PhysicalState,
    PublisherCreate,
    PublisherResponse,
    RecommendationResponse,
    RegisteredUser,
    TokenResponse,
)
from tp_final.security import PasswordManager, TokenManager
from tp_final.services.admin_catalog import AdminCatalogService
from tp_final.services.auth import AuthService
from tp_final.services.circulation import CirculationService
from tp_final.services.links import LinkService
from tp_final.services.recommendations import RecommendationService
from tp_final.services.reports import ReportService

PACKAGE_DIR = FilePath(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
LOGIN_HTML = PACKAGE_DIR / "templates" / "login.html"


def create_app(
    settings: Settings | None = None, engine: Engine | None = None
) -> FastAPI:
    """Construir la aplicación con dependencias reemplazables en pruebas.

    Precondiciones: configuración válida o variables de entorno disponibles.
    Postcondiciones: devuelve FastAPI con servicios, sesiones y rutas montados.
    """

    active_settings = settings or Settings()  # type: ignore[call-arg]
    active_engine = engine or create_database_engine(active_settings.database_url)
    tokens = TokenManager(
        secret=active_settings.jwt_secret.get_secret_value(),
        algorithm=active_settings.jwt_algorithm,
        expiration_minutes=active_settings.jwt_expiration_minutes,
    )
    accounts = AccountRepository()

    app = FastAPI(title="Biblioteca TP-final", version="0.1.0")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
    app.state.session_factory = create_session_factory(active_engine)
    app.state.tokens = tokens
    app.state.auth_service = AuthService(accounts, PasswordManager(), tokens)
    app.state.link_service = LinkService(accounts)
    app.state.catalog = CatalogRepository()
    admin_catalog_repository = AdminCatalogRepository()
    app.state.admin_catalog_service = AdminCatalogService(
        admin_catalog_repository
    )
    app.state.circulation_service = CirculationService(
        CirculationRepository(), admin_catalog_repository
    )
    app.state.report_service = ReportService(ReportRepository())
    app.state.recommendation_service = RecommendationService(
        RecommendationRepository()
    )

    register_routes(app)
    return app


def register_routes(app: FastAPI) -> None:
    """Definir los contratos HTTP de la aplicación.

    Precondiciones: ``app`` contiene los servicios requeridos en ``state``.
    Postcondiciones: todas las rutas quedan registradas una vez en ``app``.
    """

    @app.get("/login", include_in_schema=False)
    def login_view() -> FileResponse:
        """Servir la vista de acceso.

        Precondiciones: la plantilla existe en el paquete.
        Postcondiciones: devuelve HTML sin caché y con CSP restrictiva.
        """

        response = FileResponse(LOGIN_HTML, media_type="text/html")
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "connect-src 'self'; img-src 'self'; base-uri 'none'; "
            "frame-ancestors 'none'; form-action 'self'"
        )
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.post(
        "/register",
        response_model=RegisteredUser,
        status_code=status.HTTP_201_CREATED,
    )
    def register(
        credentials: Credentials,
        request: Request,
        session: Session = Depends(get_session),
    ) -> RegisteredUser:
        """Registrar una cuenta pública.

        Precondiciones: cuerpo validado y sesión disponible.
        Postcondiciones: responde ``201`` o traduce correo duplicado a ``409``.
        """

        try:
            return request.app.state.auth_service.register(session, credentials)
        except DuplicateEmailError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El correo ya está registrado",
            ) from error

    @app.post("/login", response_model=TokenResponse)
    def login(
        credentials: Credentials,
        request: Request,
        session: Session = Depends(get_session),
    ) -> TokenResponse:
        """Iniciar sesión con contrato JSON.

        Precondiciones: cuerpo validado y sesión disponible.
        Postcondiciones: devuelve Bearer JWT o responde ``401``.
        """

        try:
            return request.app.state.auth_service.login(session, credentials)
        except InvalidCredentialsError as error:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Correo o contraseña incorrectos",
                headers={"WWW-Authenticate": "Bearer"},
            ) from error

    @app.get("/catalogo", response_model=list[CatalogItem])
    def catalog(
        request: Request,
        _user: CurrentUser = Depends(get_current_user),
        session: Session = Depends(get_session),
    ) -> list[CatalogItem]:
        """Consultar el catálogo autenticado.

        Precondiciones: token válido y sesión con lectura.
        Postcondiciones: devuelve libros activos con disponibilidad.
        """

        return request.app.state.catalog.list_active(session)

    @app.get("/autores", response_model=list[AuthorResponse])
    def public_list_authors(
        request: Request,
        q: str | None = Query(default=None, max_length=160),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _user: CurrentUser = Depends(get_current_user),
        session: Session = Depends(get_session),
    ) -> list[AuthorResponse]:
        """Buscar autores como cuenta autenticada.

        Precondiciones: token válido y paginación Pydantic válida.
        Postcondiciones: devuelve autores filtrados y ordenados.
        """

        return request.app.state.admin_catalog_service.list_authors(
            session, q, limit, offset
        )

    @app.get(
        "/me/autores-favoritos",
        response_model=list[AuthorResponse],
    )
    def list_favorites(
        request: Request,
        user: CurrentUser = Depends(require_linked_socio),
        session: Session = Depends(get_session),
    ) -> list[AuthorResponse]:
        """Listar los autores favoritos propios.

        Precondiciones: la cuenta tiene socio vinculado.
        Postcondiciones: devuelve sólo favoritos autorizados por RLS.
        """

        return request.app.state.recommendation_service.list_favorites(
            session, user
        )

    @app.post(
        "/me/autores-favoritos/{id_autor}",
        response_model=AuthorResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def add_favorite(
        request: Request,
        id_autor: int = Path(gt=0),
        user: CurrentUser = Depends(require_linked_socio),
        session: Session = Depends(get_session),
    ) -> AuthorResponse:
        """Agregar un autor favorito propio.

        Precondiciones: socio vinculado e ID de autor positivo.
        Postcondiciones: responde ``201``, ``404`` o ``409``.
        """

        try:
            return request.app.state.recommendation_service.add_favorite(
                session, user, id_autor
            )
        except AuthorNotFoundError as error:
            raise _author_not_found() from error
        except DuplicateFavoriteError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El autor ya está entre los favoritos",
            ) from error

    @app.delete(
        "/me/autores-favoritos/{id_autor}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def remove_favorite(
        request: Request,
        id_autor: int = Path(gt=0),
        user: CurrentUser = Depends(require_linked_socio),
        session: Session = Depends(get_session),
    ) -> Response:
        """Quitar idempotentemente un favorito propio.

        Precondiciones: socio vinculado e ID positivo.
        Postcondiciones: responde ``204`` o ``404`` si el autor no existe.
        """

        try:
            request.app.state.recommendation_service.remove_favorite(
                session, user, id_autor
            )
        except AuthorNotFoundError as error:
            raise _author_not_found() from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.get(
        "/me/recomendaciones",
        response_model=RecommendationResponse,
    )
    def recommendations(
        request: Request,
        user: CurrentUser = Depends(require_linked_socio),
        session: Session = Depends(get_session),
    ) -> RecommendationResponse:
        """Consultar recomendaciones del socio.

        Precondiciones: la cuenta tiene una ficha vinculada.
        Postcondiciones: devuelve libros disponibles y criterio aplicado.
        """

        return request.app.state.recommendation_service.recommendations(
            session, user
        )

    @app.get(
        "/me/prestamos",
        response_model=list[MemberLoanHistoryItem],
    )
    def member_loan_history(
        request: Request,
        user: CurrentUser = Depends(require_linked_socio),
        session: Session = Depends(get_session),
    ) -> list[MemberLoanHistoryItem]:
        """Consultar el historial propio de préstamos.

        Precondiciones: la cuenta tiene socio vinculado.
        Postcondiciones: devuelve sólo sus préstamos, incluido historial.
        """

        socio_id = user.id_socio
        if socio_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="La cuenta no tiene una ficha de socio vinculada",
            )
        return request.app.state.circulation_service.list_member_loans(
            session, socio_id
        )

    @app.put(
        "/admin/users/{user_id}/socio",
        response_model=LinkSocioResponse,
    )
    def link_socio(
        user_id: int,
        body: LinkSocioRequest,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> LinkSocioResponse:
        """Vincular una cuenta con una ficha de socio.

        Precondiciones: bibliotecario autenticado y IDs positivos.
        Postcondiciones: devuelve el vínculo o el error HTTP correspondiente.
        """

        try:
            return request.app.state.link_service.link_socio(
                session, user_id, body.id_socio
            )
        except UserNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La cuenta no existe",
            ) from error
        except SocioNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La ficha de socio no existe",
            ) from error
        except LinkConflictError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="La cuenta o la ficha ya está vinculada",
            ) from error

    @app.post(
        "/admin/autores",
        response_model=AuthorResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_author(
        body: AuthorCreate,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> AuthorResponse:
        """Crear una ficha de autor.

        Precondiciones: bibliotecario y cuerpo Pydantic válidos.
        Postcondiciones: responde ``201`` con el autor persistido.
        """

        return request.app.state.admin_catalog_service.create_author(session, body)

    @app.get("/admin/autores", response_model=list[AuthorResponse])
    def list_authors(
        request: Request,
        q: str | None = Query(default=None, max_length=160),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> list[AuthorResponse]:
        """Listar autores administrativamente.

        Precondiciones: bibliotecario y paginación válidos.
        Postcondiciones: devuelve autores filtrados y ordenados.
        """

        return request.app.state.admin_catalog_service.list_authors(
            session, q, limit, offset
        )

    @app.post(
        "/admin/editoriales",
        response_model=PublisherResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_publisher(
        body: PublisherCreate,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> PublisherResponse:
        """Crear una editorial.

        Precondiciones: bibliotecario y cuerpo Pydantic válidos.
        Postcondiciones: responde ``201`` con la editorial persistida.
        """

        return request.app.state.admin_catalog_service.create_publisher(session, body)

    @app.get("/admin/editoriales", response_model=list[PublisherResponse])
    def list_publishers(
        request: Request,
        q: str | None = Query(default=None, max_length=120),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> list[PublisherResponse]:
        """Listar editoriales administrativamente.

        Precondiciones: bibliotecario y paginación válidos.
        Postcondiciones: devuelve editoriales filtradas y ordenadas.
        """

        return request.app.state.admin_catalog_service.list_publishers(
            session, q, limit, offset
        )

    @app.post(
        "/admin/libros",
        response_model=BookResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_book(
        body: BookWrite,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> BookResponse:
        """Crear un libro y sus autorías.

        Precondiciones: bibliotecario, referencias y cuerpo válidos.
        Postcondiciones: confirma todo o responde error sin escritura parcial.
        """

        try:
            return request.app.state.admin_catalog_service.create_book(session, body)
        except (
            PublisherNotFoundError,
            AuthorsNotFoundError,
        ) as error:
            raise _missing_reference(error) from error
        except DuplicateISBNError as error:
            raise _duplicate_isbn() from error

    @app.get("/admin/libros", response_model=list[BookResponse])
    def list_books(
        request: Request,
        is_active: bool | None = None,
        isbn: str | None = Query(default=None, max_length=40),
        q: str | None = Query(default=None, max_length=200),
        id_editorial: int | None = Query(default=None, gt=0),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> list[BookResponse]:
        """Listar libros con filtros administrativos.

        Precondiciones: bibliotecario y filtros validados.
        Postcondiciones: devuelve detalles paginados sin modificar datos.
        """

        canonical_isbn = None
        if isbn is not None:
            try:
                canonical_isbn = normalize_isbn(isbn)
            except ValueError as error:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                    detail=str(error),
                ) from error
        return request.app.state.admin_catalog_service.list_books(
            session,
            is_active=is_active,
            isbn=canonical_isbn,
            query=q,
            publisher_id=id_editorial,
            limit=limit,
            offset=offset,
        )

    @app.get("/admin/libros/{id_libro}", response_model=BookResponse)
    def get_book(
        id_libro: int,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> BookResponse:
        """Obtener el detalle de un libro.

        Precondiciones: bibliotecario e ID positivo.
        Postcondiciones: devuelve el libro activo o inactivo, o ``404``.
        """

        try:
            return request.app.state.admin_catalog_service.get_book(session, id_libro)
        except BookNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El libro no existe",
            ) from error

    @app.put("/admin/libros/{id_libro}", response_model=BookResponse)
    def update_book(
        id_libro: int,
        body: BookWrite,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> BookResponse:
        """Editar un libro y reemplazar sus autorías.

        Precondiciones: bibliotecario, ID y cuerpo válidos.
        Postcondiciones: confirma todo o revierte la edición completa.
        """

        try:
            return request.app.state.admin_catalog_service.update_book(
                session, id_libro, body
            )
        except BookNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El libro no existe",
            ) from error
        except (
            PublisherNotFoundError,
            AuthorsNotFoundError,
        ) as error:
            raise _missing_reference(error) from error
        except DuplicateISBNError as error:
            raise _duplicate_isbn() from error

    @app.delete(
        "/admin/libros/{id_libro}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def deactivate_book(
        id_libro: int,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> Response:
        """Dar de baja lógica un libro.

        Precondiciones: bibliotecario e ID positivo.
        Postcondiciones: responde ``204`` o rechaza préstamos pendientes.
        """

        try:
            request.app.state.admin_catalog_service.deactivate_book(
                session, id_libro
            )
        except BookNotFoundError as error:
            raise _book_not_found() from error
        except PendingLoanError as error:
            raise _pending_loan() from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post(
        "/admin/libros/{id_libro}/restore",
        response_model=BookResponse,
    )
    def restore_book(
        id_libro: int,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> BookResponse:
        """Restaurar lógicamente un libro.

        Precondiciones: bibliotecario e ID positivo.
        Postcondiciones: devuelve el libro activo o responde ``404``.
        """

        try:
            return request.app.state.admin_catalog_service.restore_book(
                session, id_libro
            )
        except BookNotFoundError as error:
            raise _book_not_found() from error

    @app.post(
        "/admin/libros/{id_libro}/ejemplares",
        response_model=InventoryResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_inventory(
        id_libro: int,
        body: InventoryWrite,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> InventoryResponse:
        """Crear un ejemplar para un libro activo.

        Precondiciones: bibliotecario, libro activo y cuerpo válido.
        Postcondiciones: responde ``201`` o el conflicto correspondiente.
        """

        try:
            return request.app.state.admin_catalog_service.create_inventory(
                session, id_libro, body
            )
        except BookNotFoundError as error:
            raise _book_not_found() from error
        except InactiveBookError as error:
            raise _inactive_book() from error
        except DuplicateInventoryCodeError as error:
            raise _duplicate_inventory_code() from error

    @app.get("/admin/ejemplares", response_model=list[InventoryResponse])
    def list_inventory(
        request: Request,
        id_libro: int | None = Query(default=None, gt=0),
        is_active: bool | None = None,
        estado: PhysicalState | None = None,
        codigo_inventario: str | None = Query(
            default=None, min_length=1, max_length=40
        ),
        limit: int = Query(default=50, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> list[InventoryResponse]:
        """Listar ejemplares administrativos.

        Precondiciones: bibliotecario y filtros válidos.
        Postcondiciones: devuelve ejemplares activos e inactivos paginados.
        """

        return request.app.state.admin_catalog_service.list_inventory(
            session,
            book_id=id_libro,
            is_active=is_active,
            state=estado,
            inventory_code=codigo_inventario,
            limit=limit,
            offset=offset,
        )

    @app.get(
        "/admin/ejemplares/{id_ejemplar}",
        response_model=InventoryResponse,
    )
    def get_inventory(
        id_ejemplar: int,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> InventoryResponse:
        """Obtener el detalle de un ejemplar.

        Precondiciones: bibliotecario e ID positivo.
        Postcondiciones: devuelve el ejemplar o responde ``404``.
        """

        try:
            return request.app.state.admin_catalog_service.get_inventory(
                session, id_ejemplar
            )
        except InventoryNotFoundError as error:
            raise _inventory_not_found() from error

    @app.put(
        "/admin/ejemplares/{id_ejemplar}",
        response_model=InventoryResponse,
    )
    def update_inventory(
        id_ejemplar: int,
        body: InventoryWrite,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> InventoryResponse:
        """Editar los datos mutables de un ejemplar.

        Precondiciones: bibliotecario, ID y cuerpo válidos.
        Postcondiciones: conserva ``id_libro`` y devuelve el ejemplar editado.
        """

        try:
            return request.app.state.admin_catalog_service.update_inventory(
                session, id_ejemplar, body
            )
        except InventoryNotFoundError as error:
            raise _inventory_not_found() from error
        except DuplicateInventoryCodeError as error:
            raise _duplicate_inventory_code() from error

    @app.delete(
        "/admin/ejemplares/{id_ejemplar}",
        status_code=status.HTTP_204_NO_CONTENT,
    )
    def deactivate_inventory(
        id_ejemplar: int,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> Response:
        """Dar de baja lógica un ejemplar.

        Precondiciones: bibliotecario e ID positivo.
        Postcondiciones: responde ``204`` o rechaza un préstamo pendiente.
        """

        try:
            request.app.state.admin_catalog_service.deactivate_inventory(
                session, id_ejemplar
            )
        except InventoryNotFoundError as error:
            raise _inventory_not_found() from error
        except PendingLoanError as error:
            raise _pending_loan() from error
        return Response(status_code=status.HTTP_204_NO_CONTENT)

    @app.post(
        "/admin/ejemplares/{id_ejemplar}/restore",
        response_model=InventoryResponse,
    )
    def restore_inventory(
        id_ejemplar: int,
        request: Request,
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> InventoryResponse:
        """Restaurar lógicamente un ejemplar.

        Precondiciones: bibliotecario, ID positivo y libro activo.
        Postcondiciones: devuelve el ejemplar activo o el error de dominio.
        """

        try:
            return request.app.state.admin_catalog_service.restore_inventory(
                session, id_ejemplar
            )
        except InventoryNotFoundError as error:
            raise _inventory_not_found() from error
        except InactiveBookError as error:
            raise _inactive_book() from error

    @app.post(
        "/admin/prestamos",
        response_model=LoanResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_loan(
        body: LoanCreate,
        request: Request,
        bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> LoanResponse:
        """Registrar un préstamo administrativo.

        Precondiciones: bibliotecario, socio y ejemplar disponibles.
        Postcondiciones: responde ``201`` o no registra un préstamo inválido.
        """

        librarian_id = bibliotecario.id_bibliotecario
        if librarian_id is None:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="La cuenta no tiene permisos de bibliotecario",
            )
        try:
            return request.app.state.circulation_service.create_loan(
                session, body, librarian_id
            )
        except SocioNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La ficha de socio no existe",
            ) from error
        except InventoryNotFoundError as error:
            raise _inventory_not_found() from error
        except InventoryUnavailableError as error:
            raise _inventory_unavailable() from error
        except InvalidLoanDueDateError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "La fecha de vencimiento no puede ser anterior "
                    "a la fecha del préstamo"
                ),
            ) from error

    @app.post(
        "/admin/prestamos/{id_prestamo}/devolucion",
        response_model=LoanResponse,
    )
    def return_loan(
        request: Request,
        id_prestamo: int = Path(gt=0),
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> LoanResponse:
        """Registrar una devolución una sola vez.

        Precondiciones: bibliotecario e ID de préstamo positivo.
        Postcondiciones: devuelve el cierre o responde ``404``/``409``.
        """

        try:
            return request.app.state.circulation_service.return_loan(
                session, id_prestamo
            )
        except LoanNotFoundError as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="El préstamo no existe",
            ) from error
        except LoanAlreadyReturnedError as error:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="El préstamo ya fue devuelto",
            ) from error

    @app.get(
        "/admin/informes/actividad",
        response_model=list[ActivityReportItem],
    )
    def activity_report(
        request: Request,
        fecha_desde: date = Query(),
        fecha_hasta: date = Query(),
        _bibliotecario: CurrentUser = Depends(require_bibliotecario),
        session: Session = Depends(get_session),
    ) -> list[ActivityReportItem]:
        """Generar el informe de actividad por libro.

        Precondiciones: bibliotecario y ambas fechas presentes.
        Postcondiciones: devuelve el agregado o responde ``422`` por rango.
        """

        try:
            return request.app.state.report_service.activity_by_book(
                session, fecha_desde, fecha_hasta
            )
        except InvalidActivityRangeError as error:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=(
                    "fecha_desde debe ser anterior o igual a fecha_hasta"
                ),
            ) from error


def _missing_reference(
    error: PublisherNotFoundError | AuthorsNotFoundError,
) -> HTTPException:
    """Traducir una referencia faltante a HTTP.

    Precondiciones: ``error`` es una referencia editorial o autor inexistente.
    Postcondiciones: devuelve un ``HTTPException`` 404 específico.
    """

    if isinstance(error, PublisherNotFoundError):
        detail = "La editorial no existe"
    else:
        detail = f"No existen los autores con IDs: {error.author_ids}"
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


def _author_not_found() -> HTTPException:
    """Construir el error de autor inexistente.

    Precondiciones: ninguna.
    Postcondiciones: devuelve un ``HTTPException`` 404 estable.
    """

    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="El autor no existe",
    )


def _duplicate_isbn() -> HTTPException:
    """Construir el error de ISBN duplicado.

    Precondiciones: persistencia detectó la restricción única.
    Postcondiciones: devuelve un ``HTTPException`` 409 estable.
    """

    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="El ISBN ya pertenece a otro libro",
    )


def _book_not_found() -> HTTPException:
    """Construir el error de libro inexistente.

    Precondiciones: ninguna.
    Postcondiciones: devuelve un ``HTTPException`` 404 estable.
    """

    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="El libro no existe",
    )


def _inventory_not_found() -> HTTPException:
    """Construir el error de ejemplar inexistente.

    Precondiciones: ninguna.
    Postcondiciones: devuelve un ``HTTPException`` 404 estable.
    """

    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="El ejemplar no existe",
    )


def _duplicate_inventory_code() -> HTTPException:
    """Construir el error de código de inventario duplicado.

    Precondiciones: persistencia detectó la restricción única.
    Postcondiciones: devuelve un ``HTTPException`` 409 estable.
    """

    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="El código de inventario ya pertenece a otro ejemplar",
    )


def _inactive_book() -> HTTPException:
    """Construir el conflicto por libro inactivo.

    Precondiciones: la operación requiere un libro activo.
    Postcondiciones: devuelve un ``HTTPException`` 409 estable.
    """

    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="El libro está inactivo",
    )


def _pending_loan() -> HTTPException:
    """Construir el conflicto por préstamo pendiente.

    Precondiciones: la baja encontró al menos un préstamo abierto.
    Postcondiciones: devuelve un ``HTTPException`` 409 estable.
    """

    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="La baja está bloqueada por un préstamo pendiente",
    )


def _inventory_unavailable() -> HTTPException:
    """Construir el conflicto por ejemplar no disponible.

    Precondiciones: el alta no satisface RB-07/RB-11.
    Postcondiciones: devuelve un ``HTTPException`` 409 estable.
    """

    return HTTPException(
        status_code=status.HTTP_409_CONFLICT,
        detail="El ejemplar no está disponible",
    )
