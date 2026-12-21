from __future__ import annotations

import hashlib
import json
import uuid
from typing import Any

from fastapi import APIRouter, Body, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.models.industry import IndustryIdempotencyKey
from app.repositories import industry as repo
from app.schemas.common import ApiResponse
from app.schemas.industry import IndustryActionUpdate
from app.schemas.industry import IndustryComparisonCreate
from app.schemas.industry import IndustryDecisionCreate
from app.schemas.industry import IndustryDraftCreate
from app.schemas.industry import IndustryDraftUpdate
from app.schemas.industry import IndustryFreezeRequest
from app.schemas.industry import IndustryGraphSeedResponse
from app.schemas.industry import IndustryOutcomeCreate
from app.schemas.industry import IndustryReportCreate
from app.schemas.industry import IndustryReviewCreate
from app.services.industry import hb01_graph_seed
from app.services.industry import service


def _require_enabled() -> None:
    if not settings.industry_module_enabled:
        raise HTTPException(status_code=404, detail={"code": "industry_disabled", "message": "工业推演模块未启用"})


router = APIRouter(prefix="/projects/{project_id}/industry", dependencies=[Depends(_require_enabled)])
ACTOR = "api-owner"


def _hash(payload: Any) -> str:
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str).encode("utf-8")).hexdigest()


def _idempotent(db: Session, project_id: uuid.UUID, path: str, key: str | None, payload: Any, action: Any) -> dict[str, Any]:
    """Replay identical retries; reject key reuse with a different body."""
    if not key:
        return action()
    key = key[:128]
    request_hash = _hash(payload)
    existing = db.scalars(select(IndustryIdempotencyKey).where(IndustryIdempotencyKey.project_id == project_id, IndustryIdempotencyKey.actor == ACTOR, IndustryIdempotencyKey.path == path, IndustryIdempotencyKey.key == key)).first()
    if existing is not None:
        if existing.request_hash != request_hash:
            raise HTTPException(status_code=409, detail={"code": "idempotency_conflict", "message": "同一 Idempotency-Key 不能用于不同请求内容"})
        return existing.response_json
    result = action()
    db.add(IndustryIdempotencyKey(id=uuid.uuid4(), project_id=project_id, actor=ACTOR, path=path, key=key, request_hash=request_hash, response_json=result))
    db.commit()
    return result


@router.get("/overview", response_model=ApiResponse[dict[str, Any]])
def get_overview(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.overview(db, project_id))


@router.get("/templates", response_model=ApiResponse[list[dict[str, Any]]])
def get_templates() -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=service.list_templates())


@router.get("/drafts", response_model=ApiResponse[list[dict[str, Any]]])
def get_drafts(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=service.list_drafts(db, project_id))


@router.post("/drafts", response_model=ApiResponse[dict[str, Any]])
def post_draft(project_id: uuid.UUID, payload: IndustryDraftCreate, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.create_draft(db, project_id, payload))


@router.get("/drafts/{draft_id}", response_model=ApiResponse[dict[str, Any]])
def get_draft(project_id: uuid.UUID, draft_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.get_draft(db, project_id, draft_id))


@router.patch("/drafts/{draft_id}", response_model=ApiResponse[dict[str, Any]])
def patch_draft(project_id: uuid.UUID, draft_id: uuid.UUID, payload: IndustryDraftUpdate, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.update_draft(db, project_id, draft_id, payload))


@router.post("/drafts/{draft_id}/freeze", response_model=ApiResponse[dict[str, Any]])
def freeze_draft(project_id: uuid.UUID, draft_id: uuid.UUID, payload: IndustryFreezeRequest, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.freeze_draft(db, project_id, draft_id, payload))


@router.get("/snapshots", response_model=ApiResponse[list[dict[str, Any]]])
def get_snapshots(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=service.list_snapshots(db, project_id))


@router.get("/snapshots/{snapshot_id}", response_model=ApiResponse[dict[str, Any]])
def get_snapshot(project_id: uuid.UUID, snapshot_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.get_snapshot(db, project_id, snapshot_id))


@router.get("/comparisons", response_model=ApiResponse[list[dict[str, Any]]])
def get_comparisons(project_id: uuid.UUID, snapshot_id: uuid.UUID | None = None, db: Session = Depends(get_db)) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=service.list_comparisons(db, project_id, snapshot_id))


