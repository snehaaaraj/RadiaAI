"""
Radia AI - FastAPI application factory.

This module creates and configures the FastAPI application instance. It wires:
  - CORS middleware
  - request ID middleware (injects X-Request-ID and binds it to structlog context)
  - global exception handlers (translate domain exceptions to JSON error responses)
  - API versioned router
  - OpenAPI metadata

It deliberately contains NO business logic - that lives in services/.
"""

import time
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.api.v1.router import router as v1_router
from app.core.config import (
    ENTRA_REQUIRED_ENVIRONMENTS,
    AppSettings,
    AtlassianSettings,
    AzureBlobSettings,
    AzureOpenAISettings,
    AzureSearchSettings,
    EntraIDSettings,
    JamaSettings,
    SharePointSettings,
    get_configured_environment,
    get_settings,
)
from app.core.exceptions import RadiaBaseException
from app.core.logging import configure_logging, get_logger
from app.dependencies.container import lifespan
from app.schemas.common import ErrorDetail, ErrorResponse
from app.utils.request_id import generate_request_id, set_request_id

logger = get_logger(__name__)


class StartupConfigurationError(RuntimeError):
    """Raised when invalid configuration prevents a safe application startup."""


def _default_settings() -> AppSettings:
    """Provide non-production defaults for explicitly local or test environments."""
    return AppSettings.model_construct(
        app_name="Radia AI",
        environment="local",
        debug=False,
        log_level="INFO",
        api_prefix="/api/v1",
        allowed_origins=["http://localhost:5173", "http://localhost:3000"],
        retrieval_top_k=5,
        chunk_size=512,
        chunk_overlap=64,
        ingestion_queue_name="radia-ingestion",
        ingestion_max_attempts=5,
        ingestion_max_upload_bytes=4 * 1024 * 1024,
        azure_openai=AzureOpenAISettings.model_construct(
            endpoint="https://example.openai.azure.com",
            api_key="",
            api_version="2024-10-21",
            chat_deployment="gpt-4o",
            embedding_deployment="text-embedding-3-large",
            embedding_dimensions=3072,
            max_tokens=4096,
            temperature=0.0,
        ),
        azure_search=AzureSearchSettings.model_construct(
            endpoint="https://example.search.windows.net",
            api_key="",
            index_name="radia-documents",
            semantic_config_name="radia-semantic-config",
        ),
        azure_blob=AzureBlobSettings.model_construct(
            connection_string="DefaultEndpointsProtocol=https;AccountName=example;AccountKey=example;",
            container_name="radia-documents",
        ),
        entra=EntraIDSettings.model_construct(
            tenant_id="",
            client_id="",
            client_secret="",
            audience="",
        ),
        sharepoint=SharePointSettings.model_construct(
            tenant_id="",
            client_id="",
            client_secret="",
            site_url="",
            drive_name="Requirements Management",
            standards_folder="0. Reference Material/AI Reference Material",
            cache_ttl_seconds=300,
        ),
        jama=JamaSettings.model_construct(
            base_url="",
            api_version="v1",
            timeout_seconds=20.0,
            verify_ssl=True,
        ),
        atlassian=AtlassianSettings.model_construct(
            client_id="",
            client_secret="",
            redirect_uri="",
            credential_encryption_key="",
            credential_container_name="radia-user-secrets",
            timeout_seconds=15.0,
        ),
    )


def _resolve_settings() -> AppSettings:
    try:
        return get_settings()
    except ValidationError as exc:
        try:
            environment = get_configured_environment()
        except ValidationError as environment_exc:
            raise StartupConfigurationError(
                "Application startup configuration is invalid: ENVIRONMENT must be explicitly "
                "set to local, development, test, staging, or production."
            ) from environment_exc

        if environment in ("local", "development", "test"):
            return _default_settings().model_copy(update={"environment": environment})

        formatted_errors = []
        for error in exc.errors(include_url=False, include_input=False):
            location = ".".join(str(part) for part in error["loc"])
            if location in {"endpoint", "api_key", "chat_deployment", "embedding_deployment"}:
                location = f"azure_openai.{location}"
            formatted_errors.append(f"{location}: {error['msg']}")
        errors = "; ".join(formatted_errors)
        raise StartupConfigurationError(
            f"Application startup configuration is invalid for {environment}: {errors}"
        ) from exc


def _validate_auth_configuration(settings: AppSettings) -> None:
    """Refuse to start a deployed environment that would run without authentication."""
    if settings.environment in ENTRA_REQUIRED_ENVIRONMENTS and not settings.entra.is_configured:
        raise StartupConfigurationError(
            f"Microsoft Entra ID authentication is required in {settings.environment}: "
            "set ENTRA_TENANT_ID and ENTRA_CLIENT_ID."
        )
    if not settings.entra.is_configured:
        if settings.allows_local_auth_bypass:
            logger.warning(
                "auth_local_bypass_active",
                environment=settings.environment,
                roles=settings.local_dev_user_roles,
            )
        else:
            logger.error("auth_not_configured_requests_will_be_rejected")
    if settings.jama.has_base_url and not settings.jama.is_linking_configured:
        logger.warning(
            "jama_account_linking_disabled",
            reason="JAMA_CREDENTIAL_ENCRYPTION_KEY is not set",
        )


