from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from reka_core.domain.exceptions import DomainValidationError, InvalidStateTransitionError
from reka_core.domain.shared import utc_now


class ModelVersionStatus(str, Enum):
    QUEUED = "queued"
    PROCESSING = "processing"
    PROCESSED = "processed"
    FAILED = "failed"


@dataclass
class Model:
    project_id: UUID
    name: str
    source_model_identifier: str
    discipline: str | None = None
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        self.name = (self.name or "").strip()
        self.source_model_identifier = (self.source_model_identifier or "").strip()
        self.discipline = self.discipline.strip() or None if self.discipline is not None else None
        if not self.name or not self.source_model_identifier:
            raise DomainValidationError("Model name and source_model_identifier are required")
        if len(self.name) > 200:
            raise DomainValidationError("Model name must be 200 characters or fewer")
        if len(self.source_model_identifier) > 255:
            raise DomainValidationError("source_model_identifier must be 255 characters or fewer")
        if self.discipline is not None and len(self.discipline) > 100:
            raise DomainValidationError("discipline must be 100 characters or fewer")


@dataclass
class ModelVersion:
    model_id: UUID
    version_label: str
    source_application: str
    file_name: str
    file_hash: str
    idempotency_key: str
    ifc_schema: str | None = None
    export_configuration: str | None = None
    file_uri: str | None = None
    file_size_bytes: int = 0
    status: ModelVersionStatus = ModelVersionStatus.QUEUED
    progress: float = 0.0
    processing_error: str | None = None
    processing_warnings: list[str] = field(default_factory=list)
    id: UUID = field(default_factory=uuid4)
    uploaded_at: datetime = field(default_factory=utc_now)
    processed_at: datetime | None = None

    def __post_init__(self) -> None:
        self.version_label = (self.version_label or "").strip()
        self.source_application = (self.source_application or "").strip()
        self.file_name = (self.file_name or "").strip()
        self.idempotency_key = (self.idempotency_key or "").strip()
        if self.ifc_schema is not None:
            self.ifc_schema = self.ifc_schema.strip().upper() or None
        if self.export_configuration is not None:
            self.export_configuration = self.export_configuration.strip() or None
        if not self.version_label or len(self.version_label) > 200:
            raise DomainValidationError("version_label is required and must be 200 characters or fewer")
        if not self.source_application or len(self.source_application) > 120:
            raise DomainValidationError(
                "source_application is required and must be 120 characters or fewer"
            )
        if not self.file_name or len(self.file_name) > 512:
            raise DomainValidationError("file_name is required and must be 512 characters or fewer")
        if not self.idempotency_key or len(self.idempotency_key) > 255:
            raise DomainValidationError(
                "idempotency_key is required and must be 255 characters or fewer"
            )
        if self.ifc_schema is not None and len(self.ifc_schema) > 64:
            raise DomainValidationError("ifc_schema must be 64 characters or fewer")
        if self.export_configuration is not None and len(self.export_configuration) > 255:
            raise DomainValidationError("export_configuration must be 255 characters or fewer")

    def start_processing(self) -> None:
        if self.status not in (ModelVersionStatus.QUEUED, ModelVersionStatus.FAILED):
            raise InvalidStateTransitionError(
                f"Cannot start processing from status '{self.status.value}'"
            )
        self.status = ModelVersionStatus.PROCESSING
        self.progress = 0.0
        self.processing_error = None
        self.processing_warnings = []
        self.processed_at = None

    def update_progress(self, progress: float) -> None:
        self.progress = max(0.0, min(100.0, progress))

    def mark_processed(self, ifc_schema: str | None = None) -> None:
        if self.status != ModelVersionStatus.PROCESSED and self.status != ModelVersionStatus.PROCESSING:
            raise InvalidStateTransitionError(
                f"Cannot mark version processed from status '{self.status.value}'"
            )
        self.status = ModelVersionStatus.PROCESSED
        self.progress = 100.0
        self.processed_at = utc_now()
        self.processing_error = None
        if ifc_schema:
            self.ifc_schema = ifc_schema

    def mark_failed(self, error_message: str) -> None:
        self.status = ModelVersionStatus.FAILED
        self.processing_error = error_message[:2000]
        self.processed_at = utc_now()