@router.post("/comparisons", response_model=ApiResponse[dict[str, Any]])
def post_comparison(
    project_id: uuid.UUID,
    payload: IndustryComparisonCreate,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ApiResponse[dict[str, Any]]:
    path = "industry.comparison.create"
    data = _idempotent(db, project_id, path, idempotency_key, payload.model_dump(mode="json"), lambda: service.create_comparison(db, project_id, payload))
    return ApiResponse(data=data)


@router.get("/comparisons/{comparison_id}", response_model=ApiResponse[dict[str, Any]])
def get_comparison(project_id: uuid.UUID, comparison_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.get_comparison(db, project_id, comparison_id))


@router.post("/comparisons/{comparison_id}/review", response_model=ApiResponse[dict[str, Any]])
def post_review(project_id: uuid.UUID, comparison_id: uuid.UUID, payload: IndustryReviewCreate, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.create_review(db, project_id, comparison_id, payload))


@router.post("/decisions", response_model=ApiResponse[dict[str, Any]])
def post_decision(
    project_id: uuid.UUID,
    payload: IndustryDecisionCreate,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ApiResponse[dict[str, Any]]:
    path = "industry.decision.create"
    data = _idempotent(db, project_id, path, idempotency_key, payload.model_dump(mode="json"), lambda: service.create_decision(db, project_id, payload))
    return ApiResponse(data=data)


@router.patch("/actions/{action_id}", response_model=ApiResponse[dict[str, Any]])
def patch_action(project_id: uuid.UUID, action_id: uuid.UUID, payload: IndustryActionUpdate, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.update_action(db, project_id, action_id, payload))


@router.get("/decisions/{decision_id}/outcomes", response_model=ApiResponse[dict[str, Any]])
def get_outcomes(project_id: uuid.UUID, decision_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    decision = repo.get_decision(db, project_id, decision_id)
    if decision is None:
        raise HTTPException(status_code=404, detail={"code": "decision_not_found", "message": "决策记录不存在"})
    return ApiResponse(data=service.outcome_out(decision, repo.list_outcomes(db, project_id, decision_id)))


@router.post("/decisions/{decision_id}/outcomes", response_model=ApiResponse[dict[str, Any]])
def post_outcome(
    project_id: uuid.UUID,
    decision_id: uuid.UUID,
    payload: IndustryOutcomeCreate,
    db: Session = Depends(get_db),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
) -> ApiResponse[dict[str, Any]]:
    path = f"industry.outcome.create:{decision_id}"
    data = _idempotent(db, project_id, path, idempotency_key, payload.model_dump(mode="json"), lambda: service.create_outcome(db, project_id, decision_id, payload))
    return ApiResponse(data=data)


@router.get("/reports", response_model=ApiResponse[list[dict[str, Any]]])
def get_reports(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[list[dict[str, Any]]]:
    return ApiResponse(data=service.list_reports(db, project_id))


@router.post("/decisions/{decision_id}/reports", response_model=ApiResponse[dict[str, Any]])
def post_report(project_id: uuid.UUID, decision_id: uuid.UUID, payload: IndustryReportCreate | None = None, db: Session = Depends(get_db)) -> ApiResponse[dict[str, Any]]:
    return ApiResponse(data=service.create_report(db, project_id, decision_id, payload))


@router.get("/reports/{report_id}/download")
def download_report(project_id: uuid.UUID, report_id: uuid.UUID, format: str = Query(default="markdown", pattern="^(markdown|md|pdf)$"), db: Session = Depends(get_db)) -> Response:
    report = repo.get_report(db, project_id, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail={"code": "report_not_found", "message": "报告不存在"})
    if format == "pdf":
        content = service.render_report_pdf(report.content_markdown)
        return Response(content=content, media_type="application/pdf", headers={"Content-Disposition": f'attachment; filename="industry-decision-{report.id}.pdf"'})
    return Response(content=report.content_markdown.encode("utf-8"), media_type="text/markdown; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="industry-decision-{report.id}.md"'})


@router.get("/audit", response_model=ApiResponse[list[dict[str, Any]]])
def get_audit(project_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[list[dict[str, Any]]]:
    service._require_project(db, project_id)
    return ApiResponse(data=[service.audit_out(item) for item in repo.list_audit(db, project_id, 200)])


@router.post("/hb01/graph", response_model=ApiResponse[IndustryGraphSeedResponse])
def seed_hb01_graph(
    project_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[IndustryGraphSeedResponse]:
    """Idempotently seed the five packaged HB-01 evidence docs + decision graph."""
    service._require_project(db, project_id)
    return ApiResponse(data=hb01_graph_seed.seed_hb01_graph(db, project_id))
