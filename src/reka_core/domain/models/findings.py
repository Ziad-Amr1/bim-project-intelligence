from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from uuid import UUID, uuid4

from reka_core.domain.shared import utc_now


class FindingSeverity(str, Enum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


@dataclass
class QualityFinding:
    model_version_id: UUID
    rule_id: str
    severity: FindingSeverity
    category: str
    message: str
    element_id: UUID | None = None
    element_global_id: str | None = None
    status: str = "open"
    details: dict = field(default_factory=dict)
    id: UUID = field(default_factory=uuid4)
    detected_at: datetime = field(default_factory=utc_now)
