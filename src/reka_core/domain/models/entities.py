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
        self.name = self.name.strip()
        self.source_model_identifier = self.source_model_identifier.strip()
        if not self.name or not self.source_model_identifier:
            raise DomainValidationError("Model name and source_model_identifier are required")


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
    id: UUID = field(default_factory=uuid4)
    uploaded_at: datetime = field(default_factory=utc_now)
    processed_at: datetime | None = None

    def start_processing(self) -> None:
        if self.status not in (ModelVersionStatus.QUEUED, ModelVersionStatus.FAILED):
            raise InvalidStateTransitionError(
                f"Cannot start processing from status '{self.status.value}'"
            )
        self.status = ModelVersionStatus.PROCESSING
        self.progress = 0.0
        self.processing_error = None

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
