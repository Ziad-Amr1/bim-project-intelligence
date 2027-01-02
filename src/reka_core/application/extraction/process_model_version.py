import logging
import os
import tempfile
from uuid import UUID

from reka_core.application.ports import FileStorage, IfcParserPort, UoWFactory
from reka_core.domain.exceptions import (
    DomainValidationError,
    EntityNotFoundError,
    InvalidStateTransitionError,
)
from reka_core.domain.models.entities import ModelVersion, ModelVersionStatus

logger = logging.getLogger(__name__)


class ProcessModelVersionUseCase:
    def __init__(
        self,
        uow_factory: UoWFactory,
        storage: FileStorage,
        ifc_parser: IfcParserPort,
    ) -> None:
        self._uow_factory = uow_factory
        self._storage = storage
        self._ifc_parser = ifc_parser

    def execute(self, model_version_id: UUID) -> ModelVersion:
        with self._uow_factory() as uow:
            version = uow.models.get_version(model_version_id)
            if version is None:
                raise EntityNotFoundError("ModelVersion", model_version_id)
            if version.status == ModelVersionStatus.PROCESSED:
                return version
            if version.status == ModelVersionStatus.PROCESSING:
                raise InvalidStateTransitionError(
                    f"ModelVersion {model_version_id} is already being processed"
                )
            version.start_processing()
            uow.models.update_version(version)
            uow.commit()

        temp_path: str | None = None
        try:
            resolver = getattr(self._storage, "resolve_local_path", None)
            if callable(resolver):
                parse_path = resolver(version.file_uri or "")
            else:
                content = self._storage.read(version.file_uri or "")
                with tempfile.NamedTemporaryFile(suffix=".ifc", delete=False) as tmp:
                    tmp.write(content)
                    temp_path = tmp.name
                parse_path = temp_path

            extracted = self._ifc_parser.parse(parse_path, model_version_id)
            warnings = list(getattr(extracted, "warnings", None) or [])
            self._validate_element_identities(extracted.elements)
            for element in extracted.elements:
                element.global_id = element.global_id.strip()
            for quantity in extracted.quantities:
                quantity.element_global_id = quantity.element_global_id.strip()

            with self._uow_factory() as uow:
                version = uow.models.get_version(model_version_id)
                if version is None:
                    raise EntityNotFoundError("ModelVersion", model_version_id)
                uow.elements.replace_for_version(model_version_id, extracted.elements)
                uow.quantities.replace_for_version(model_version_id, extracted.quantities)
                version.processing_warnings = warnings
                version.mark_processed(ifc_schema=extracted.schema)
                uow.models.update_version(version)
                uow.commit()
            for warning in warnings[:20]:
                logger.warning("IFC extraction warning (version %s): %s", model_version_id, warning)
            if len(warnings) > 20:
                logger.warning(
                    "IFC extraction warnings log limit reached (version %s): %d additional warning(s)",
                    model_version_id,
                    len(warnings) - 20,
                )
            return version

        except Exception as exc:
            with self._uow_factory() as uow:
                version = uow.models.get_version(model_version_id)
                if version is not None:
                    version.mark_failed(str(exc))
                    uow.models.update_version(version)
                    uow.commit()
            raise
        finally:
            if temp_path is not None:
                try:
                    os.unlink(temp_path)
                except OSError:
                    logger.warning("Could not remove temporary IFC file %s", temp_path)

    @staticmethod
    def _validate_element_identities(elements) -> None:
        missing = sum(1 for e in elements if not (e.global_id or "").strip())
        if missing:
            raise DomainValidationError(
                f"IFC contains {missing} element(s) without a GlobalId; "
                "GlobalId is required for element identity and revision matching"
            )
        seen: set[str] = set()
        duplicates: list[str] = []
        for e in elements:
            gid = e.global_id.strip()
            if gid in seen:
                if gid not in duplicates:
                    duplicates.append(gid)
            else:
                seen.add(gid)
        extra_count = len(elements) - len(seen)
        if extra_count:
            raise DomainValidationError(
                f"IFC contains duplicate element GlobalIds ({extra_count} duplicate occurrence(s) across "
                f"{len(duplicates)} GlobalId value(s); e.g. {', '.join(duplicates[:5])}). "
                "Each element must have a unique GlobalId within a model version."
            )
