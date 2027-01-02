from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import AppContainer, get_container
from app.schemas.models import SpatialLocationResponse
from app.schemas.quality import (
    QualityFindingResponse,
    QualityReportResponse,
    SpatialElementSummary,
    SpatialIssueItem,
    SpatialIssuesResponse,
)
from reka_core.domain.models.findings import FindingSeverity

router = APIRouter(tags=["Quality & Validation"])


def _build_report(
    model_version_id: UUID,
    findings,
    all_findings=None,
) -> QualityReportResponse:
    by_severity = {"error": 0, "warning": 0, "info": 0}
    counts_source = all_findings if all_findings is not None else findings
    for finding in counts_source:
        by_severity[finding.severity.value] = by_severity.get(finding.severity.value, 0) + 1
    return QualityReportResponse(
        model_version_id=model_version_id,
        total=len(findings),
        by_severity=by_severity,
        items=[QualityFindingResponse.model_validate(f) for f in findings],
    )


@router.get(
    "/model-versions/{model_version_id}/quality-findings",
    response_model=QualityReportResponse,
)
def list_quality_findings(
    model_version_id: UUID,
    severity: FindingSeverity | None = Query(default=None),
    status: str | None = Query(default=None),
    container: AppContainer = Depends(get_container),
):
    container.get_version_or_404(model_version_id)
    all_findings = container.run_quality_checks.list_findings(
        model_version_id, severity=None, status=status
    )
    findings = (
        [f for f in all_findings if f.severity == severity]
        if severity is not None
        else all_findings
    )
    return _build_report(model_version_id, findings, all_findings=all_findings)


@router.post(
    "/model-versions/{model_version_id}/quality-checks",
    response_model=QualityReportResponse,
)
def run_quality_checks(
    model_version_id: UUID,
    container: AppContainer = Depends(get_container),
):
    container.get_version_or_404(model_version_id)
    findings = container.run_quality_checks.execute(model_version_id)
    return _build_report(model_version_id, findings)


@router.get(
    "/model-versions/{model_version_id}/spatial-issues",
    response_model=SpatialIssuesResponse,
)
def get_spatial_issues(
    model_version_id: UUID,
    container: AppContainer = Depends(get_container),
):
    container.get_version_or_404(model_version_id)
    with container.uow_factory() as uow:
        elements = uow.elements.list_by_version(model_version_id)
        findings = uow.findings.list_by_version(model_version_id)

    elements_by_id = {e.id: e for e in elements}
    elements_by_gid = {e.global_id: e for e in elements}

    spatial_elements = [
        SpatialElementSummary(
            id=e.id,
            global_id=e.global_id,
            category=e.category,
            name=e.name,
            level_name=e.level_name,
            spatial=SpatialLocationResponse.model_validate(e.spatial),
        )
        for e in elements
        if e.spatial is not None
    ]

    located: list[SpatialIssueItem] = []
    unlocated: list[SpatialIssueItem] = []
    for f in findings:
        el = (
            elements_by_id.get(f.element_id)
            if f.element_id is not None
            else (elements_by_gid.get(f.element_global_id) if f.element_global_id else None)
        )
        has_spatial = el is not None and el.spatial is not None
        item = SpatialIssueItem(
            finding_id=f.id,
            rule_id=f.rule_id,
            severity=f.severity.value,
            category=f.category,
            message=f.message,
            status=f.status,
            element_global_id=f.element_global_id or (el.global_id if el else None),
            element_name=el.name if el else None,
            element_category=el.category if el else None,
            level_name=el.level_name if el else None,
            spatial=SpatialLocationResponse.model_validate(el.spatial) if has_spatial else None,
        )
        if has_spatial:
            located.append(item)
        else:
            unlocated.append(item)

    return SpatialIssuesResponse(
        model_version_id=model_version_id,
        located_count=len(located),
        unlocated_count=len(unlocated),
        elements_with_spatial_count=len(spatial_elements),
        elements=spatial_elements,
        located_issues=located,
        unlocated_issues=unlocated,
    )
