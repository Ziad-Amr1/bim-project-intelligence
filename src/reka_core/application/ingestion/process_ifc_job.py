from uuid import UUID

from reka_core.application.extraction.process_model_version import ProcessModelVersionUseCase
from reka_core.application.validation.run_quality_checks import RunQualityChecksUseCase
from reka_core.domain.models.entities import ModelVersion


class ProcessIfcJobUseCase:
    def __init__(
        self,
        process_model_version: ProcessModelVersionUseCase,
        run_quality_checks: RunQualityChecksUseCase,
    ) -> None:
        self._process_model_version = process_model_version
        self._run_quality_checks = run_quality_checks

    def execute(self, model_version_id: UUID) -> ModelVersion:
        version = self._process_model_version.execute(model_version_id)
        self._run_quality_checks.execute(model_version_id)
        return version
