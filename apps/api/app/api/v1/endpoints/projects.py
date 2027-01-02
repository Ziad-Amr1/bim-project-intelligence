from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response

from app.core.dependencies import AppContainer, get_container
from app.schemas.models import ModelVersionResponse, ModelWithVersionsResponse
from app.schemas.overview import ProjectOverviewResponse
from app.schemas.projects import ProjectCreate, ProjectDetailResponse, ProjectResponse

router = APIRouter(prefix="/projects", tags=["Projects"])


@router.get("", response_model=list[ProjectResponse])
def list_projects(container: AppContainer = Depends(get_container)):
    return [ProjectResponse.from_domain(p) for p in container.list_projects.execute()]


@router.post("", response_model=ProjectResponse, status_code=201)
def create_project(
    payload: ProjectCreate,
    container: AppContainer = Depends(get_container),
):
    project = container.create_project.execute(
        name=payload.name, code=payload.code, description=payload.description
    )
    return ProjectResponse.from_domain(project)


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project(project_id: UUID, container: AppContainer = Depends(get_container)):
    project, models, versions = container.get_project_details.execute(project_id)
    models_payload = []
    for model in models:
        model_versions = [v for v in versions if v.model_id == model.id]
        models_payload.append(
            ModelWithVersionsResponse(
                model=model,
                versions=[ModelVersionResponse.model_validate(v) for v in model_versions],
            )
        )
    return ProjectDetailResponse(
        project=ProjectResponse.from_domain(project),
        models=models_payload,
        versions=[ModelVersionResponse.model_validate(v) for v in versions],
    )


@router.get("/{project_id}/overview", response_model=ProjectOverviewResponse)
def get_project_overview(
    project_id: UUID,
    model_version_id: UUID | None = Query(default=None),
    container: AppContainer = Depends(get_container),
):
    data = container.get_project_overview.execute(project_id, model_version_id)
    return ProjectOverviewResponse.model_validate(data)


@router.delete("/{project_id}", status_code=204)
def delete_project(
    project_id: UUID,
    container: AppContainer = Depends(get_container),
):
    container.delete_project.execute(project_id)
    return Response(status_code=204)
