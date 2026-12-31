from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from reka_core.domain.projects.exceptions import ProjectRuleError
from reka_core.domain.shared import utc_now


@dataclass
class Project:
    name: str
    code: str | None = None
    description: str | None = None
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise ProjectRuleError("Project name must not be empty")
        if len(self.name) > 200:
            raise ProjectRuleError("Project name must be 200 characters or fewer")
        self.code = (self.code.strip() or None) if self.code is not None else None
        if self.code is not None and len(self.code) > 64:
            raise ProjectRuleError("Project code must be 64 characters or fewer")
