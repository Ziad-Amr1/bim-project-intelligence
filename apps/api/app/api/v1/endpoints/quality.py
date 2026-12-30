from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import AppContainer, get_container
from app.schemas.quality import QualityFindingResponse, QualityReportResponse
from reka_core.domain.models.findings import FindingSeverity

router = APIRouter(tags=["Quality & Validation"])


def _build_report(model_version_id: UUID, findings) -> QualityReportResponse:
    by_severity = {"error": 0, "warning": 0, "info": 0}
    for finding in findings:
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
    findings = container.run_quality_checks.list_findings(
        model_version_id, severity=severity, status=status
    )
    return _build_report(model_version_id, findings)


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
