import uuid

from fastapi import APIRouter
from fastapi import Depends
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.common import ApiResponse
from app.schemas.scenario import ScenarioDefinitionCreateRequest
from app.schemas.scenario import ScenarioDefinitionItem
from app.schemas.scenario import ScenarioDefinitionUpdateRequest
from app.schemas.scenario import ScenarioGraphPolicyCreateRequest
from app.schemas.scenario import ScenarioGraphPolicyItem
from app.schemas.scenario import ScenarioGraphPolicyUpdateRequest
from app.schemas.scenario import ScenarioInteractionTemplateCreateRequest
from app.schemas.scenario import ScenarioInteractionTemplateItem
from app.schemas.scenario import ScenarioInteractionTemplateUpdateRequest
from app.schemas.scenario import ScenarioReportTemplateCreateRequest
from app.schemas.scenario import ScenarioReportTemplateItem
from app.schemas.scenario import ScenarioReportTemplateUpdateRequest
from app.schemas.scenario import ScenarioRoleTemplateCreateRequest
from app.schemas.scenario import ScenarioRoleTemplateItem
from app.schemas.scenario import ScenarioRoleTemplateUpdateRequest
from app.schemas.scenario import ScenarioRuleConfigCreateRequest
from app.schemas.scenario import ScenarioRuleConfigItem
from app.schemas.scenario import ScenarioRuleConfigUpdateRequest
from app.schemas.scenario import ScenarioPublishResponse
from app.schemas.scenario import ScenarioValidationResult
from app.services.scenario_registry_service import ScenarioRegistryService
from app.services.scenario_registry_service import ScenarioValidationError

router = APIRouter(prefix="/scenarios")


def _status_for_value_error(exc: ValueError) -> int:
    return 404 if "not found" in str(exc).lower() else 400


@router.get("", response_model=ApiResponse[list[ScenarioDefinitionItem]])
async def list_scenarios_endpoint(db: Session = Depends(get_db)) -> ApiResponse[list[ScenarioDefinitionItem]]:
    service = ScenarioRegistryService(db)
    return ApiResponse(data=[ScenarioDefinitionItem.model_validate(item) for item in service.list()])


