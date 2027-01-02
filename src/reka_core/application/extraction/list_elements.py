from uuid import UUID

from reka_core.application.ports import UoWFactory
from reka_core.domain.exceptions import EntityNotFoundError


class ListElementsUseCase:
    def __init__(self, uow_factory: UoWFactory) -> None:
        self._uow_factory = uow_factory

    def execute(
        self,
        model_version_id: UUID,
        category: str | None = None,
        level: str | None = None,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ):
        with self._uow_factory() as uow:
            version = uow.models.get_version(model_version_id)
            if version is None:
                raise EntityNotFoundError("ModelVersion", model_version_id)
            filtered_fn = getattr(uow.elements, "list_by_version_filtered", None)
            if callable(filtered_fn):
                return filtered_fn(
                    model_version_id,
                    category=category,
                    level=level,
                    search=search,
                    limit=limit,
                    offset=offset,
                )
            elements = uow.elements.list_by_version(model_version_id)

        if category:
            elements = [e for e in elements if e.category.lower() == category.lower()]
        if level:
            elements = [e for e in elements if (e.level_name or "") == level]
        if search:
            needle = search.lower()
            elements = [
                e
                for e in elements
                if needle in (e.name or "").lower()
                or needle in (e.global_id or "").lower()
                or needle in (e.type_name or "").lower()
                or needle in e.ifc_entity_type.lower()
            ]

        elements.sort(key=lambda e: (e.category, e.level_name or "", e.name or ""))
        total = len(elements)
        page = elements[max(0, offset) : max(0, offset) + max(1, min(1000, limit))]
        return page, total