def create_app() -> FastAPI:
    """
    Application factory - returns a fully configured FastAPI instance.

    Using a factory function (instead of a module-level app = FastAPI())
    makes it trivial to create isolated test instances with different settings.
    """
    settings = _resolve_settings()
    configure_logging(settings)
    _validate_auth_configuration(settings)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Radia AI is an enterprise Retrieval-Augmented Generation platform "
            "that answers engineering questions grounded in indexed documents."
        ),
        docs_url="/api/docs" if settings.environment != "production" else None,
        redoc_url="/api/redoc" if settings.environment != "production" else None,
        openapi_url="/api/openapi.json" if settings.environment != "production" else None,
        lifespan=lifespan,
    )

    _register_middleware(app, settings)
    _register_exception_handlers(app)
    _register_routers(app, settings)

    return app


# ---------------------------------------------------------------------------
# Middleware
# ---------------------------------------------------------------------------


def _register_middleware(app: FastAPI, settings: AppSettings) -> None:
    """Attach all middleware to the application in correct order (outermost first)."""

    # CORS - must be outermost so preflight OPTIONS requests are handled correctly.
    # The optional origin regex supports Vercel preview deployments; disable it for
    # internal hosting so only the explicit origins are trusted.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_origin_regex=settings.allowed_origin_regex,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_id_and_timing_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """
        Per-request middleware that:
          1. Reads or generates a request ID (X-Request-ID header)
          2. Binds the request ID to structlog context variables so all logs
             from this request automatically include it
          3. Measures total request duration and logs it
          4. Echos the request ID in the response header
        """
        request_id = request.headers.get("X-Request-ID") or generate_request_id()
        set_request_id(request_id)

        # Make request_id available on request.state for endpoint handlers
        request.state.request_id = request_id

        import structlog

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            request_id=request_id,
            method=request.method,
            path=request.url.path,
        )

        start = time.monotonic()
        response = await call_next(request)
        elapsed_ms = round((time.monotonic() - start) * 1000, 2)

        response.headers["X-Request-ID"] = request_id

        logger.info(
            "http_request",
            status_code=response.status_code,
            elapsed_ms=elapsed_ms,
        )

        return response


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


def _register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers that convert exceptions to JSON."""

    @app.exception_handler(RadiaBaseException)
    async def radia_exception_handler(request: Request, exc: RadiaBaseException) -> JSONResponse:
        """Map domain exceptions to standardized JSON error responses."""
        logger.warning(
            "domain_exception",
            error_code=exc.error_code,
            message=exc.message,
            detail=exc.detail,
        )
        headers = (
            {"WWW-Authenticate": 'Bearer error="invalid_token"'}
            if exc.http_status == status.HTTP_401_UNAUTHORIZED
            else None
        )
        return JSONResponse(
            status_code=exc.http_status,
            headers=headers,
            content=ErrorResponse(
                error=ErrorDetail(
                    code=exc.error_code,
                    message=exc.message,
                    detail=exc.detail,
                ),
                request_id=getattr(request.state, "request_id", ""),
            ).model_dump(),
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        """Convert Pydantic validation errors to a consistent error envelope."""
        errors = exc.errors()
        if request.url.path.endswith(
            (
                "/jama/account",
                "/jama/account/test",
                "/violet/account",
                "/violet/account/test",
                "/mcp-gateway/tools/call",
                "/windrunner/atlassian/oauth/callback",
            )
        ):
            errors = [
                {key: value for key, value in error.items() if key not in {"input", "ctx"}}
                for error in errors
            ]
        logger.info("validation_error", error_count=len(errors))
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="VALIDATION_ERROR",
                    message="Request validation failed",
                    detail={"errors": errors},
                ),
                request_id=getattr(request.state, "request_id", ""),
            ).model_dump(),
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """
        Catch-all for unexpected exceptions.

        Logs the full traceback internally but returns a generic message to the
        caller - never expose stack traces in production responses.
        """
        logger.exception("unhandled_exception", exc_info=exc)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=ErrorResponse(
                error=ErrorDetail(
                    code="INTERNAL_ERROR",
                    message="An unexpected error occurred. Please try again later.",
                ),
                request_id=getattr(request.state, "request_id", ""),
            ).model_dump(),
        )


# ---------------------------------------------------------------------------
# Routers
# ---------------------------------------------------------------------------


def _register_routers(app: FastAPI, settings: AppSettings) -> None:
    """Mount versioned API routers."""
    app.include_router(v1_router, prefix=settings.api_prefix)

    @app.get("/", tags=["Root"])
    async def root() -> dict[str, str]:
        """Root endpoint - confirms the backend is running."""
        return {
            "message": "Radia AI Backend is successfully running",
            "status": "online",
            "version": settings.app_version,
            "docs": f"{settings.api_prefix.rstrip('/v1')}/docs"
            if settings.environment != "production"
            else "disabled in production",
            "health": f"{settings.api_prefix}/health",
        }


# ---------------------------------------------------------------------------
# Application instance - used by uvicorn
# ---------------------------------------------------------------------------

app = create_app()
