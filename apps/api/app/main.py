from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.dependencies import AppContainer
from app.core.logging import configure_logging
from reka_core.diagnostics import (
    configure_structured_logging,
    make_diagnostic_error,
    record_diagnostic_error,
)
from reka_core.domain.exceptions import (
    DomainConflictError,
    DomainError,
    DomainValidationError,
    EntityNotFoundError,
    InvalidStateTransitionError,
)
from reka_core.infrastructure.persistence.seed import seed_demo_project

APP_VERSION = "0.3.1"
DIAGNOSTIC_HEADER = "X-REKA-Diagnostic-ID"


def _error_response(
    request: Request,
    status_code: int,
    error_code: str,
    exc: BaseException,
    *,
    safe_detail: str | None = None,
) -> JSONResponse:
    diag_id = getattr(request.state, "diagnostic_id", None) or str(uuid4())
    diag = make_diagnostic_error(
        error_code,
        technical_message=str(exc),
        application_version=APP_VERSION,
        diagnostic_id=diag_id,
        exc=exc,
        context={"method": request.method, "path": request.url.path},
    )
    if status_code >= 500 or diag.severity in ("error", "critical"):
        record_diagnostic_error(diag)
    body = {"detail": safe_detail if safe_detail is not None else str(exc), **diag.to_user_dict()}
    return JSONResponse(
        status_code=status_code,
        content=body,
        headers={DIAGNOSTIC_HEADER: diag.diagnostic_id},
    )


def create_app(
    settings: Settings | None = None,
    uow_factory=None,
    storage=None,
    job_queue=None,
    ifc_parser=None,
) -> FastAPI:
    configure_logging()
    configure_structured_logging("api", app_version=APP_VERSION)
    settings = settings or get_settings()

    app = FastAPI(
        title=settings.app_name,
        version=APP_VERSION,
        description="REKA (BIM Project Intelligence Platform) REST API — IFC ingestion, model data, QTO, quality, diagnostics, and revision analytics.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[DIAGNOSTIC_HEADER],
    )

    @app.middleware("http")
    async def attach_diagnostic_id(request: Request, call_next):
        diag_id = request.headers.get(DIAGNOSTIC_HEADER) or str(uuid4())
        request.state.diagnostic_id = diag_id
        response = await call_next(request)
        response.headers[DIAGNOSTIC_HEADER] = diag_id
        return response

    container = AppContainer(
        settings=settings,
        uow_factory=uow_factory,
        storage=storage,
        job_queue=job_queue,
        ifc_parser=ifc_parser,
    )
    app.state.container = container

    if settings.seed_demo_data:
        seed_demo_project(container.uow_factory, container.run_quality_checks)

    @app.exception_handler(EntityNotFoundError)
    async def handle_not_found(request: Request, exc: EntityNotFoundError) -> JSONResponse:
        return _error_response(request, 404, "REKA-API-003", exc)

    @app.exception_handler(DomainValidationError)
    async def handle_validation(request: Request, exc: DomainValidationError) -> JSONResponse:
        return _error_response(request, 422, "REKA-API-002", exc)

    @app.exception_handler(InvalidStateTransitionError)
    async def handle_state(request: Request, exc: InvalidStateTransitionError) -> JSONResponse:
        return _error_response(request, 409, "REKA-API-004", exc)

    @app.exception_handler(DomainConflictError)
    async def handle_conflict(request: Request, exc: DomainConflictError) -> JSONResponse:
        return _error_response(request, 409, "REKA-API-004", exc)

    @app.exception_handler(DomainError)
    async def handle_domain(request: Request, exc: DomainError) -> JSONResponse:
        return _error_response(request, 400, "REKA-API-002", exc)

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        return _error_response(
            request,
            500,
            "REKA-API-005",
            exc,
            safe_detail="REKA encountered an unexpected server error. Export a Diagnostic Report for details.",
        )

    @app.get("/health", tags=["System"])
    def health() -> dict:
        return {"status": "ok", "service": "reka-api", "version": APP_VERSION}

    @app.get("/ready", tags=["System"])
    def ready() -> JSONResponse:
        try:
            with container.uow_factory() as uow:
                uow.projects.get_by_code("__reka_healthcheck__")
            return JSONResponse(content={"status": "ready"})
        except Exception:
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "detail": "Database connectivity check failed"},
            )

    app.include_router(api_v1_router, prefix=settings.api_prefix)
    return app


app = create_app()
