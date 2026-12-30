from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class OverviewKpisResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    total_elements: int
    total_types: int
    levels_count: int
    total_area_m2: float
    total_volume_m3: float
    doors_count: int
    windows_count: int
    walls_count: int
    completeness_percent: float
    missing_properties_elements: int
    quality_findings_total: int
    quality_errors: int
    quality_warnings: int
    quality_info: int


class CategoryStatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category: str
    count: int
    share_percent: float
    area_m2: float | None = None


class LevelStatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    level: str
    count: int


class MaterialStatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    material: str
    element_count: int


class RuleStatResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rule_id: str
    severity: str
    count: int


class ProjectOverviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    project_id: UUID
    project_name: str
    project_code: str | None = None
    models_count: int
    versions_count: int
    selected_version: "ModelVersionSummary | None" = None
    kpis: OverviewKpisResponse
    elements_by_category: list[CategoryStatResponse]
    elements_by_level: list[LevelStatResponse]
    materials: list[MaterialStatResponse]
    findings_by_rule: list[RuleStatResponse]
    recent_versions: list["ModelVersionSummary"]


class ModelVersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    model_id: UUID
    version_label: str
    source_application: str
    ifc_schema: str | None = None
    status: str
    progress: float
    file_name: str
    uploaded_at: datetime
    processed_at: datetime | None = None
