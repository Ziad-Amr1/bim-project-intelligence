from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class QualityFindingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    model_version_id: UUID
    element_id: UUID | None = None
    element_global_id: str | None = None
    rule_id: str
    severity: str
    category: str
    message: str
    status: str = "open"
    details: dict = Field(default_factory=dict)
    detected_at: datetime


from app.schemas.models import SpatialLocationResponse


class QualityReportResponse(BaseModel):
    model_version_id: UUID
    total: int
    by_severity: dict[str, int]
    items: list[QualityFindingResponse]


class SpatialElementSummary(BaseModel):
    id: UUID
    global_id: str
    category: str
    name: str | None = None
    level_name: str | None = None
    spatial: SpatialLocationResponse


class SpatialIssueItem(BaseModel):
    finding_id: UUID
    rule_id: str
    severity: str
    category: str
    message: str
    status: str = "open"
    element_global_id: str | None = None
    element_name: str | None = None
    element_category: str | None = None
    level_name: str | None = None
    spatial: SpatialLocationResponse | None = None


class SpatialIssuesResponse(BaseModel):
    model_version_id: UUID
    located_count: int
    unlocated_count: int
    elements_with_spatial_count: int
    elements: list[SpatialElementSummary]
    located_issues: list[SpatialIssueItem]
    unlocated_issues: list[SpatialIssueItem]
