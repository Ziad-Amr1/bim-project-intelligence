import hashlib
from uuid import UUID, uuid4

from reka_core.application.ingestion.dto import UploadIfcCommand
from reka_core.application.ports import FileStorage, JobQueue, UoWFactory
from reka_core.domain.exceptions import DomainValidationError, EntityNotFoundError
from reka_core.domain.models.entities import Model, ModelVersion
from reka_core.domain.shared import utc_now

IFC_STEP_MAGIC = b"ISO-10303-21"


class UploadIfcModelUseCase:
    def __init__(
        self,
        uow_factory: UoWFactory,
        storage: FileStorage,
        job_queue: JobQueue,
        max_file_size_mb: int = 500,
    ) -> None:
        self._uow_factory = uow_factory
        self._storage = storage
        self._job_queue = job_queue
        self._max_bytes = max_file_size_mb * 1024 * 1024

    def execute(self, command: UploadIfcCommand) -> ModelVersion:
        self._validate_file(command)
        file_hash = hashlib.sha256(command.content).hexdigest()

        with self._uow_factory() as uow:
            project = uow.projects.get(command.project_id)
            if project is None:
                raise EntityNotFoundError("Project", command.project_id)

            existing = uow.models.find_version_by_idempotency_key(command.idempotency_key)
            if existing is not None:
                return existing

            model = uow.models.find_model_by_identifier(
                project.id, command.source_model_identifier
            )
            if model is None:
                model_name = (command.model_name or command.source_model_identifier).strip()
                model = Model(
                    project_id=project.id,
                    name=model_name,
                    source_model_identifier=command.source_model_identifier.strip(),
                    discipline=command.discipline,
                )
                uow.models.add_model(model)

            storage_key = f"projects/{project.id}/models/{model.id}/{uuid4().hex}_{command.file_name}"
            file_uri = self._storage.save(storage_key, command.content)
            schema_hint = command.ifc_schema or self._detect_schema_hint(command.content)

            version = ModelVersion(
                model_id=model.id,
                version_label=command.version_label or utc_now().strftime("%Y-%m-%d %H:%M UTC"),
                source_application=command.source_application.strip() or "Unknown",
                file_name=command.file_name,
                file_hash=file_hash,
                idempotency_key=command.idempotency_key,
                ifc_schema=schema_hint,
                export_configuration=command.export_configuration,
                file_uri=file_uri,
                file_size_bytes=len(command.content),
            )
            uow.models.add_version(version)
            uow.commit()

        self._job_queue.enqueue_ifc_processing(version.id)
        return version

    def _validate_file(self, command: UploadIfcCommand) -> None:
        if not command.file_name.lower().endswith(".ifc"):
            raise DomainValidationError("Only .ifc files are accepted")
        if not command.content:
            raise DomainValidationError("Uploaded IFC file is empty")
        if len(command.content) > self._max_bytes:
            raise DomainValidationError(
                f"IFC file exceeds the maximum size of {self._max_bytes // (1024 * 1024)} MB"
            )
        if IFC_STEP_MAGIC not in command.content[:4096].upper():
            raise DomainValidationError("File does not contain a valid IFC STEP header")
        if not command.idempotency_key.strip():
            raise DomainValidationError("idempotency_key is required")
        if not command.source_application.strip():
            raise DomainValidationError("source_application is required")

    @staticmethod
    def _detect_schema_hint(content: bytes) -> str | None:
        head = content[:8000].decode("utf-8", errors="ignore").upper()
        if "FILE_SCHEMA" in head:
            segment = head.split("FILE_SCHEMA", 1)[1][:120]
            if "IFC4X3" in segment:
                return "IFC4X3_ADD2" if "ADD2" in segment else "IFC4X3"
            if "IFC4" in segment:
                return "IFC4"
            if "IFC2X3" in segment or "IFC2X" in segment:
                return "IFC2X3"
        return None
