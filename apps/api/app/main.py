from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.core.config import Settings, get_settings
from app.core.dependencies import AppContainer
from app.core.logging import configure_logging
from reka_core.domain.exceptions import (
    DomainConflictError,
    DomainError,
    DomainValidationError,
    EntityNotFoundError,
    InvalidStateTransitionError,
)
from reka_core.infrastructure.persistence.seed import seed_demo_project


def create_app(
    settings: Settings | None = None,
    uow_factory=None,
    storage=None,
    job_queue=None,
    ifc_parser=None,
) -> FastAPI:
    configure_logging()
    settings = settings or get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.2.0-alpha.1",
        description="REKA (BIM Project Intelligence Platform) REST API — IFC ingestion, model data, QTO, quality, and revision analytics.",
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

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
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(DomainValidationError)
    async def handle_validation(request: Request, exc: DomainValidationError) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    @app.exception_handler(InvalidStateTransitionError)
    async def handle_state(request: Request, exc: InvalidStateTransitionError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(DomainConflictError)
    async def handle_conflict(request: Request, exc: DomainConflictError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(DomainError)
    async def handle_domain(request: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.get("/health", tags=["System"])
    def health() -> dict:
        return {"status": "ok", "service": "reka-api", "version": "0.2.0-alpha.1"}

    @app.get("/ready", tags=["System"])
    def ready() -> JSONResponse:
        try:
            container.list_projects.execute()
            return JSONResponse(content={"status": "ready"})
        except Exception as exc:
            return JSONResponse(status_code=503, content={"status": "not_ready", "detail": str(exc)})

    app.include_router(api_v1_router, prefix=settings.api_prefix)
    return app


app = create_app()
