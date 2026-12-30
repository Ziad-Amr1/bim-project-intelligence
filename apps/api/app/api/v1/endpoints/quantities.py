from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import AppContainer, get_container
from app.schemas.quantities import QuantityReportResponse, QuantityResponse
from reka_core.domain.quantities.entities import QuantityKind

router = APIRouter(tags=["Quantities"])


@router.get(
    "/model-versions/{model_version_id}/quantities",
    response_model=QuantityReportResponse,
)
def get_quantities(
    model_version_id: UUID,
    kind: QuantityKind | None = Query(default=None),
    category: str | None = Query(default=None),
    container: AppContainer = Depends(get_container),
):
    container.get_version_or_404(model_version_id)
    quantities = container.get_quantities.execute(model_version_id, kind=kind, category=category)
    totals: dict[str, float] = {}
    for q in quantities:
        totals[q.kind.value] = round(totals.get(q.kind.value, 0.0) + q.value, 3)
    return QuantityReportResponse(
        model_version_id=model_version_id,
        total_items=len(quantities),
        totals_by_kind=totals,
        items=[QuantityResponse.model_validate(q) for q in quantities],
    )
