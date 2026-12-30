from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from reka_core.domain.projects.entities import Project


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    code: str | None = Field(default=None, max_length=64)
    description: str | None = None


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    code: str | None = None
    description: str | None = None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_domain(cls, project: Project) -> "ProjectResponse":
        return cls.model_validate(project)


from app.schemas.models import ModelVersionResponse, ModelWithVersionsResponse


class ProjectDetailResponse(BaseModel):
    project: ProjectResponse
    models: list[ModelWithVersionsResponse]
    versions: list[ModelVersionResponse]
