from __future__ import annotations

import re
import uuid
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.models.scenario import ScenarioDefinition
from app.models.scenario import ScenarioGraphPolicy
from app.models.scenario import ScenarioInteractionTemplate
from app.models.scenario import ScenarioReportTemplate
from app.models.scenario import ScenarioRoleTemplate
from app.models.scenario import ScenarioRuleConfig
from app.repositories.scenario import create_graph_policy
from app.repositories.scenario import create_interaction_template
from app.repositories.scenario import create_report_template
from app.repositories.scenario import create_role_template
from app.repositories.scenario import create_rule_config
from app.repositories.scenario import create_scenario
from app.repositories.scenario import delete_graph_policy
from app.repositories.scenario import delete_interaction_template
from app.repositories.scenario import delete_report_template
from app.repositories.scenario import delete_role_template
from app.repositories.scenario import delete_rule_config
from app.repositories.scenario import delete_scenario
from app.repositories.scenario import get_graph_policy
from app.repositories.scenario import get_interaction_template
from app.repositories.scenario import get_report_template
from app.repositories.scenario import get_role_template
from app.repositories.scenario import get_rule_config
from app.repositories.scenario import get_scenario
from app.repositories.scenario import get_scenario_by_type
from app.repositories.scenario import list_graph_policies
from app.repositories.scenario import list_interaction_templates
from app.repositories.scenario import list_report_templates
from app.repositories.scenario import list_role_templates
from app.repositories.scenario import list_rule_configs
from app.repositories.scenario import list_scenarios
from app.repositories.scenario import update_graph_policy
from app.repositories.scenario import update_interaction_template
from app.repositories.scenario import update_report_template
from app.repositories.scenario import update_role_template
from app.repositories.scenario import update_rule_config
from app.repositories.scenario import update_scenario
from app.simulation.scenario_adapters import get_builtin_scenario_adapter
from app.simulation.scenario_runtime_registry import set_runtime_scenario_configs


DEFAULT_SCENARIO_TYPES = [
    "case_reasoning",
    "social_opinion",
    "world_cup_sim",
    "peer_review",
    "three_kingdoms",
    "industrial_delivery",
]
_LEGACY_DEFENSIVE_DESCRIPTIONS = {
    "world_cup_sim": "虚构赛会故事线：强调赛前态、媒体回旋与看台风浪；数值仅为叙事服务，不承诺真实赛果或版权赛事映射。",
    "peer_review": "虚构的投稿—审稿—程序会议叙事；用于讨论意见分歧与修回节奏，不替代真实同行评议结论。",
    "three_kingdoms": "势力叙事的沙盘：纵横、计策、军情与说辞，强调演义笔调与反事实可能，非正史考据器。",
}
_SCENARIO_TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,63}$")
_ROLE_DISPLAY_NAMES = {
    "investigator": "调查者",
    "witness": "证人",
    "suspect": "嫌疑人",
    "official": "官方账号",
    "opinion_leader": "意见领袖",
    "spreader": "传播者",
    "participant": "参与者",
    "coach": "教练组",
    "media": "媒体/解说",
    "supporter": "球迷/支持者",
    "author": "作者方",
    "reviewer": "审稿人",
    "area_chair": "领域主席/程序",
    "warlord": "诸侯/主公",
    "advisor": "军师/谋士",
    "envoy": "使节/说客",
    "planner": "生产计划",
    "procurement": "采购",
    "quality": "质量",
    "delivery": "交付",
}


class ScenarioValidationError(ValueError):
    def __init__(self, *, scenario_id: uuid.UUID | None, scenario_type: str, field_errors: list[dict]):
        super().__init__("scenario config validation failed")
        self.scenario_id = scenario_id
        self.scenario_type = scenario_type
        self.field_errors = field_errors

    def detail(self) -> dict:
        return {
            "code": "invalid_scenario_config",
            "message": str(self),
            "scenario_id": str(self.scenario_id) if self.scenario_id else None,
            "scenario_type": self.scenario_type,
            "field_errors": self.field_errors,
        }


