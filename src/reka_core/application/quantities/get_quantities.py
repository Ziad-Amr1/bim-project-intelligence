from uuid import UUID

from reka_core.application.ports import UoWFactory
from reka_core.domain.exceptions import EntityNotFoundError
from reka_core.domain.quantities.entities import QuantityKind


class GetQuantitiesUseCase:
    def __init__(self, uow_factory: UoWFactory) -> None:
        self._uow_factory = uow_factory

    def execute(
        self,
        model_version_id: UUID,
        kind: QuantityKind | None = None,
        category: str | None = None,
    ):
        with self._uow_factory() as uow:
            version = uow.models.get_version(model_version_id)
            if version is None:
                raise EntityNotFoundError("ModelVersion", model_version_id)
            quantities = uow.quantities.list_by_version(model_version_id, kind=kind)
            if category:
                quantities = [q for q in quantities if q.element_category == category]
            return quantities
