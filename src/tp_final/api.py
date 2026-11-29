"""Aplicación web y API de la biblioteca."""

from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, status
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
)
from tp_final.errors import (
    DuplicateEmailError,
    InvalidCredentialsError,
    LinkConflictError,
    SocioNotFoundError,
    UserNotFoundError,
)
from tp_final.repositories.accounts import AccountRepository
from tp_final.repositories.catalog import CatalogRepository
from tp_final.schemas import (
    CatalogItem,
    Credentials,
    CurrentUser,
    LinkSocioRequest,
    LinkSocioResponse,
    RegisteredUser,
    TokenResponse,
)
from tp_final.security import PasswordManager, TokenManager
from tp_final.services.auth import AuthService
from tp_final.services.links import LinkService

PACKAGE_DIR = Path(__file__).resolve().parent
STATIC_DIR = PACKAGE_DIR / "static"
LOGIN_HTML = PACKAGE_DIR / "templates" / "login.html"


def create_app(
    settings: Settings | None = None, engine: Engine | None = None
) -> FastAPI:
    """Construir la aplicación con dependencias reemplazables en pruebas."""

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

    register_routes(app)
    return app


def register_routes(app: FastAPI) -> None:
    """Definir los contratos HTTP de la Etapa 8."""

    @app.get("/login", include_in_schema=False)
    def login_view() -> FileResponse:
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
        return request.app.state.catalog.list_active(session)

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