class ScenarioRegistryService:
    def __init__(self, db: Session):
        self.db = db

    def bootstrap_defaults(self) -> None:
        changed = False
        for scenario_type in DEFAULT_SCENARIO_TYPES:
            adapter = get_builtin_scenario_adapter(scenario_type)
            existing = get_scenario_by_type(self.db, scenario_type)
            if existing is None:
                existing = create_scenario(
                    self.db,
                    ScenarioDefinition(
                        id=uuid.uuid4(),
                        scenario_type=scenario_type,
                        display_name=adapter.name,
                        description=adapter.description,
                        enabled=True,
                        version_no=1,
                        config_json={**adapter.to_template(), "base_adapter": scenario_type},
                        published_at=datetime.now(timezone.utc),
                    ),
                )
                changed = True
            else:
                base_config = dict(existing.config_json or {})
                if existing.description == _LEGACY_DEFENSIVE_DESCRIPTIONS.get(scenario_type):
                    existing.description = adapter.description
                    update_scenario(self.db, existing)
                    changed = True
                if base_config.get("base_adapter") != scenario_type:
                    base_config["base_adapter"] = scenario_type
                    existing.config_json = base_config
                    update_scenario(self.db, existing)
                    changed = True
            changed = self._ensure_default_subresources(existing) or changed
        if changed:
            self.reload_runtime_cache()
        else:
            self.reload_runtime_cache()

    def reload_runtime_cache(self) -> None:
        configs = {}
        for item in list_scenarios(self.db):
            if not item.enabled:
                continue
            validation = self.validate(item.id, record_error=False)
            if validation["valid"]:
                configs[item.scenario_type] = self._build_runtime_config(item)
        set_runtime_scenario_configs(configs)

    def _build_runtime_config(self, item: ScenarioDefinition) -> dict:
        role_templates = [
            {
                "id": str(role.id),
                "role_type": role.role_type,
                "display_name": role.display_name,
                "match_rules": role.entity_match_rules or {},
                **(role.config_json or {}),
            }
            for role in list_role_templates(self.db, item.id)
        ]
        rule_configs = [cfg.config_json or {} for cfg in list_rule_configs(self.db, item.id)]
        interaction_templates = [
            {
                "id": str(template.id),
                "template_code": template.template_code,
                "display_name": template.display_name,
                **(template.config_json or {}),
            }
            for template in list_interaction_templates(self.db, item.id)
        ]
        graph_policies = [
            {
                "id": str(policy.id),
                "policy_code": policy.policy_code,
                "display_name": policy.display_name,
                **(policy.config_json or {}),
            }
            for policy in list_graph_policies(self.db, item.id)
        ]
        report_templates = [
            {
                "id": str(template.id),
                "template_code": template.template_code,
                "display_name": template.display_name,
                **(template.config_json or {}),
            }
            for template in list_report_templates(self.db, item.id)
        ]
        base = {
            "display_name": item.display_name,
            "description": item.description,
            **(item.config_json or {}),
        }
        base["scenario_version_no"] = item.version_no
        base["published_at"] = item.published_at.isoformat() if item.published_at else None
        base["role_templates"] = role_templates or list(base.get("role_templates") or [])
        if rule_configs:
            rule_config = {}
            for piece in rule_configs:
                rule_config.update(piece)
            base["rule_config"] = rule_config
            if "role_round_quota" in rule_config:
                base["role_round_quota"] = rule_config["role_round_quota"]
            if "rule_flags" in rule_config:
                base["rule_flags"] = rule_config["rule_flags"]
            if "termination_rules" in rule_config:
                base["termination_rules"] = rule_config["termination_rules"]
        base["interaction_templates"] = interaction_templates
        base["graph_policies"] = graph_policies
        base["report_templates"] = report_templates
        return base

    def list(self) -> list[ScenarioDefinition]:
        return list_scenarios(self.db)

    def get(self, scenario_id: uuid.UUID) -> ScenarioDefinition | None:
        return get_scenario(self.db, scenario_id)

    def get_by_type(self, scenario_type: str) -> ScenarioDefinition | None:
        return get_scenario_by_type(self.db, scenario_type)

    def create(self, payload) -> ScenarioDefinition:
        scenario_type = self._normalize_scenario_type(payload.scenario_type)
        if self.get_by_type(scenario_type) is not None:
            raise ValueError(f"scenario_type already exists: {scenario_type}")
        item = create_scenario(
            self.db,
            ScenarioDefinition(
                id=uuid.uuid4(),
                scenario_type=scenario_type,
                display_name=payload.display_name,
                description=payload.description,
                enabled=payload.enabled,
                version_no=1,
                config_json=payload.config_json,
            ),
        )
        self._ensure_default_subresources(item)
        self.reload_runtime_cache()
        return item

    def update(self, scenario_id: uuid.UUID, payload) -> ScenarioDefinition:
        item = self._ensure_scenario(scenario_id)
        for field in ("display_name", "description", "enabled", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        self._bump_version(item)
        item = update_scenario(self.db, item)
        self.reload_runtime_cache()
        return item

    def publish(self, scenario_id: uuid.UUID) -> ScenarioDefinition:
        item = self._ensure_scenario(scenario_id)
        validation = self.validate(scenario_id, record_error=True)
        if not validation["valid"]:
            raise ScenarioValidationError(
                scenario_id=item.id,
                scenario_type=item.scenario_type,
                field_errors=validation["field_errors"],
            )
        item.published_at = datetime.now(timezone.utc)
        item = update_scenario(self.db, item)
        self.reload_runtime_cache()
        return item

    def validate(self, scenario_id: uuid.UUID, *, record_error: bool = True) -> dict:
        from app.services.scenario_validation_service import ScenarioValidationService

        return ScenarioValidationService(self.db).validate(scenario_id, record_error=record_error)

    def delete(self, scenario_id: uuid.UUID) -> None:
        item = self._ensure_scenario(scenario_id)
        delete_scenario(self.db, item)
        self.reload_runtime_cache()

    def list_role_templates(self, scenario_id: uuid.UUID) -> list[ScenarioRoleTemplate]:
        self._ensure_scenario(scenario_id)
        return list_role_templates(self.db, scenario_id)

    def create_role_template(self, scenario_id: uuid.UUID, payload) -> ScenarioRoleTemplate:
        scenario = self._ensure_scenario(scenario_id)
        existing_roles = {item.role_type for item in list_role_templates(self.db, scenario_id)}
        if payload.role_type in existing_roles:
            raise ValueError(f"role template already exists: {payload.role_type}")
        item = create_role_template(
            self.db,
            ScenarioRoleTemplate(
                id=uuid.uuid4(),
                scenario_id=scenario_id,
                role_type=payload.role_type,
                display_name=payload.display_name,
                entity_match_rules=payload.entity_match_rules,
                config_json=payload.config_json,
            ),
        )
        self._touch_scenario(scenario)
        return item

    def update_role_template(self, scenario_id: uuid.UUID, role_template_id: uuid.UUID, payload) -> ScenarioRoleTemplate:
        scenario = self._ensure_scenario(scenario_id)
        item = get_role_template(self.db, role_template_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("role template not found")
        for field in ("display_name", "entity_match_rules", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        item = update_role_template(self.db, item)
        self._touch_scenario(scenario)
        return item

    def delete_role_template(self, scenario_id: uuid.UUID, role_template_id: uuid.UUID) -> None:
        scenario = self._ensure_scenario(scenario_id)
        item = get_role_template(self.db, role_template_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("role template not found")
        delete_role_template(self.db, item)
        self._touch_scenario(scenario)

    def list_rule_configs(self, scenario_id: uuid.UUID) -> list[ScenarioRuleConfig]:
        self._ensure_scenario(scenario_id)
        return list_rule_configs(self.db, scenario_id)

    def create_rule_config(self, scenario_id: uuid.UUID, payload) -> ScenarioRuleConfig:
        scenario = self._ensure_scenario(scenario_id)
        item = create_rule_config(
            self.db,
            ScenarioRuleConfig(id=uuid.uuid4(), scenario_id=scenario_id, config_json=payload.config_json),
        )
        self._touch_scenario(scenario)
        return item

    def update_rule_config(self, scenario_id: uuid.UUID, rule_config_id: uuid.UUID, payload) -> ScenarioRuleConfig:
        scenario = self._ensure_scenario(scenario_id)
        item = get_rule_config(self.db, rule_config_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("rule config not found")
        if payload.config_json is not None:
            item.config_json = payload.config_json
        item = update_rule_config(self.db, item)
        self._touch_scenario(scenario)
        return item

    def delete_rule_config(self, scenario_id: uuid.UUID, rule_config_id: uuid.UUID) -> None:
        scenario = self._ensure_scenario(scenario_id)
        item = get_rule_config(self.db, rule_config_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("rule config not found")
        delete_rule_config(self.db, item)
        self._touch_scenario(scenario)

    def list_interaction_templates(self, scenario_id: uuid.UUID) -> list[ScenarioInteractionTemplate]:
        self._ensure_scenario(scenario_id)
        return list_interaction_templates(self.db, scenario_id)

    def create_interaction_template(self, scenario_id: uuid.UUID, payload) -> ScenarioInteractionTemplate:
        scenario = self._ensure_scenario(scenario_id)
        existing_codes = {item.template_code for item in list_interaction_templates(self.db, scenario_id)}
        if payload.template_code in existing_codes:
            raise ValueError(f"interaction template already exists: {payload.template_code}")
        item = create_interaction_template(
            self.db,
            ScenarioInteractionTemplate(
                id=uuid.uuid4(),
                scenario_id=scenario_id,
                template_code=payload.template_code,
                display_name=payload.display_name,
                config_json=payload.config_json,
            ),
        )
        self._touch_scenario(scenario)
        return item

    def update_interaction_template(self, scenario_id: uuid.UUID, template_id: uuid.UUID, payload) -> ScenarioInteractionTemplate:
        scenario = self._ensure_scenario(scenario_id)
        item = get_interaction_template(self.db, template_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("interaction template not found")
        for field in ("display_name", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        item = update_interaction_template(self.db, item)
        self._touch_scenario(scenario)
        return item

    def delete_interaction_template(self, scenario_id: uuid.UUID, template_id: uuid.UUID) -> None:
        scenario = self._ensure_scenario(scenario_id)
        item = get_interaction_template(self.db, template_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("interaction template not found")
        delete_interaction_template(self.db, item)
        self._touch_scenario(scenario)

    def list_graph_policies(self, scenario_id: uuid.UUID) -> list[ScenarioGraphPolicy]:
        self._ensure_scenario(scenario_id)
        return list_graph_policies(self.db, scenario_id)

    def create_graph_policy(self, scenario_id: uuid.UUID, payload) -> ScenarioGraphPolicy:
        scenario = self._ensure_scenario(scenario_id)
        existing_codes = {item.policy_code for item in list_graph_policies(self.db, scenario_id)}
        if payload.policy_code in existing_codes:
            raise ValueError(f"graph policy already exists: {payload.policy_code}")
        item = create_graph_policy(
            self.db,
            ScenarioGraphPolicy(
                id=uuid.uuid4(),
                scenario_id=scenario_id,
                policy_code=payload.policy_code,
                display_name=payload.display_name,
                config_json=payload.config_json,
            ),
        )
        self._touch_scenario(scenario)
        return item

    def update_graph_policy(self, scenario_id: uuid.UUID, policy_id: uuid.UUID, payload) -> ScenarioGraphPolicy:
        scenario = self._ensure_scenario(scenario_id)
        item = get_graph_policy(self.db, policy_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("graph policy not found")
        for field in ("display_name", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        item = update_graph_policy(self.db, item)
        self._touch_scenario(scenario)
        return item

    def delete_graph_policy(self, scenario_id: uuid.UUID, policy_id: uuid.UUID) -> None:
        scenario = self._ensure_scenario(scenario_id)
        item = get_graph_policy(self.db, policy_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("graph policy not found")
        delete_graph_policy(self.db, item)
        self._touch_scenario(scenario)

    def list_report_templates(self, scenario_id: uuid.UUID) -> list[ScenarioReportTemplate]:
        self._ensure_scenario(scenario_id)
        return list_report_templates(self.db, scenario_id)

    def create_report_template(self, scenario_id: uuid.UUID, payload) -> ScenarioReportTemplate:
        scenario = self._ensure_scenario(scenario_id)
        existing_codes = {item.template_code for item in list_report_templates(self.db, scenario_id)}
        if payload.template_code in existing_codes:
            raise ValueError(f"report template already exists: {payload.template_code}")
        item = create_report_template(
            self.db,
            ScenarioReportTemplate(
                id=uuid.uuid4(),
                scenario_id=scenario_id,
                template_code=payload.template_code,
                display_name=payload.display_name,
                config_json=payload.config_json,
            ),
        )
        self._touch_scenario(scenario)
        return item

    def update_report_template(self, scenario_id: uuid.UUID, template_id: uuid.UUID, payload) -> ScenarioReportTemplate:
        scenario = self._ensure_scenario(scenario_id)
        item = get_report_template(self.db, template_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("report template not found")
        for field in ("display_name", "config_json"):
            value = getattr(payload, field)
            if value is not None:
                setattr(item, field, value)
        item = update_report_template(self.db, item)
        self._touch_scenario(scenario)
        return item

    def delete_report_template(self, scenario_id: uuid.UUID, template_id: uuid.UUID) -> None:
        scenario = self._ensure_scenario(scenario_id)
        item = get_report_template(self.db, template_id)
        if item is None or item.scenario_id != scenario_id:
            raise ValueError("report template not found")
        delete_report_template(self.db, item)
        self._touch_scenario(scenario)

    def _ensure_scenario(self, scenario_id: uuid.UUID) -> ScenarioDefinition:
        item = get_scenario(self.db, scenario_id)
        if item is None:
            raise ValueError("scenario not found")
        return item

    def _touch_scenario(self, scenario: ScenarioDefinition) -> None:
        self._bump_version(scenario)
        update_scenario(self.db, scenario)
        self.reload_runtime_cache()

    def _bump_version(self, scenario: ScenarioDefinition) -> None:
        scenario.version_no = int(scenario.version_no or 0) + 1

    def _ensure_default_subresources(self, scenario: ScenarioDefinition) -> bool:
        changed = False
        base = dict(scenario.config_json or {})
        role_templates = list_role_templates(self.db, scenario.id)
        if not role_templates:
            default_role_templates = list(base.get("role_templates") or [])
            if not default_role_templates:
                default_role_templates = self._default_role_templates_for_scenario(scenario.scenario_type, base)
            for role in default_role_templates:
                create_role_template(
                    self.db,
                    ScenarioRoleTemplate(
                        id=uuid.uuid4(),
                        scenario_id=scenario.id,
                        role_type=role.get("role_type", "participant"),
                        display_name=role.get("display_name") or role.get("role_type", "participant"),
                        entity_match_rules=role.get("match_rules") or {},
                        config_json={k: v for k, v in role.items() if k not in {"role_type", "display_name", "match_rules"}},
                    ),
                )
            role_templates = list_role_templates(self.db, scenario.id)
            changed = bool(role_templates)
        if role_templates and not base.get("default_person_role"):
            base["default_person_role"] = role_templates[0].role_type
            scenario.config_json = base
            update_scenario(self.db, scenario)
            changed = True
        if not list_rule_configs(self.db, scenario.id):
            create_rule_config(
                self.db,
                ScenarioRuleConfig(
                    id=uuid.uuid4(),
                    scenario_id=scenario.id,
                    config_json={
                        "role_round_quota": base.get("role_round_quota", {}),
                        "rule_flags": base.get("rule_flags", {}),
                        "termination_rules": base.get("termination_rules", {}),
                    },
                ),
            )
            changed = True
        if not list_interaction_templates(self.db, scenario.id):
            create_interaction_template(
                self.db,
                ScenarioInteractionTemplate(
                    id=uuid.uuid4(),
                    scenario_id=scenario.id,
                    template_code="default",
                    display_name="默认互动模板",
                    config_json={
                        "public_session_type": base.get("public_session_type"),
                        "public_session_topic": base.get("public_session_topic"),
                        "default_visibility": "public",
                    },
                ),
            )
            changed = True
        if not list_graph_policies(self.db, scenario.id):
            create_graph_policy(
                self.db,
                ScenarioGraphPolicy(
                    id=uuid.uuid4(),
                    scenario_id=scenario.id,
                    policy_code="default",
                    display_name="默认图谱策略",
                    config_json={
                        "default_relation_type": "influences",
                        "source": "runtime_adapter",
                    },
                ),
            )
            changed = True
        if not list_report_templates(self.db, scenario.id):
            create_report_template(
                self.db,
                ScenarioReportTemplate(
                    id=uuid.uuid4(),
                    scenario_id=scenario.id,
                    template_code="default",
                    display_name="默认报告模板",
                    config_json={
                        "title_template": scenario.display_name,
                        "headline_template": scenario.display_name,
                    },
                ),
            )
            changed = True
        return changed

    @staticmethod
    def _normalize_scenario_type(raw: str) -> str:
        scenario_type = str(raw or "").strip().lower()
        if not _SCENARIO_TYPE_PATTERN.fullmatch(scenario_type):
            raise ValueError("scenario_type must match ^[a-z][a-z0-9_]{1,63}$")
        return scenario_type

    def _default_role_templates_for_scenario(self, scenario_type: str, config_json: dict) -> list[dict]:
        role_types = []
        role_quota = config_json.get("role_round_quota") or {}
        if isinstance(role_quota, dict):
            role_types = [str(key) for key in role_quota.keys() if key]
        if not role_types:
            base_adapter_type = str(config_json.get("base_adapter") or scenario_type)
            adapter = get_builtin_scenario_adapter(base_adapter_type)
            role_types = [str(key) for key in (adapter.role_round_quota or {}).keys() if key]
        if not role_types:
            default_role = str(config_json.get("default_person_role") or "").strip()
            if default_role:
                role_types = [default_role]
        if not role_types:
            role_types = ["participant"]
        return [
            {
                "role_type": role_type,
                "display_name": _ROLE_DISPLAY_NAMES.get(role_type, role_type),
                "match_rules": {"entity_types": ["person", "org"]},
            }
            for role_type in role_types
        ]
