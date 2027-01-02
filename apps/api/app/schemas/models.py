from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ModelVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    model_id: UUID
    version_label: str
    source_application: str
    ifc_schema: str | None = None
    export_configuration: str | None = None
    file_name: str
    file_size_bytes: int
    file_hash: str
    status: str
    progress: float
    processing_error: str | None = None
    processing_warnings: list[str] = Field(default_factory=list)
    uploaded_at: datetime
    processed_at: datetime | None = None


class UploadIfcResponse(BaseModel):
    model_version_id: UUID
    status: str
    message: str
    model_version: ModelVersionResponse


class ModelResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    name: str
    source_model_identifier: str
    discipline: str | None = None
    created_at: datetime


class ModelWithVersionsResponse(BaseModel):
    model: ModelResponse
    versions: list[ModelVersionResponse]


class PropertyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    pset_name: str
    name: str
    value: str | int | float | bool | None = None
    data_type: str = "string"
    unit: str | None = None
    source_path: str | None = None


class SpatialLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    x: float
    y: float
    z: float
    min_x: float | None = None
    min_y: float | None = None
    min_z: float | None = None
    max_x: float | None = None
    max_y: float | None = None
    max_z: float | None = None
    source: str = "ifc_placement"


class ElementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    global_id: str
    ifc_entity_type: str
    category: str
    name: str | None = None
    object_type: str | None = None
    type_name: str | None = None
    level_name: str | None = None
    is_external: bool | None = None
    material_names: list[str] = Field(default_factory=list)
    properties: list[PropertyResponse] = Field(default_factory=list)
    spatial: SpatialLocationResponse | None = None


class ElementListResponse(BaseModel):
    model_version_id: UUID
    total: int
    limit: int
    offset: int
    items: list[ElementResponse]


class FieldDiffResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    field: str
    old_value: str | None = None
    new_value: str | None = None


class ElementChangeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    global_id: str
    change_type: str
    category: str | None = None
    changed_fields: list[str] = Field(default_factory=list)
    field_diffs: list[FieldDiffResponse] = Field(default_factory=list)


class VersionComparisonResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    base_version_id: UUID
    target_version_id: UUID
    added_count: int
    removed_count: int
    changed_count: int
    unchanged_count: int
    changes: list[ElementChangeResponse]
