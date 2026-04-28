import uuid

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from fastapi import Query
from sqlalchemy.orm import Session

from app.agents.llm_client import clear_llm_runtime_caches
from app.agents.llm_client import ping_model_connectivity
from app.core.config import settings
from app.db.session import get_db
from app.repositories.llm import get_llm_provider
from app.schemas.common import ApiResponse
from app.schemas.llm import LLMModelCatalogItem
from app.schemas.llm import LLMModelConnectivityResponse
from app.schemas.llm import LLMModelCreateRequest
from app.schemas.llm import LLMModelItem
from app.schemas.llm import LLMModelUpdateRequest
from app.schemas.llm import LLMProviderCreateRequest
from app.schemas.llm import LLMProviderItem
from app.schemas.llm import LLMProviderModelDiscoverRequest
from app.schemas.llm import LLMProviderModelDiscoverResponse
from app.schemas.llm import LLMProviderUpdateRequest
from app.schemas.llm import LLMResolvePreviewRequest
from app.schemas.llm import LLMResolvePreviewResponse
from app.schemas.llm import LLMResolveResponse
from app.schemas.llm import LLMRoutingCandidateCreateRequest
from app.schemas.llm import LLMRoutingCandidateItem
from app.schemas.llm import LLMRoutingCandidateUpdateRequest
from app.schemas.llm import LLMRoutingPolicyCreateRequest
from app.schemas.llm import LLMRoutingPolicyItem
from app.schemas.llm import LLMRoutingPolicyUpdateRequest
from app.services.llm_registry_service import LLMRegistryService
from app.services.llm_registry_service import _effective_model_endpoint
from app.services.llm_registry_service import mask_secret

router = APIRouter(prefix="/llm")


def _provider_item(item) -> LLMProviderItem:
    return LLMProviderItem(
        id=item.id,
        provider_code=item.provider_code,
        display_name=item.display_name,
        provider_kind=item.provider_kind,
        transport_kind=getattr(item, "transport_kind", item.provider_kind),
        endpoint_type=getattr(item, "endpoint_type", "chat_completions"),
        base_url=item.base_url,
        api_key_masked=mask_secret(item.api_key),
        enabled=item.enabled,
        health_status=getattr(item, "health_status", "unknown"),
        config_json=item.config_json or {},
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


def _policy_item(item) -> LLMRoutingPolicyItem:
    return LLMRoutingPolicyItem(
        id=item.id,
        policy_code=item.policy_code,
        name=item.name,
        task_type=item.task_type,
        mode=item.mode,
        project_id=item.project_id,
        provider_id=item.provider_id,
        model_id=item.model_id,
        enabled=item.enabled,
        priority=item.priority,
        action_type=str((item.config_json or {}).get("action_type") or "route"),
        config_json=item.config_json or {},
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("/providers", response_model=ApiResponse[list[LLMProviderItem]])
async def list_providers_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[LLMProviderItem]]:
    service = LLMRegistryService(db)
    return ApiResponse(data=[_provider_item(item) for item in service.list_providers()])


@router.post("/providers", response_model=ApiResponse[LLMProviderItem])
async def create_provider_endpoint(payload: LLMProviderCreateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMProviderItem]:
    service = LLMRegistryService(db)
    item = service.create_provider(payload)
    clear_llm_runtime_caches()
    return ApiResponse(data=_provider_item(item))


@router.patch("/providers/{provider_id}", response_model=ApiResponse[LLMProviderItem])
async def update_provider_endpoint(provider_id: uuid.UUID, payload: LLMProviderUpdateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMProviderItem]:
    service = LLMRegistryService(db)
    try:
        item = service.update_provider(provider_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=_provider_item(item))


@router.post("/providers/{provider_id}/discover-models", response_model=ApiResponse[LLMProviderModelDiscoverResponse])
async def discover_provider_models_endpoint(
    provider_id: uuid.UUID,
    payload: LLMProviderModelDiscoverRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[LLMProviderModelDiscoverResponse]:
    service = LLMRegistryService(db)
    try:
        result = service.discover_provider_models(
            provider_id=provider_id,
            import_all=payload.import_all,
            overwrite_existing=payload.overwrite_existing,
            mark_new_enabled=payload.mark_new_enabled,
            max_items=payload.max_items,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"{type(exc).__name__}: {exc}") from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMProviderModelDiscoverResponse(**result))


@router.post("/providers/{provider_id}/sync-models", response_model=ApiResponse[dict[str, int]])
async def sync_provider_models_endpoint(provider_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, int]]:
    service = LLMRegistryService(db)
    try:
        updated = service.sync_upstream_model_names(provider_id=provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"updated": int(updated)})


@router.delete("/providers/{provider_id}", response_model=ApiResponse[dict[str, str]])
async def delete_provider_endpoint(provider_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, str]]:
    service = LLMRegistryService(db)
    try:
        service.delete_provider(provider_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"provider_id": str(provider_id), "status": "deleted"})


