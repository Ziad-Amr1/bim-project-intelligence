from dataclasses import dataclass, field

from reka_core.domain.elements.entities import Element, Level
from reka_core.domain.quantities.entities import Quantity


@dataclass
class ExtractedModelData:
    schema: str
    elements: list[Element] = field(default_factory=list)
    quantities: list[Quantity] = field(default_factory=list)
    levels: list[Level] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