@router.post("", response_model=ApiResponse[ScenarioDefinitionItem])
async def create_scenario_endpoint(
    payload: ScenarioDefinitionCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioDefinitionItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.create(payload)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return ApiResponse(data=ScenarioDefinitionItem.model_validate(item))


@router.get("/{scenario_id}", response_model=ApiResponse[ScenarioDefinitionItem])
async def get_scenario_endpoint(scenario_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[ScenarioDefinitionItem]:
    service = ScenarioRegistryService(db)
    item = service.get(scenario_id)
    if item is None:
        raise HTTPException(status_code=404, detail="scenario not found")
    return ApiResponse(data=ScenarioDefinitionItem.model_validate(item))


@router.patch("/{scenario_id}", response_model=ApiResponse[ScenarioDefinitionItem])
async def update_scenario_endpoint(
    scenario_id: uuid.UUID,
    payload: ScenarioDefinitionUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioDefinitionItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.update(scenario_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioDefinitionItem.model_validate(item))


@router.get("/{scenario_id}/validate", response_model=ApiResponse[ScenarioValidationResult])
async def validate_scenario_endpoint(scenario_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[ScenarioValidationResult]:
    service = ScenarioRegistryService(db)
    try:
        result = service.validate(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioValidationResult.model_validate(result))


@router.post("/{scenario_id}/publish", response_model=ApiResponse[ScenarioPublishResponse])
async def publish_scenario_endpoint(scenario_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[ScenarioPublishResponse]:
    service = ScenarioRegistryService(db)
    try:
        item = service.publish(scenario_id)
    except ScenarioValidationError as exc:
        raise HTTPException(status_code=422, detail=exc.detail()) from exc
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(
        data=ScenarioPublishResponse(
            scenario_id=item.id,
            scenario_type=item.scenario_type,
            version_no=item.version_no,
            published_at=item.published_at,
        )
    )


@router.delete("/{scenario_id}", response_model=ApiResponse[dict[str, str]])
async def delete_scenario_endpoint(scenario_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[dict[str, str]]:
    service = ScenarioRegistryService(db)
    try:
        service.delete(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data={"scenario_id": str(scenario_id), "status": "deleted"})


@router.get("/{scenario_id}/roles", response_model=ApiResponse[list[ScenarioRoleTemplateItem]])
async def list_role_templates_endpoint(scenario_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[list[ScenarioRoleTemplateItem]]:
    service = ScenarioRegistryService(db)
    try:
        items = service.list_role_templates(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=[ScenarioRoleTemplateItem.model_validate(item) for item in items])


@router.post("/{scenario_id}/roles", response_model=ApiResponse[ScenarioRoleTemplateItem])
async def create_role_template_endpoint(
    scenario_id: uuid.UUID,
    payload: ScenarioRoleTemplateCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioRoleTemplateItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.create_role_template(scenario_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioRoleTemplateItem.model_validate(item))


@router.patch("/{scenario_id}/roles/{role_template_id}", response_model=ApiResponse[ScenarioRoleTemplateItem])
async def update_role_template_endpoint(
    scenario_id: uuid.UUID,
    role_template_id: uuid.UUID,
    payload: ScenarioRoleTemplateUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioRoleTemplateItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.update_role_template(scenario_id, role_template_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioRoleTemplateItem.model_validate(item))


@router.delete("/{scenario_id}/roles/{role_template_id}", response_model=ApiResponse[dict[str, str]])
async def delete_role_template_endpoint(
    scenario_id: uuid.UUID,
    role_template_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = ScenarioRegistryService(db)
    try:
        service.delete_role_template(scenario_id, role_template_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data={"role_template_id": str(role_template_id), "status": "deleted"})


@router.get("/{scenario_id}/rules", response_model=ApiResponse[list[ScenarioRuleConfigItem]])
async def list_rule_configs_endpoint(scenario_id: uuid.UUID, db: Session = Depends(get_db)) -> ApiResponse[list[ScenarioRuleConfigItem]]:
    service = ScenarioRegistryService(db)
    try:
        items = service.list_rule_configs(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=[ScenarioRuleConfigItem.model_validate(item) for item in items])


@router.post("/{scenario_id}/rules", response_model=ApiResponse[ScenarioRuleConfigItem])
async def create_rule_config_endpoint(
    scenario_id: uuid.UUID,
    payload: ScenarioRuleConfigCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioRuleConfigItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.create_rule_config(scenario_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioRuleConfigItem.model_validate(item))


@router.patch("/{scenario_id}/rules/{rule_config_id}", response_model=ApiResponse[ScenarioRuleConfigItem])
async def update_rule_config_endpoint(
    scenario_id: uuid.UUID,
    rule_config_id: uuid.UUID,
    payload: ScenarioRuleConfigUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioRuleConfigItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.update_rule_config(scenario_id, rule_config_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioRuleConfigItem.model_validate(item))


@router.delete("/{scenario_id}/rules/{rule_config_id}", response_model=ApiResponse[dict[str, str]])
async def delete_rule_config_endpoint(
    scenario_id: uuid.UUID,
    rule_config_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = ScenarioRegistryService(db)
    try:
        service.delete_rule_config(scenario_id, rule_config_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data={"rule_config_id": str(rule_config_id), "status": "deleted"})


@router.get("/{scenario_id}/interactions", response_model=ApiResponse[list[ScenarioInteractionTemplateItem]])
async def list_interaction_templates_endpoint(
    scenario_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[ScenarioInteractionTemplateItem]]:
    service = ScenarioRegistryService(db)
    try:
        items = service.list_interaction_templates(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=[ScenarioInteractionTemplateItem.model_validate(item) for item in items])


@router.post("/{scenario_id}/interactions", response_model=ApiResponse[ScenarioInteractionTemplateItem])
async def create_interaction_template_endpoint(
    scenario_id: uuid.UUID,
    payload: ScenarioInteractionTemplateCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioInteractionTemplateItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.create_interaction_template(scenario_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioInteractionTemplateItem.model_validate(item))


@router.patch("/{scenario_id}/interactions/{template_id}", response_model=ApiResponse[ScenarioInteractionTemplateItem])
async def update_interaction_template_endpoint(
    scenario_id: uuid.UUID,
    template_id: uuid.UUID,
    payload: ScenarioInteractionTemplateUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioInteractionTemplateItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.update_interaction_template(scenario_id, template_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioInteractionTemplateItem.model_validate(item))


@router.delete("/{scenario_id}/interactions/{template_id}", response_model=ApiResponse[dict[str, str]])
async def delete_interaction_template_endpoint(
    scenario_id: uuid.UUID,
    template_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = ScenarioRegistryService(db)
    try:
        service.delete_interaction_template(scenario_id, template_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data={"interaction_template_id": str(template_id), "status": "deleted"})


@router.get("/{scenario_id}/graph-policies", response_model=ApiResponse[list[ScenarioGraphPolicyItem]])
async def list_graph_policies_endpoint(
    scenario_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[ScenarioGraphPolicyItem]]:
    service = ScenarioRegistryService(db)
    try:
        items = service.list_graph_policies(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=[ScenarioGraphPolicyItem.model_validate(item) for item in items])


@router.post("/{scenario_id}/graph-policies", response_model=ApiResponse[ScenarioGraphPolicyItem])
async def create_graph_policy_endpoint(
    scenario_id: uuid.UUID,
    payload: ScenarioGraphPolicyCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioGraphPolicyItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.create_graph_policy(scenario_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioGraphPolicyItem.model_validate(item))


@router.patch("/{scenario_id}/graph-policies/{policy_id}", response_model=ApiResponse[ScenarioGraphPolicyItem])
async def update_graph_policy_endpoint(
    scenario_id: uuid.UUID,
    policy_id: uuid.UUID,
    payload: ScenarioGraphPolicyUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioGraphPolicyItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.update_graph_policy(scenario_id, policy_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioGraphPolicyItem.model_validate(item))


@router.delete("/{scenario_id}/graph-policies/{policy_id}", response_model=ApiResponse[dict[str, str]])
async def delete_graph_policy_endpoint(
    scenario_id: uuid.UUID,
    policy_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = ScenarioRegistryService(db)
    try:
        service.delete_graph_policy(scenario_id, policy_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data={"graph_policy_id": str(policy_id), "status": "deleted"})


@router.get("/{scenario_id}/report-templates", response_model=ApiResponse[list[ScenarioReportTemplateItem]])
async def list_report_templates_endpoint(
    scenario_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[list[ScenarioReportTemplateItem]]:
    service = ScenarioRegistryService(db)
    try:
        items = service.list_report_templates(scenario_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=[ScenarioReportTemplateItem.model_validate(item) for item in items])


@router.post("/{scenario_id}/report-templates", response_model=ApiResponse[ScenarioReportTemplateItem])
async def create_report_template_endpoint(
    scenario_id: uuid.UUID,
    payload: ScenarioReportTemplateCreateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioReportTemplateItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.create_report_template(scenario_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioReportTemplateItem.model_validate(item))


@router.patch("/{scenario_id}/report-templates/{template_id}", response_model=ApiResponse[ScenarioReportTemplateItem])
async def update_report_template_endpoint(
    scenario_id: uuid.UUID,
    template_id: uuid.UUID,
    payload: ScenarioReportTemplateUpdateRequest,
    db: Session = Depends(get_db),
) -> ApiResponse[ScenarioReportTemplateItem]:
    service = ScenarioRegistryService(db)
    try:
        item = service.update_report_template(scenario_id, template_id, payload)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data=ScenarioReportTemplateItem.model_validate(item))


@router.delete("/{scenario_id}/report-templates/{template_id}", response_model=ApiResponse[dict[str, str]])
async def delete_report_template_endpoint(
    scenario_id: uuid.UUID,
    template_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> ApiResponse[dict[str, str]]:
    service = ScenarioRegistryService(db)
    try:
        service.delete_report_template(scenario_id, template_id)
    except ValueError as exc:
        raise HTTPException(status_code=_status_for_value_error(exc), detail=str(exc)) from exc
    return ApiResponse(data={"report_template_id": str(template_id), "status": "deleted"})