@router.get("/model-catalog", response_model=ApiResponse[list[LLMModelCatalogItem]])
async def list_model_catalog_endpoint(
    provider_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ApiResponse[list[LLMModelCatalogItem]]:
    service = LLMRegistryService(db)
    items = service.list_model_catalog(provider_id=provider_id)
    return ApiResponse(data=[LLMModelCatalogItem.model_validate(item) for item in items])


@router.get("/models", response_model=ApiResponse[list[LLMModelItem]])
async def list_models_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[LLMModelItem]]:
    service = LLMRegistryService(db)
    return ApiResponse(data=[LLMModelItem.model_validate(item) for item in service.list_models()])


@router.post("/models", response_model=ApiResponse[LLMModelItem])
async def create_model_endpoint(payload: LLMModelCreateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMModelItem]:
    service = LLMRegistryService(db)
    try:
        item = service.create_model(payload)
    except ValueError as exc:
        _msg = str(exc)
        if "cannot be enabled" in _msg or "provider is disabled" in _msg:
            raise HTTPException(status_code=400, detail=_msg) from exc
        raise HTTPException(status_code=404, detail=_msg) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMModelItem.model_validate(item))


@router.patch("/models/{model_id}", response_model=ApiResponse[LLMModelItem])
async def update_model_endpoint(model_id: uuid.UUID, payload: LLMModelUpdateRequest, db: Session = Depends(get_db)) -> ApiResponse[LLMModelItem]:
    service = LLMRegistryService(db)
    try:
        item = service.update_model(model_id, payload)
    except ValueError as exc:
        _msg = str(exc)
        if "cannot be enabled" in _msg or "provider is disabled" in _msg:
            raise HTTPException(status_code=400, detail=_msg) from exc
        raise HTTPException(status_code=404, detail=_msg) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMModelItem.model_validate(item))


@router.delete("/models/{model_id}", response_model=ApiResponse[dict[str, str]])
async def delete_model_endpoint(model_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, str]]:
    service = LLMRegistryService(db)
    try:
        service.delete_model(model_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"model_id": str(model_id), "status": "deleted"})


@router.post("/models/{model_id}/connectivity-test", response_model=ApiResponse[LLMModelConnectivityResponse])
async def test_model_connectivity_endpoint(model_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[LLMModelConnectivityResponse]:
    service = LLMRegistryService(db)
    model = service.get_model(model_id)
    if model is None:
        raise HTTPException(status_code=404, detail="model not found")
    if not model.provider_id:
        raise HTTPException(status_code=400, detail="model has no provider_id")
    provider = get_llm_provider(db, model.provider_id)
    if provider is None:
        raise HTTPException(status_code=404, detail="provider not found")
    if not provider.enabled:
        raise HTTPException(status_code=400, detail="provider is disabled")

    eff_base, eff_key, eff_endpoint_type = _effective_model_endpoint(
        provider,
        model,
        settings_base_url=settings.llm_base_url,
        settings_api_key=settings.llm_api_key,
    )
    transport_kind = str(provider.transport_kind or provider.provider_kind or "").strip().lower()
    requires_key = transport_kind not in {"ollama"}
    key = (eff_key or "").strip()
    if requires_key and not key:
        raise HTTPException(
            status_code=400,
            detail="未配置有效 API Key：请在模型或「LLM 配置 → 供应商」中配置后再测",
        )
    timeout = int((provider.config_json or {}).get("timeout_seconds") or 15)
    ok, message, latency_ms = ping_model_connectivity(
        provider_code=provider.provider_code,
        provider_kind=provider.provider_kind,
        transport_kind=provider.transport_kind,
        endpoint_type=eff_endpoint_type,
        base_url=eff_base,
        api_key=eff_key,
        model_code=model.model_code,
        timeout_seconds=timeout,
        extra_config=provider.config_json or {},
    )
    return ApiResponse(
        data=LLMModelConnectivityResponse(
            ok=ok,
            message=message,
            latency_ms=latency_ms,
            model_code=model.model_code,
            provider_code=provider.provider_code,
            provider_kind=provider.provider_kind,
        )
    )


@router.get("/routing-policies", response_model=ApiResponse[list[LLMRoutingPolicyItem]])
async def list_routing_policies_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[LLMRoutingPolicyItem]]:
    service = LLMRegistryService(db)
    return ApiResponse(data=[_policy_item(item) for item in service.list_routing_policies()])


@router.post("/routing-policies", response_model=ApiResponse[LLMRoutingPolicyItem])
async def create_routing_policy_endpoint(
    payload: LLMRoutingPolicyCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[LLMRoutingPolicyItem]:
    service = LLMRegistryService(db)
    item = service.create_routing_policy(payload)
    clear_llm_runtime_caches()
    return ApiResponse(data=_policy_item(item))


@router.patch("/routing-policies/{policy_id}", response_model=ApiResponse[LLMRoutingPolicyItem])
async def update_routing_policy_endpoint(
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
    return ApiResponse(data=_policy_item(item))


@router.delete("/routing-policies/{policy_id}", response_model=ApiResponse[dict[str, str]])
async def delete_routing_policy_endpoint(policy_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, str]]:
    service = LLMRegistryService(db)
    try:
        service.delete_routing_policy(policy_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"policy_id": str(policy_id), "status": "deleted"})


