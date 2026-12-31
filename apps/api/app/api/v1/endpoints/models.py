from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile

from app.core.dependencies import AppContainer, get_container
from app.schemas.models import (
    ElementListResponse,
    ElementResponse,
    ModelResponse,
    ModelVersionResponse,
    ModelWithVersionsResponse,
    UploadIfcResponse,
    VersionComparisonResponse,
)
from reka_core.application.ingestion.dto import UploadIfcCommand
from reka_core.domain.exceptions import DomainValidationError, EntityNotFoundError

router = APIRouter(tags=["Models & IFC"])


@router.get("/projects/{project_id}/models", response_model=list[ModelWithVersionsResponse])
def list_project_models(
    project_id: UUID,
    container: AppContainer = Depends(get_container),
):
    _, models, versions = container.get_project_details.execute(project_id)
    return [
        ModelWithVersionsResponse(
            model=ModelResponse.model_validate(m),
            versions=[
                ModelVersionResponse.model_validate(v)
                for v in versions
                if v.model_id == m.id
            ],
        )
        for m in models
    ]


async def _read_upload_limited(upload: UploadFile, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(1024 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"IFC file exceeds the maximum size of {max_bytes // (1024 * 1024)} MB",
            )
        chunks.append(chunk)
    content = b"".join(chunks)
    if not content:
        raise DomainValidationError("Uploaded IFC file is empty")
    return content


@router.post("/projects/{project_id}/models", response_model=UploadIfcResponse, status_code=202)
async def upload_ifc_model(
    project_id: UUID,
    file: UploadFile = File(...),
    source_application: str = Form(default="Revit"),
    source_model_identifier: str = Form(...),
    idempotency_key: str | None = Form(default=None),
    model_name: str | None = Form(default=None),
    discipline: str | None = Form(default=None),
    model_version_label: str | None = Form(default=None),
    ifc_schema: str | None = Form(default=None),
    export_configuration: str | None = Form(default=None),
    container: AppContainer = Depends(get_container),
):
    max_bytes = container.settings.max_upload_size_mb * 1024 * 1024
    content = await _read_upload_limited(file, max_bytes)
    idem = idempotency_key or uuid4().hex
    command = UploadIfcCommand(
        project_id=project_id,
        file_name=file.filename or "model.ifc",
        content=content,
        source_application=source_application,
        source_model_identifier=source_model_identifier,
        idempotency_key=idem,
        model_name=model_name,
        discipline=discipline,
        version_label=model_version_label,
        ifc_schema=ifc_schema,
        export_configuration=export_configuration,
    )
    version = container.upload_ifc.execute(command)
    return UploadIfcResponse(
        model_version_id=version.id,
        status=version.status.value,
        message="IFC accepted for processing",
        model_version=ModelVersionResponse.model_validate(version),
    )


@router.get("/model-versions/{model_version_id}", response_model=ModelVersionResponse)
def get_model_version(
    model_version_id: UUID,
    container: AppContainer = Depends(get_container),
):
    version = container.get_version_or_404(model_version_id)
    return ModelVersionResponse.model_validate(version)


@router.post("/model-versions/{model_version_id}/process", response_model=ModelVersionResponse)
def process_model_version_now(
    model_version_id: UUID,
    container: AppContainer = Depends(get_container),
):
    container.get_version_or_404(model_version_id)
    version = container.process_ifc_job.execute(model_version_id)
    return ModelVersionResponse.model_validate(version)


@router.get("/model-versions/{model_version_id}/elements", response_model=ElementListResponse)
def list_elements(
    model_version_id: UUID,
    category: str | None = Query(default=None),
    level: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    container: AppContainer = Depends(get_container),
):
    items, total = container.list_elements.execute(
        model_version_id,
        category=category,
        level=level,
        search=search,
        limit=limit,
        offset=offset,
    )
    return ElementListResponse(
        model_version_id=model_version_id,
        total=total,
        limit=limit,
        offset=offset,
        items=[ElementResponse.model_validate(e) for e in items],
    )


@router.get(
    "/model-versions/{model_version_id}/compare/{other_version_id}",
    response_model=VersionComparisonResponse,
)
def compare_model_versions(
    model_version_id: UUID,
    other_version_id: UUID,
    container: AppContainer = Depends(get_container),
):
    result = container.compare_versions.execute(model_version_id, other_version_id)
    return VersionComparisonResponse.model_validate(result)
