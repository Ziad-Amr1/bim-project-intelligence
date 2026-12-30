from collections import Counter, defaultdict
from uuid import UUID

from reka_core.application.analytics.dto import (
    CategoryStat,
    LevelStat,
    MaterialStat,
    OverviewKpis,
    ProjectOverviewData,
    RuleStat,
)
from reka_core.application.ports import UoWFactory
from reka_core.application.validation.run_quality_checks import RunQualityChecksUseCase
from reka_core.domain.exceptions import EntityNotFoundError
from reka_core.domain.models.entities import ModelVersionStatus
from reka_core.domain.models.findings import FindingSeverity
from reka_core.domain.quantities.entities import QuantityKind

CATEGORY_MAP = {
    "IfcWall": "Walls",
    "IfcWallStandardCase": "Walls",
    "IfcDoor": "Doors",
    "IfcWindow": "Windows",
    "IfcSlab": "Slabs",
    "IfcBeam": "Beams",
    "IfcColumn": "Columns",
    "IfcStair": "Stairs",
    "IfcStairFlight": "Stair Flights",
    "IfcRailing": "Railings",
    "IfcRoof": "Roofs",
    "IfcFurnishingElement": "Furniture",
    "IfcFlowTerminal": "Sanitary / Terminals",
    "IfcFlowSegment": "Pipes / Segments",
    "IfcSpace": "Spaces",
    "IfcFooting": "Foundations",
    "IfcPile": "Piles",
}


class GetProjectOverviewUseCase:
    def __init__(
        self,
        uow_factory: UoWFactory,
        quality_checks: RunQualityChecksUseCase,
    ) -> None:
        self._uow_factory = uow_factory
        self._quality_checks = quality_checks

    def execute(
        self,
        project_id: UUID,
        model_version_id: UUID | None = None,
    ) -> ProjectOverviewData:
        with self._uow_factory() as uow:
            project = uow.projects.get(project_id)
            if project is None:
                raise EntityNotFoundError("Project", project_id)

            models = uow.models.list_models(project_id=project_id)
            versions = uow.models.list_versions(project_id=project_id)

            selected_version = None
            if model_version_id is not None:
                selected_version = uow.models.get_version(model_version_id)
                if selected_version is None or all(
                    m.id != selected_version.model_id for m in models
                ):
                    raise EntityNotFoundError("ModelVersion", model_version_id)
            else:
                processed = [
                    v for v in versions if v.status == ModelVersionStatus.PROCESSED
                ]
                selected_version = processed[0] if processed else (versions[0] if versions else None)

            if selected_version is None:
                return self._empty_overview(project, len(models), len(versions))

            elements = uow.elements.list_by_version(selected_version.id)
            quantities = uow.quantities.list_by_version(selected_version.id)
            findings = uow.findings.list_by_version(selected_version.id)
            if not findings and selected_version.status == ModelVersionStatus.PROCESSED:
                findings = self._quality_checks.execute(selected_version.id)

        category_counts: Counter[str] = Counter()
        level_counts: Counter[str] = Counter()
        material_counts: Counter[str] = Counter()
        area_by_category: dict[str, float] = defaultdict(float)
        total_area_m2 = 0.0
        total_volume_m3 = 0.0
        types: set[tuple[str, str]] = set()
        missing_properties_elements = 0
        compliant_elements = 0

        for element in elements:
            category_counts[element.category] += 1
            level_label = element.level_name or "Unassigned"
            level_counts[level_label] += 1
            if element.type_name:
                types.add((element.ifc_entity_type, element.type_name))
            else:
                types.add((element.ifc_entity_type, element.name or element.ifc_entity_type))
            for material in element.material_names:
                material_counts[material] += 1

            missing = element.missing_required_properties(
                self._quality_checks.required_for(element.ifc_entity_type)
            )
            if missing:
                missing_properties_elements += 1
            if not missing and element.type_name and element.level_name:
                compliant_elements += 1

        for q in quantities:
            if q.kind == QuantityKind.AREA:
                total_area_m2 += q.value
                area_by_category[q.element_category] += q.value
            elif q.kind == QuantityKind.VOLUME:
                total_volume_m3 += q.value

        total_elements = len(elements)
        categories_sorted = sorted(category_counts.items(), key=lambda item: (-item[1], item[0]))
        elements_by_category = [
            CategoryStat(
                category=cat,
                count=count,
                share_percent=round((count / total_elements) * 100, 1) if total_elements else 0.0,
                area_m2=round(area_by_category[cat], 2) if area_by_category.get(cat) else None,
            )
            for cat, count in categories_sorted
        ]

        severity_counts = Counter(f.severity.value for f in findings)
        rule_counter: Counter[tuple[str, str]] = Counter((f.rule_id, f.severity.value) for f in findings)
        findings_by_rule = [
            RuleStat(rule_id=rule_id, severity=severity, count=count)
            for (rule_id, severity), count in sorted(
                rule_counter.items(), key=lambda item: (-item[1], item[0][0])
            )
        ]

        completeness_percent = (
            round((compliant_elements / total_elements) * 100, 1) if total_elements else 0.0
        )

        kpis = OverviewKpis(
            total_elements=total_elements,
            total_types=len(types),
            levels_count=len(level_counts),
            total_area_m2=round(total_area_m2, 2),
            total_volume_m3=round(total_volume_m3, 2),
            doors_count=category_counts.get("Doors", 0),
            windows_count=category_counts.get("Windows", 0),
            walls_count=category_counts.get("Walls", 0),
            completeness_percent=completeness_percent,
            missing_properties_elements=missing_properties_elements,
            quality_findings_total=len(findings),
            quality_errors=severity_counts.get("error", 0),
            quality_warnings=severity_counts.get("warning", 0),
            quality_info=severity_counts.get("info", 0),
        )

        elements_by_level = [
            LevelStat(level=level, count=count)
            for level, count in sorted(level_counts.items(), key=lambda item: item[0])
        ]
        materials = [
            MaterialStat(material=mat, element_count=count)
            for mat, count in material_counts.most_common(8)
        ]

        return ProjectOverviewData(
            project_id=project.id,
            project_name=project.name,
            project_code=project.code,
            models_count=len(models),
            versions_count=len(versions),
            selected_version=selected_version,
            kpis=kpis,
            elements_by_category=elements_by_category,
            elements_by_level=elements_by_level,
            materials=materials,
            findings_by_rule=findings_by_rule,
            recent_versions=versions[:5],
        )

    @staticmethod
    def _empty_overview(project, models_count: int, versions_count: int) -> ProjectOverviewData:
        return ProjectOverviewData(
            project_id=project.id,
            project_name=project.name,
            project_code=project.code,
            models_count=models_count,
            versions_count=versions_count,
            selected_version=None,
            kpis=OverviewKpis(
                total_elements=0,
                total_types=0,
                levels_count=0,
                total_area_m2=0.0,
                total_volume_m3=0.0,
                doors_count=0,
                windows_count=0,
                walls_count=0,
                completeness_percent=0.0,
                missing_properties_elements=0,
                quality_findings_total=0,
                quality_errors=0,
                quality_warnings=0,
                quality_info=0,
            ),
        )
