import uuid

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Query
from sqlalchemy.orm import Session

from app.agents.llm_client import clear_llm_runtime_caches
from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.llm import LLMModelCreateRequest
from app.schemas.llm import LLMModelItem
from app.schemas.llm import LLMModelUpdateRequest
from app.schemas.llm import LLMProviderCreateRequest
from app.schemas.llm import LLMProviderItem
from app.schemas.llm import LLMProviderUpdateRequest
from app.schemas.llm import LLMResolveResponse
from app.schemas.llm import LLMRoutingPolicyCreateRequest
from app.schemas.llm import LLMRoutingPolicyItem
from app.schemas.llm import LLMRoutingPolicyUpdateRequest
from app.services.llm_registry_service import LLMRegistryService
from app.services.llm_registry_service import mask_secret

router = APIRouter(prefix="/llm")


def _provider_item(item) -> LLMProviderItem:
    return LLMProviderItem(
        id=item.id,
        provider_code=item.provider_code,
        display_name=item.display_name,
        provider_kind=item.provider_kind,
        base_url=item.base_url,
        api_key_masked=mask_secret(item.api_key),
        enabled=item.enabled,
        config_json=item.config_json or {},
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("/providers", response_model=ApiResponse[list[LLMProviderItem]])
def list_providers_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[LLMProviderItem]]:
    service = LLMRegistryService(db)
    return ApiResponse(data=[_provider_item(item) for item in service.list_providers()])


@router.post("/providers", response_model=ApiResponse[LLMProviderItem])
def create_provider_endpoint(payload: LLMProviderCreateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMProviderItem]:
    service = LLMRegistryService(db)
    item = service.create_provider(payload)
    clear_llm_runtime_caches()
    return ApiResponse(data=_provider_item(item))


@router.patch("/providers/{provider_id}", response_model=ApiResponse[LLMProviderItem])
def update_provider_endpoint(provider_id: uuid.UUID, payload: LLMProviderUpdateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMProviderItem]:
    service = LLMRegistryService(db)
    try:
        item = service.update_provider(provider_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=_provider_item(item))


@router.delete("/providers/{provider_id}", response_model=ApiResponse[dict[str, str]])
def delete_provider_endpoint(provider_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, str]]:
    service = LLMRegistryService(db)
    try:
        service.delete_provider(provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"provider_id": str(provider_id), "status": "deleted"})


@router.get("/models", response_model=ApiResponse[list[LLMModelItem]])
def list_models_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[LLMModelItem]]:
    service = LLMRegistryService(db)
    return ApiResponse(data=[LLMModelItem.model_validate(item) for item in service.list_models()])


@router.post("/models", response_model=ApiResponse[LLMModelItem])
def create_model_endpoint(payload: LLMModelCreateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMModelItem]:
    service = LLMRegistryService(db)
    item = service.create_model(payload)
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMModelItem.model_validate(item))


@router.patch("/models/{model_id}", response_model=ApiResponse[LLMModelItem])
def update_model_endpoint(model_id: uuid.UUID, payload: LLMModelUpdateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMModelItem]:
    service = LLMRegistryService(db)
    try:
        item = service.update_model(model_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMModelItem.model_validate(item))


@router.delete("/models/{model_id}", response_model=ApiResponse[dict[str, str]])
def delete_model_endpoint(model_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, str]]:
    service = LLMRegistryService(db)
    try:
        service.delete_model(model_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"model_id": str(model_id), "status": "deleted"})


@router.get("/routing-policies", response_model=ApiResponse[list[LLMRoutingPolicyItem]])
def list_routing_policies_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[LLMRoutingPolicyItem]]:
    service = LLMRegistryService(db)
    return ApiResponse(data=[LLMRoutingPolicyItem.model_validate(item) for item in service.list_routing_policies()])


@router.post("/routing-policies", response_model=ApiResponse[LLMRoutingPolicyItem])
def create_routing_policy_endpoint(
    payload: LLMRoutingPolicyCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[LLMRoutingPolicyItem]:
    service = LLMRegistryService(db)
    item = service.create_routing_policy(payload)
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMRoutingPolicyItem.model_validate(item))


@router.patch("/routing-policies/{policy_id}", response_model=ApiResponse[LLMRoutingPolicyItem])
def update_routing_policy_endpoint(
    policy_id: uuid.UUID,
    payload: LLMRoutingPolicyUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[LLMRoutingPolicyItem]:
    service = LLMRegistryService(db)
    try:
        item = service.update_routing_policy(policy_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMRoutingPolicyItem.model_validate(item))


@router.delete("/routing-policies/{policy_id}", response_model=ApiResponse[dict[str, str]])
def delete_routing_policy_endpoint(policy_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, str]]:
    service = LLMRegistryService(db)
    try:
        service.delete_routing_policy(policy_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"policy_id": str(policy_id), "status": "deleted"})


@router.get("/resolve", response_model=ApiResponse[LLMResolveResponse])
def resolve_llm_route_endpoint(
    task_type: str = Query(..., min_length=1),
    mode: str = Query("balanced", min_length=1),
    project_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ApiResponse[LLMResolveResponse]:
    service = LLMRegistryService(db)
    resolved = service.resolve_route(task_type=task_type, mode=mode, project_id=project_id)
    return ApiResponse(
        data=LLMResolveResponse(
            task_type=task_type,
            mode=mode,
            project_id=project_id,
            source=resolved.source,
            provider={
                "provider_code": resolved.provider_name,
                "provider_kind": resolved.provider_kind,
                "base_url": resolved.base_url,
            },
            model={
                "model_code": resolved.model_code,
            },
            policy={
                "policy_code": resolved.policy.policy_code,
                "task_type": resolved.policy.task_type,
                "mode": resolved.policy.mode,
                "project_id": resolved.policy.project_id,
                "priority": resolved.policy.priority,
            }
            if resolved.policy
            else None,
            resolution_meta={
                "provider_kind": resolved.provider_kind,
                "timeout_seconds": getattr(resolved, "timeout_seconds", None),
                "max_retries": getattr(resolved, "max_retries", None),
                "has_api_key": bool(getattr(resolved, "api_key", None)),
            },
        )
    )
