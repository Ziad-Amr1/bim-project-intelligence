from uuid import UUID

from reka_core.application.ports import UoWFactory
from reka_core.domain.exceptions import EntityNotFoundError
from reka_core.domain.models.entities import ModelVersionStatus
from reka_core.domain.models.findings import FindingSeverity, QualityFinding

DEFAULT_REQUIRED_PROPERTIES: dict[str, tuple[str, ...]] = {
    "IfcWall": ("IsExternal",),
    "IfcWallStandardCase": ("IsExternal",),
    "IfcDoor": ("IsExternal",),
    "IfcWindow": ("IsExternal",),
    "IfcColumn": ("LoadBearing",),
    "IfcBeam": ("LoadBearing",),
}


class RunQualityChecksUseCase:
    def __init__(
        self,
        uow_factory: UoWFactory,
        required_properties: dict[str, tuple[str, ...]] | None = None,
    ) -> None:
        self._uow_factory = uow_factory
        self._required = required_properties or DEFAULT_REQUIRED_PROPERTIES

    def required_for(self, ifc_entity_type: str) -> tuple[str, ...]:
        return self._required.get(ifc_entity_type, ())

    def execute(self, model_version_id: UUID) -> list[QualityFinding]:
        with self._uow_factory() as uow:
            version = uow.models.get_version(model_version_id)
            if version is None:
                raise EntityNotFoundError("ModelVersion", model_version_id)
            if version.status != ModelVersionStatus.PROCESSED:
                raise EntityNotFoundError(
                    "Processed ModelVersion data (version is not processed yet)",
                    model_version_id,
                )

            elements = uow.elements.list_by_version(model_version_id)
            quantities = uow.quantities.list_by_version(model_version_id)
            quantities_by_element: dict[UUID, int] = {}
            for q in quantities:
                quantities_by_element[q.element_id] = quantities_by_element.get(q.element_id, 0) + 1

            findings: list[QualityFinding] = []
            for element in elements:
                missing = element.missing_required_properties(
                    self.required_for(element.ifc_entity_type)
                )
                if missing:
                    findings.append(
                        QualityFinding(
                            model_version_id=model_version_id,
                            element_id=element.id,
                            element_global_id=element.global_id,
                            rule_id="IDS-REQUIRED-PROPERTY",
                            severity=FindingSeverity.WARNING,
                            category="missing_data",
                            message=f"Missing required property/properties: {', '.join(missing)}",
                            details={"missing_properties": missing},
                        )
                    )

                if not element.type_name:
                    findings.append(
                        QualityFinding(
                            model_version_id=model_version_id,
                            element_id=element.id,
                            element_global_id=element.global_id,
                            rule_id="MODEL-MISSING-TYPE",
                            severity=FindingSeverity.WARNING,
                            category="consistency",
                            message=f"{element.ifc_entity_type} has no assigned type",
                        )
                    )

                if not element.level_name:
                    findings.append(
                        QualityFinding(
                            model_version_id=model_version_id,
                            element_id=element.id,
                            element_global_id=element.global_id,
                            rule_id="MODEL-MISSING-LEVEL",
                            severity=FindingSeverity.INFO,
                            category="spatial",
                            message=f"{element.ifc_entity_type} is not assigned to a building storey/level",
                        )
                    )

                if quantities_by_element.get(element.id, 0) == 0:
                    findings.append(
                        QualityFinding(
                            model_version_id=model_version_id,
                            element_id=element.id,
                            element_global_id=element.global_id,
                            rule_id="QTO-MISSING-QUANTITIES",
                            severity=FindingSeverity.INFO,
                            category="quantities",
                            message=f"{element.ifc_entity_type} has no extracted quantity sets",
                        )
                    )

            uow.findings.replace_for_version(model_version_id, findings)
            uow.commit()
            return findings

    def list_findings(
        self,
        model_version_id: UUID,
        severity: FindingSeverity | None = None,
        status: str | None = None,
    ) -> list[QualityFinding]:
        with self._uow_factory() as uow:
            return uow.findings.list_by_version(model_version_id, severity=severity, status=status)
