import uuid

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.repositories.project import get_job
from app.schemas.common import ApiResponse
from app.schemas.project import JobItem

router = APIRouter(prefix="/jobs")


@router.get("/{job_id}", response_model=ApiResponse[JobItem])
async def get_job_endpoint(job_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[JobItem]:
    job = get_job(db, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return ApiResponse(data=JobItem.model_validate(job))
