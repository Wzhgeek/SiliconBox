import uuid

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.observability import LLMCallTraceItem
from app.schemas.observability import ScenarioConfigErrorItem
from app.schemas.observability import SimulationRunMetricItem
from app.services.observability_service import ObservabilityService

router = APIRouter(prefix="/observability")


@router.get("/llm-calls", response_model=ApiResponse[list[LLMCallTraceItem]])
async def list_llm_calls_endpoint(limit: int = 100, db: Session = Depends(get_db)) -> ApiResponse[list[LLMCallTraceItem]]:
    items = ObservabilityService(db).list_llm_calls(limit=limit)
    return ApiResponse(data=[LLMCallTraceItem.model_validate(item) for item in items])


@router.get("/llm-calls/{trace_id}", response_model=ApiResponse[LLMCallTraceItem])
async def get_llm_call_endpoint(trace_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[LLMCallTraceItem]:
    try:
        item = ObservabilityService(db).get_llm_call(trace_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=LLMCallTraceItem.model_validate(item))


@router.get("/simulations/{run_id}/metrics", response_model=ApiResponse[SimulationRunMetricItem])
async def get_simulation_metrics_endpoint(run_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[SimulationRunMetricItem]:
    try:
        item = ObservabilityService(db).get_simulation_metrics(run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ApiResponse(data=SimulationRunMetricItem.model_validate(item))


@router.get("/scenario-errors", response_model=ApiResponse[list[ScenarioConfigErrorItem]])
async def list_scenario_errors_endpoint(limit: int = 100, db: Session = Depends(get_db)) -> ApiResponse[list[ScenarioConfigErrorItem]]:
    items = ObservabilityService(db).list_scenario_errors(limit=limit)
    return ApiResponse(data=[ScenarioConfigErrorItem.model_validate(item) for item in items])