@router.get("/routing-candidates", response_model=ApiResponse[list[LLMRoutingCandidateItem]])
async def list_routing_candidates_endpoint(
    policy_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ApiResponse[list[LLMRoutingCandidateItem]]:
    service = LLMRegistryService(db)
    items = service.list_routing_candidates(policy_id=policy_id)
    return ApiResponse(data=[LLMRoutingCandidateItem.model_validate(item) for item in items])


@router.post("/routing-candidates", response_model=ApiResponse[LLMRoutingCandidateItem])
async def create_routing_candidate_endpoint(
    payload: LLMRoutingCandidateCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[LLMRoutingCandidateItem]:
    service = LLMRegistryService(db)
    try:
        item = service.create_routing_candidate(payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMRoutingCandidateItem.model_validate(item))


@router.patch("/routing-candidates/{candidate_id}", response_model=ApiResponse[LLMRoutingCandidateItem])
async def update_routing_candidate_endpoint(
    candidate_id: uuid.UUID,
    payload: LLMRoutingCandidateUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[LLMRoutingCandidateItem]:
    service = LLMRegistryService(db)
    try:
        item = service.update_routing_candidate(candidate_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data=LLMRoutingCandidateItem.model_validate(item))


@router.delete("/routing-candidates/{candidate_id}", response_model=ApiResponse[dict[str, str]])
async def delete_routing_candidate_endpoint(
    candidate_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = LLMRegistryService(db)
    try:
        service.delete_routing_candidate(candidate_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    clear_llm_runtime_caches()
    return ApiResponse(data={"candidate_id": str(candidate_id), "status": "deleted"})


@router.get("/resolve", response_model=ApiResponse[LLMResolveResponse])
async def resolve_llm_route_endpoint(
    task_type: str = Query(..., min_length=1),
    mode: str = Query("balanced", min_length=1),
    project_id: uuid.UUID | None = Query(default=None),
    db: Session = Depends(get_db),
) -> ApiResponse[LLMResolveResponse]:
    service = LLMRegistryService(db)
    resolved = service.resolve_route(task_type=task_type, mode=mode, project_id=project_id)
    policy_cfg = (getattr(resolved.policy, "config_json", {}) or {}) if resolved.policy else {}
    return ApiResponse(
        data=LLMResolveResponse(
            task_type=task_type,
            mode=mode,
            project_id=project_id,
            source=resolved.source,
            action_type=resolved.action_type,
            provider={
                "provider_code": resolved.provider_name,
                "provider_kind": resolved.provider_kind,
                "transport_kind": resolved.transport_kind,
                "endpoint_type": resolved.endpoint_type,
                "base_url": resolved.base_url,
            },
            model={"model_code": resolved.model_code},
            policy={
                "policy_code": resolved.policy.policy_code,
                "task_type": resolved.policy.task_type,
                "mode": resolved.policy.mode,
                "project_id": resolved.policy.project_id,
                "priority": resolved.policy.priority,
                "action_type": str(policy_cfg.get("action_type") or "route"),
            }
            if resolved.policy
            else None,
            candidates=[
                {
                    "provider_code": c.provider_name,
                    "provider_kind": c.provider_kind,
                    "transport_kind": c.transport_kind,
                    "endpoint_type": c.endpoint_type,
                    "model_code": c.model_code,
                    "source": c.source,
                    "order_no": c.order_no,
                    "policy_code": c.policy_code,
                    "candidate_id": c.candidate_id,
                    "timeout_seconds": c.timeout_seconds,
                    "max_retries": c.max_retries,
                    "has_api_key": bool(c.api_key),
                }
                for c in resolved.candidates
            ],
            resolution_meta={
                "provider_kind": resolved.provider_kind,
                "transport_kind": resolved.transport_kind,
                "endpoint_type": resolved.endpoint_type,
                "timeout_seconds": resolved.timeout_seconds,
                "max_retries": resolved.max_retries,
                "has_api_key": bool(resolved.api_key),
            },
        )
    )


@router.post("/resolve-preview", response_model=ApiResponse[LLMResolvePreviewResponse])
async def resolve_llm_route_preview_endpoint(
    payload: LLMResolvePreviewRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[LLMResolvePreviewResponse]:
    service = LLMRegistryService(db)
    preview = service.resolve_route_preview(
        task_type=payload.task_type,
        mode=payload.mode,
        project_id=payload.project_id,
        include_disabled_policies=payload.include_disabled_policies,
    )
    return ApiResponse(data=LLMResolvePreviewResponse(**preview))
