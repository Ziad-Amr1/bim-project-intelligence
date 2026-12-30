from uuid import UUID


def calculate_quantities_job(container, model_version_id: UUID) -> dict:
    version = container.get_version_or_404(model_version_id)
    quantities = container.get_quantities.execute(version.id)
    summary: dict[str, float] = {}
    for q in quantities:
        summary[q.kind.value] = round(summary.get(q.kind.value, 0.0) + q.value, 3)
    return {
        "model_version_id": str(model_version_id),
        "items": len(quantities),
        "totals_by_kind": summary,
    }
