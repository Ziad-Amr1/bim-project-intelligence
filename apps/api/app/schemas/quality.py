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


class QualityReportResponse(BaseModel):
    model_version_id: UUID
    total: int
    by_severity: dict[str, int]
    items: list[QualityFindingResponse]
