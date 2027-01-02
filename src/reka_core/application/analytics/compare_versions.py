from dataclasses import dataclass, field
from uuid import UUID

from reka_core.application.ports import UoWFactory
from reka_core.domain.exceptions import DomainValidationError, EntityNotFoundError
from reka_core.domain.models.entities import ModelVersionStatus


@dataclass
class FieldDiff:
    field: str
    old_value: str | None = None
    new_value: str | None = None


@dataclass
class ElementChange:
    global_id: str
    change_type: str
    category: str | None = None
    changed_fields: list[str] = field(default_factory=list)
    field_diffs: list[FieldDiff] = field(default_factory=list)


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
            base_quantities: dict[str, list] = {}
            for q in uow.quantities.list_by_version(base_version_id):
                base_quantities.setdefault(q.element_global_id, []).append(q)
            target_quantities: dict[str, list] = {}
            for q in uow.quantities.list_by_version(target_version_id):
                target_quantities.setdefault(q.element_global_id, []).append(q)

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
            field_diffs = self._diff_fields(
                old,
                new,
                base_quantities.get(gid, []),
                target_quantities.get(gid, []),
            )
            if field_diffs:
                changed_count += 1
                changes.append(
                    ElementChange(
                        global_id=gid,
                        change_type="changed",
                        category=new.category,
                        changed_fields=[d.field for d in field_diffs],
                        field_diffs=field_diffs,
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
    def _diff_fields(old, new, old_quantities=None, new_quantities=None) -> list[FieldDiff]:
        diffs: list[FieldDiff] = []
        seen: set[str] = set()

        def _add(field_name: str, old_val, new_val) -> None:
            if field_name in seen:
                return
            seen.add(field_name)
            diffs.append(
                FieldDiff(
                    field=field_name,
                    old_value=_fmt_diff_val(old_val),
                    new_value=_fmt_diff_val(new_val),
                )
            )

        if old.ifc_entity_type != new.ifc_entity_type:
            _add("ifc_entity_type", old.ifc_entity_type, new.ifc_entity_type)
        if old.type_name != new.type_name:
            _add("type_name", old.type_name, new.type_name)
        if old.object_type != new.object_type:
            _add("object_type", old.object_type, new.object_type)
        if old.level_name != new.level_name:
            _add("level_name", old.level_name, new.level_name)
        if old.name != new.name:
            _add("name", old.name, new.name)
        if list(old.material_names or []) != list(new.material_names or []):
            _add(
                "material_names",
                ", ".join(old.material_names or []) or None,
                ", ".join(new.material_names or []) or None,
            )

        old_props = {(p.pset_name or "", p.name): (p.value, p.unit) for p in old.properties}
        new_props = {(p.pset_name or "", p.name): (p.value, p.unit) for p in new.properties}
        for pset_name, prop_name in sorted(set(old_props) | set(new_props)):
            if (pset_name, prop_name) not in old_props:
                nv, nu = new_props[(pset_name, prop_name)]
                label = f"property:{pset_name}.{prop_name}" if pset_name else f"property:{prop_name}"
                _add(label, None, _fmt_val_unit(nv, nu))
            elif (pset_name, prop_name) not in new_props:
                ov, ou = old_props[(pset_name, prop_name)]
                label = f"property:{pset_name}.{prop_name}" if pset_name else f"property:{prop_name}"
                _add(label, _fmt_val_unit(ov, ou), None)
            else:
                ov, ou = old_props[(pset_name, prop_name)]
                nv, nu = new_props[(pset_name, prop_name)]
                if _normalize_prop_value(ov) != _normalize_prop_value(nv) or ou != nu:
                    label = f"property:{pset_name}.{prop_name}" if pset_name else f"property:{prop_name}"
                    _add(label, _fmt_val_unit(ov, ou), _fmt_val_unit(nv, nu))

        old_qs = {
            (q.qset_name or "", q.name): (q.kind.value if hasattr(q.kind, "value") else str(q.kind), q.unit, round(float(q.value), 6))
            for q in (old_quantities or [])
        }
        new_qs = {
            (q.qset_name or "", q.name): (q.kind.value if hasattr(q.kind, "value") else str(q.kind), q.unit, round(float(q.value), 6))
            for q in (new_quantities or [])
        }
        for qset_name, qname in sorted(set(old_qs) | set(new_qs)):
            o = old_qs.get((qset_name, qname))
            n = new_qs.get((qset_name, qname))
            if o != n:
                label = f"quantity:{qset_name}.{qname}" if qset_name else f"quantity:{qname}"
                _add(
                    label,
                    f"{o[2]:g} {o[1]}" if o else None,
                    f"{n[2]:g} {n[1]}" if n else None,
                )

        return diffs


def _normalize_prop_value(value):
    if isinstance(value, float):
        return round(value, 6)
    return value


def _fmt_diff_val(value) -> str | None:
    if value is None:
        return None
    return str(value)


def _fmt_val_unit(value, unit: str | None) -> str | None:
    if value is None:
        return None
    return f"{value} {unit}" if unit else str(value)
