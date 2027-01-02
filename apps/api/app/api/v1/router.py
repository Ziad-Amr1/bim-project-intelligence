from fastapi import APIRouter

from app.api.v1.endpoints import diagnostics, models, projects, quantities, quality

api_v1_router = APIRouter()
api_v1_router.include_router(projects.router)
api_v1_router.include_router(models.router)
api_v1_router.include_router(quantities.router)
api_v1_router.include_router(quality.router)
api_v1_router.include_router(diagnostics.router)
