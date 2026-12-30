from dataclasses import dataclass, field
from enum import Enum
from uuid import UUID, uuid4

from reka_core.domain.exceptions import DomainValidationError


class QuantityKind(str, Enum):
    AREA = "area"
    VOLUME = "volume"
    LENGTH = "length"
    COUNT = "count"
    WEIGHT = "weight"
    OTHER = "other"


class QuantitySourceType(str, Enum):
    IFC_QUANTITY = "ifc_quantity"
    IFC_PROPERTY = "ifc_property"
    DERIVED = "derived"


CANONICAL_UNITS: dict[QuantityKind, str] = {
    QuantityKind.AREA: "m2",
    QuantityKind.VOLUME: "m3",
    QuantityKind.LENGTH: "m",
    QuantityKind.COUNT: "count",
    QuantityKind.WEIGHT: "kg",
    QuantityKind.OTHER: "",
}


@dataclass
class Quantity:
    model_version_id: UUID
    element_id: UUID
    element_global_id: str
    element_category: str
    name: str
    kind: QuantityKind
    value: float
    unit: str
    source_type: QuantitySourceType
    qset_name: str | None = None
    is_estimated: bool = False
    id: UUID = field(default_factory=uuid4)

    def __post_init__(self) -> None:
        if self.value < 0:
            raise DomainValidationError(f"Quantity '{self.name}' cannot be negative")
        if not self.unit:
            raise DomainValidationError(f"Quantity '{self.name}' must have a unit")
