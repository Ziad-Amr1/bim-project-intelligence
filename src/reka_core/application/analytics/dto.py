from dataclasses import dataclass, field
from uuid import UUID

from reka_core.domain.models.entities import ModelVersion


@dataclass
class CategoryStat:
    category: str
    count: int
    share_percent: float
    area_m2: float | None = None


@dataclass
class LevelStat:
    level: str
    count: int


@dataclass
class MaterialStat:
    material: str
    element_count: int


@dataclass
class RuleStat:
    rule_id: str
    severity: str
    count: int


@dataclass
class OverviewKpis:
    total_elements: int
    total_types: int
    levels_count: int
    total_area_m2: float
    total_volume_m3: float
    doors_count: int
    windows_count: int
    walls_count: int
    completeness_percent: float
    missing_properties_elements: int
    quality_findings_total: int
    quality_errors: int
    quality_warnings: int
    quality_info: int


@dataclass
class ProjectOverviewData:
    project_id: UUID
    project_name: str
    project_code: str | None
    models_count: int
    versions_count: int
    selected_version: ModelVersion | None
    kpis: OverviewKpis
    elements_by_category: list[CategoryStat] = field(default_factory=list)
    elements_by_level: list[LevelStat] = field(default_factory=list)
    materials: list[MaterialStat] = field(default_factory=list)
    findings_by_rule: list[RuleStat] = field(default_factory=list)
    recent_versions: list[ModelVersion] = field(default_factory=list)
