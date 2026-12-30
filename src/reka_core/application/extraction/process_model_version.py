from uuid import UUID

from reka_core.application.ports import FileStorage, IfcParserPort, UoWFactory
from reka_core.domain.exceptions import EntityNotFoundError, InvalidStateTransitionError
from reka_core.domain.models.entities import ModelVersion, ModelVersionStatus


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

        try:
            content = self._storage.read(version.file_uri or "")
            import tempfile

            with tempfile.NamedTemporaryFile(suffix=".ifc", delete=False) as tmp:
                tmp.write(content)
                temp_path = tmp.name

            try:
                extracted = self._ifc_parser.parse(temp_path, model_version_id)
            finally:
                import os

                os.unlink(temp_path)

            with self._uow_factory() as uow:
                version = uow.models.get_version(model_version_id)
                if version is None:
                    raise EntityNotFoundError("ModelVersion", model_version_id)
                uow.elements.replace_for_version(model_version_id, extracted.elements)
                uow.quantities.replace_for_version(model_version_id, extracted.quantities)
                version.mark_processed(ifc_schema=extracted.schema)
                uow.models.update_version(version)
                uow.commit()
            return version

        except Exception as exc:
            with self._uow_factory() as uow:
                version = uow.models.get_version(model_version_id)
                if version is not None:
                    version.mark_failed(str(exc))
                    uow.models.update_version(version)
                    uow.commit()
            raise
