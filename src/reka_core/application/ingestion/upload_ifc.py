import hashlib
from uuid import uuid4

from reka_core.application.ingestion.dto import UploadIfcCommand
from reka_core.application.ports import FileStorage, JobQueue, UoWFactory
from reka_core.domain.exceptions import (
    DomainConflictError,
    DomainValidationError,
    EntityNotFoundError,
)
from reka_core.domain.models.entities import Model, ModelVersion, ModelVersionStatus
from reka_core.domain.shared import utc_now

IFC_STEP_MAGIC = b"ISO-10303-21"
_MAX_CONFLICT_RETRIES = 3


def _safe_file_name(raw_name: str) -> str:
    normalized = (raw_name or "").replace("\\", "/").strip()
    base = normalized.rsplit("/", 1)[-1].strip()
    base = "".join(ch for ch in base if ch.isprintable() and ch not in '<>:"|?*').strip().rstrip(".")
    if not base or base in {".", ".."}:
        base = "model.ifc"
    if len(base) > 512:
        stem, dot, ext = base.rpartition(".")
        suffix = f".{ext}" if dot and len(ext) <= 16 else ""
        base = base[: 512 - len(suffix)] + suffix
    return base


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
        file_name = _safe_file_name(command.file_name)
        self._validate_file(command, file_name)
        content = command.content
        file_hash = hashlib.sha256(content).hexdigest()
        idempotency_key = command.idempotency_key.strip()
        source_model_identifier = command.source_model_identifier.strip()
        source_application = command.source_application.strip()
        version_label = (command.version_label or "").strip() or utc_now().strftime("%Y-%m-%d %H:%M UTC")
        ifc_schema = (command.ifc_schema.strip().upper() if command.ifc_schema else None) or self._detect_schema_hint(
            content
        )
        export_configuration = (
            command.export_configuration.strip() if command.export_configuration else None
        ) or None

        model = self._ensure_model(command, source_model_identifier)

        with self._uow_factory() as uow:
            existing = uow.models.find_version_by_idempotency_key(
                idempotency_key, model_id=model.id
            )
        if existing is not None:
            self._ensure_same_content(existing, file_hash)
            return existing

        storage_key = f"projects/{model.project_id}/models/{model.id}/{uuid4().hex}_{file_name}"
        file_uri = self._storage.save(storage_key, content)

        candidate = ModelVersion(
            model_id=model.id,
            version_label=version_label,
            source_application=source_application,
            file_name=file_name,
            file_hash=file_hash,
            idempotency_key=idempotency_key,
            ifc_schema=ifc_schema,
            export_configuration=export_configuration,
            file_uri=file_uri,
            file_size_bytes=len(content),
        )
        for _ in range(_MAX_CONFLICT_RETRIES):
            try:
                with self._uow_factory() as uow:
                    uow.models.add_version(candidate)
                    uow.commit()
                break
            except DomainConflictError:
                with self._uow_factory() as uow:
                    winner = uow.models.find_version_by_idempotency_key(
                        idempotency_key, model_id=model.id
                    )
                if winner is not None:
                    self._ensure_same_content(winner, file_hash)
                    return winner
                continue
        else:
            raise DomainConflictError(
                f"Concurrent upload conflict for idempotency_key '{idempotency_key}' could not be resolved"
            )

        try:
            self._job_queue.enqueue_ifc_processing(candidate.id)
        except Exception as exc:
            with self._uow_factory() as uow:
                failed = uow.models.get_version(candidate.id)
                if failed is not None and failed.status != ModelVersionStatus.PROCESSED:
                    failed.mark_failed(f"Failed to enqueue processing job: {exc}")
                    uow.models.update_version(failed)
                    uow.commit()
            raise
        return candidate

    def _ensure_model(self, command: UploadIfcCommand, source_model_identifier: str) -> Model:
        model_name = (command.model_name or "").strip() or source_model_identifier
        for _ in range(_MAX_CONFLICT_RETRIES):
            with self._uow_factory() as uow:
                project = uow.projects.get(command.project_id)
                if project is None:
                    raise EntityNotFoundError("Project", command.project_id)
                model = uow.models.find_model_by_identifier(project.id, source_model_identifier)
                if model is not None:
                    return model
                model = Model(
                    project_id=project.id,
                    name=model_name,
                    source_model_identifier=source_model_identifier,
                    discipline=command.discipline,
                )
                try:
                    uow.models.add_model(model)
                    uow.commit()
                    return model
                except DomainConflictError:
                    uow.rollback()
                    continue
        raise DomainConflictError(
            f"Concurrent model creation conflict for source_model_identifier '{source_model_identifier}'"
        )

    @staticmethod
    def _ensure_same_content(existing: ModelVersion, file_hash: str) -> None:
        if existing.file_hash != file_hash:
            raise DomainConflictError(
                f"idempotency_key '{existing.idempotency_key}' was already used for a different IFC file "
                "in this model; use a new idempotency_key for new content"
            )

    def _validate_file(self, command: UploadIfcCommand, file_name: str) -> None:
        if not file_name.lower().endswith(".ifc"):
            raise DomainValidationError("Only .ifc files are accepted")
        if not command.content:
            raise DomainValidationError("Uploaded IFC file is empty")
        if len(command.content) > self._max_bytes:
            raise DomainValidationError(
                f"IFC file exceeds the maximum size of {self._max_bytes // (1024 * 1024)} MB"
            )
        if IFC_STEP_MAGIC not in command.content[:4096].upper():
            raise DomainValidationError("File does not contain a valid IFC STEP header")
        idempotency_key = (command.idempotency_key or "").strip()
        if not idempotency_key or len(idempotency_key) > 255:
            raise DomainValidationError("idempotency_key is required and must be 255 characters or fewer")
        identifier = (command.source_model_identifier or "").strip()
        if not identifier or len(identifier) > 255:
            raise DomainValidationError(
                "source_model_identifier is required and must be 255 characters or fewer"
            )
        app_name = (command.source_application or "").strip()
        if not app_name or len(app_name) > 120:
            raise DomainValidationError(
                "source_application is required and must be 120 characters or fewer"
            )
        export_config = (command.export_configuration or "").strip()
        if len(export_config) > 255:
            raise DomainValidationError("export_configuration must be 255 characters or fewer")
        version_label = (command.version_label or "").strip()
        if len(version_label) > 200:
            raise DomainValidationError("version_label must be 200 characters or fewer")
        discipline = (command.discipline or "").strip()
        if len(discipline) > 100:
            raise DomainValidationError("discipline must be 100 characters or fewer")
        model_name = (command.model_name or "").strip()
        if len(model_name) > 200:
            raise DomainValidationError("model_name must be 200 characters or fewer")
        if command.ifc_schema and len(command.ifc_schema.strip()) > 64:
            raise DomainValidationError("ifc_schema must be 64 characters or fewer")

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
