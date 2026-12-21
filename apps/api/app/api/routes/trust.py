"""Read-only Trust API route."""

from __future__ import annotations

import uuid

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.trust import TrustSnapshot
from app.services.trust_service import TrustNotFoundError
from app.services.trust_service import TrustService

router = APIRouter(prefix="/projects")


@router.get(
    "/{project_id}/simulations/{run_id}/trust",
    response_model=ApiResponse[TrustSnapshot],
)
async def get_simulation_trust_endpoint(
    project_id: uuid.UUID,
    run_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[TrustSnapshot]:
    try:
        snapshot = TrustService(db).get_trust_snapshot(
            project_id=project_id,
            run_id=run_id,
        )
    except TrustNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=snapshot)
