from uuid import UUID

from pydantic import BaseModel, ConfigDict

class QuantityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    element_id: UUID
    element_global_id: str
    element_category: str
    name: str
    kind: str
    value: float
    unit: str
    source_type: str
    qset_name: str | None = None
    is_estimated: bool = False


class QuantityReportResponse(BaseModel):
    model_version_id: UUID
    total_items: int
    totals_by_kind: dict[str, float]
    items: list[QuantityResponse]
