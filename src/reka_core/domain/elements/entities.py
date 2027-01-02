from dataclasses import dataclass, field
from uuid import UUID, uuid4


@dataclass
class PropertyValue:
    pset_name: str
    name: str
    value: str | int | float | bool | None
    data_type: str = "string"
    unit: str | None = None
    source_path: str | None = None


@dataclass
class Level:
    model_version_id: UUID
    name: str
    elevation: float | None = None
    unit: str = "m"
    global_id: str | None = None
    id: UUID = field(default_factory=uuid4)


@dataclass
class SpatialLocation:
    x: float
    y: float
    z: float
    min_x: float | None = None
    min_y: float | None = None
    min_z: float | None = None
    max_x: float | None = None
    max_y: float | None = None
    max_z: float | None = None
    source: str = "ifc_placement"


@dataclass
class Element:
    model_version_id: UUID
    global_id: str
    ifc_entity_type: str
    category: str
    name: str | None = None
    object_type: str | None = None
    type_name: str | None = None
    level_name: str | None = None
    level_id: UUID | None = None
    is_external: bool | None = None
    properties: list[PropertyValue] = field(default_factory=list)
    material_names: list[str] = field(default_factory=list)
    spatial: SpatialLocation | None = None
    id: UUID = field(default_factory=uuid4)

    def property_value(self, property_name: str) -> object | None:
        for prop in self.properties:
            if prop.name.lower() == property_name.lower():
                return prop.value
        return None

    def missing_required_properties(self, required_names: tuple[str, ...]) -> list[str]:
        missing: list[str] = []
        for required in required_names:
            value = self.property_value(required)
            if value is None or (isinstance(value, str) and not value.strip()):
                missing.append(required)
        return missing
