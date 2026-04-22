from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.scenario import ScenarioConfigError
from app.repositories.observability import create_scenario_config_error
from app.services.scenario_registry_service import ScenarioRegistryService


class ScenarioValidationService:
    def __init__(self, db: Session):
        self.db = db

    def validate(self, scenario_id: uuid.UUID, *, record_error: bool = True) -> dict:
        registry = ScenarioRegistryService(self.db)
        scenario = registry.get(scenario_id)
        if scenario is None:
            raise ValueError("scenario not found")
        role_templates = registry.list_role_templates(scenario_id)
        rule_configs = registry.list_rule_configs(scenario_id)
        interaction_templates = registry.list_interaction_templates(scenario_id)
        graph_policies = registry.list_graph_policies(scenario_id)
        report_templates = registry.list_report_templates(scenario_id)

        field_errors: list[dict] = []
        if not role_templates:
            field_errors.append({"field": "roles", "message": "at least one role template is required"})
        if not rule_configs:
            field_errors.append({"field": "rules", "message": "at least one rule config is required"})
        for role in role_templates:
            if not role.role_type or not role.display_name:
                field_errors.append({"field": "roles", "message": f"role template {role.id} is missing role_type/display_name"})
        if not any(item.template_code == "default" for item in interaction_templates):
            field_errors.append({"field": "interactions", "message": "default interaction template is required"})
        if not any(item.policy_code == "default" for item in graph_policies):
            field_errors.append({"field": "graph_policies", "message": "default graph policy is required"})
        if not any(item.template_code == "default" for item in report_templates):
            field_errors.append({"field": "report_templates", "message": "default report template is required"})
        default_person_role = (scenario.config_json or {}).get("default_person_role")
        if default_person_role and default_person_role not in {item.role_type for item in role_templates}:
            field_errors.append({"field": "default_person_role", "message": "default_person_role must reference an existing role"})
        for item in rule_configs:
            cfg = item.config_json or {}
            if "role_round_quota" in cfg and not isinstance(cfg["role_round_quota"], dict):
                field_errors.append({"field": "rules.role_round_quota", "message": "role_round_quota must be an object"})
            if "rule_flags" in cfg and not isinstance(cfg["rule_flags"], dict):
                field_errors.append({"field": "rules.rule_flags", "message": "rule_flags must be an object"})
            if "termination_rules" in cfg and not isinstance(cfg["termination_rules"], dict):
                field_errors.append({"field": "rules.termination_rules", "message": "termination_rules must be an object"})

        valid = not field_errors
        if not valid and record_error:
            create_scenario_config_error(
                self.db,
                ScenarioConfigError(
                    id=uuid.uuid4(),
                    scenario_id=scenario.id,
                    scenario_type=scenario.scenario_type,
                    code="invalid_scenario_config",
                    message="scenario config validation failed",
                    field_errors=field_errors,
                ),
            )
        return {
            "valid": valid,
            "scenario_id": scenario.id,
            "scenario_type": scenario.scenario_type,
            "version_no": scenario.version_no,
            "field_errors": field_errors,
        }
