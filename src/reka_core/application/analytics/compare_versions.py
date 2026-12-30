from dataclasses import dataclass, field
from uuid import UUID

from reka_core.application.ports import UoWFactory
from reka_core.domain.exceptions import DomainValidationError, EntityNotFoundError
from reka_core.domain.models.entities import ModelVersionStatus


@dataclass
class ElementChange:
    global_id: str
    change_type: str
    category: str | None = None
    changed_fields: list[str] = field(default_factory=list)


@dataclass
class VersionComparison:
    base_version_id: UUID
    target_version_id: UUID
    added_count: int
    removed_count: int
    changed_count: int
    unchanged_count: int
    changes: list[ElementChange] = field(default_factory=list)


class CompareModelVersionsUseCase:
    def __init__(self, uow_factory: UoWFactory) -> None:
        self._uow_factory = uow_factory

    def execute(self, base_version_id: UUID, target_version_id: UUID) -> VersionComparison:
        with self._uow_factory() as uow:
            base = uow.models.get_version(base_version_id)
            target = uow.models.get_version(target_version_id)
            if base is None:
                raise EntityNotFoundError("ModelVersion", base_version_id)
            if target is None:
                raise EntityNotFoundError("ModelVersion", target_version_id)
            if base.status != ModelVersionStatus.PROCESSED or target.status != ModelVersionStatus.PROCESSED:
                raise DomainValidationError("Both model versions must be processed before comparison")

            base_elements = {e.global_id: e for e in uow.elements.list_by_version(base_version_id)}
            target_elements = {e.global_id: e for e in uow.elements.list_by_version(target_version_id)}

        added_ids = sorted(set(target_elements) - set(base_elements))
        removed_ids = sorted(set(base_elements) - set(target_elements))
        common_ids = sorted(set(base_elements) & set(target_elements))

        changes: list[ElementChange] = []
        for gid in added_ids:
            changes.append(
                ElementChange(
                    global_id=gid,
                    change_type="added",
                    category=target_elements[gid].category,
                )
            )
        for gid in removed_ids:
            changes.append(
                ElementChange(
                    global_id=gid,
                    change_type="removed",
                    category=base_elements[gid].category,
                )
            )

        changed_count = 0
        for gid in common_ids:
            old = base_elements[gid]
            new = target_elements[gid]
            changed_fields = self._diff_fields(old, new)
            if changed_fields:
                changed_count += 1
                changes.append(
                    ElementChange(
                        global_id=gid,
                        change_type="changed",
                        category=new.category,
                        changed_fields=changed_fields,
                    )
                )

        return VersionComparison(
            base_version_id=base_version_id,
            target_version_id=target_version_id,
            added_count=len(added_ids),
            removed_count=len(removed_ids),
            changed_count=changed_count,
            unchanged_count=len(common_ids) - changed_count,
            changes=changes,
        )

    @staticmethod
    def _diff_fields(old, new) -> list[str]:
        fields: list[str] = []
        if old.ifc_entity_type != new.ifc_entity_type:
            fields.append("ifc_entity_type")
        if old.type_name != new.type_name:
            fields.append("type_name")
        if old.level_name != new.level_name:
            fields.append("level_name")
        if old.name != new.name:
            fields.append("name")
        old_props = {p.name: p.value for p in old.properties}
        new_props = {p.name: p.value for p in new.properties}
        for key in sorted(set(old_props) | set(new_props)):
            if old_props.get(key) != new_props.get(key):
                fields.append(f"property:{key}")
        return fields
