import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.scenario import ScenarioDefinition
from app.models.scenario import ScenarioGraphPolicy
from app.models.scenario import ScenarioInteractionTemplate
from app.models.scenario import ScenarioReportTemplate
from app.models.scenario import ScenarioRoleTemplate
from app.models.scenario import ScenarioRuleConfig


def list_scenarios(db: Session) -> list[ScenarioDefinition]:
    stmt = select(ScenarioDefinition).order_by(ScenarioDefinition.scenario_type.asc())
    return list(db.scalars(stmt).all())


def get_scenario(db: Session, scenario_id: uuid.UUID) -> ScenarioDefinition | None:
    return db.get(ScenarioDefinition, scenario_id)


def get_scenario_by_type(db: Session, scenario_type: str) -> ScenarioDefinition | None:
    return db.scalar(select(ScenarioDefinition).where(ScenarioDefinition.scenario_type == scenario_type))


def create_scenario(db: Session, item: ScenarioDefinition) -> ScenarioDefinition:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_scenario(db: Session, item: ScenarioDefinition) -> ScenarioDefinition:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_scenario(db: Session, item: ScenarioDefinition) -> None:
    db.delete(item)
    db.commit()


def list_role_templates(db: Session, scenario_id: uuid.UUID) -> list[ScenarioRoleTemplate]:
    stmt = select(ScenarioRoleTemplate).where(ScenarioRoleTemplate.scenario_id == scenario_id).order_by(ScenarioRoleTemplate.role_type.asc())
    return list(db.scalars(stmt).all())


def get_role_template(db: Session, role_template_id: uuid.UUID) -> ScenarioRoleTemplate | None:
    return db.get(ScenarioRoleTemplate, role_template_id)


def create_role_template(db: Session, item: ScenarioRoleTemplate) -> ScenarioRoleTemplate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_role_template(db: Session, item: ScenarioRoleTemplate) -> ScenarioRoleTemplate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_role_template(db: Session, item: ScenarioRoleTemplate) -> None:
    db.delete(item)
    db.commit()


def list_rule_configs(db: Session, scenario_id: uuid.UUID) -> list[ScenarioRuleConfig]:
    stmt = select(ScenarioRuleConfig).where(ScenarioRuleConfig.scenario_id == scenario_id).order_by(ScenarioRuleConfig.created_at.asc())
    return list(db.scalars(stmt).all())


def get_rule_config(db: Session, rule_config_id: uuid.UUID) -> ScenarioRuleConfig | None:
    return db.get(ScenarioRuleConfig, rule_config_id)


def create_rule_config(db: Session, item: ScenarioRuleConfig) -> ScenarioRuleConfig:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_rule_config(db: Session, item: ScenarioRuleConfig) -> ScenarioRuleConfig:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_rule_config(db: Session, item: ScenarioRuleConfig) -> None:
    db.delete(item)
    db.commit()


def list_interaction_templates(db: Session, scenario_id: uuid.UUID) -> list[ScenarioInteractionTemplate]:
    stmt = select(ScenarioInteractionTemplate).where(ScenarioInteractionTemplate.scenario_id == scenario_id).order_by(ScenarioInteractionTemplate.template_code.asc())
    return list(db.scalars(stmt).all())


def get_interaction_template(db: Session, template_id: uuid.UUID) -> ScenarioInteractionTemplate | None:
    return db.get(ScenarioInteractionTemplate, template_id)


def create_interaction_template(db: Session, item: ScenarioInteractionTemplate) -> ScenarioInteractionTemplate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_interaction_template(db: Session, item: ScenarioInteractionTemplate) -> ScenarioInteractionTemplate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_interaction_template(db: Session, item: ScenarioInteractionTemplate) -> None:
    db.delete(item)
    db.commit()


def list_graph_policies(db: Session, scenario_id: uuid.UUID) -> list[ScenarioGraphPolicy]:
    stmt = select(ScenarioGraphPolicy).where(ScenarioGraphPolicy.scenario_id == scenario_id).order_by(ScenarioGraphPolicy.policy_code.asc())
    return list(db.scalars(stmt).all())


def get_graph_policy(db: Session, policy_id: uuid.UUID) -> ScenarioGraphPolicy | None:
    return db.get(ScenarioGraphPolicy, policy_id)


def create_graph_policy(db: Session, item: ScenarioGraphPolicy) -> ScenarioGraphPolicy:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_graph_policy(db: Session, item: ScenarioGraphPolicy) -> ScenarioGraphPolicy:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_graph_policy(db: Session, item: ScenarioGraphPolicy) -> None:
    db.delete(item)
    db.commit()


def list_report_templates(db: Session, scenario_id: uuid.UUID) -> list[ScenarioReportTemplate]:
    stmt = select(ScenarioReportTemplate).where(ScenarioReportTemplate.scenario_id == scenario_id).order_by(ScenarioReportTemplate.template_code.asc())
    return list(db.scalars(stmt).all())


def get_report_template(db: Session, template_id: uuid.UUID) -> ScenarioReportTemplate | None:
    return db.get(ScenarioReportTemplate, template_id)


def create_report_template(db: Session, item: ScenarioReportTemplate) -> ScenarioReportTemplate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_report_template(db: Session, item: ScenarioReportTemplate) -> ScenarioReportTemplate:
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def delete_report_template(db: Session, item: ScenarioReportTemplate) -> None:
    db.delete(item)
    db.commit()
