from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class UploadIfcCommand:
    project_id: UUID
    file_name: str
    content: bytes
    source_application: str
    source_model_identifier: str
    idempotency_key: str
    model_name: str | None = None
    discipline: str | None = None
    version_label: str | None = None
    ifc_schema: str | None = None
    export_configuration: str | None = None
