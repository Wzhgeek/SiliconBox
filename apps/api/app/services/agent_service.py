import uuid

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.repositories.agent import clear_project_agents
from app.repositories.agent import create_agents
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.extraction import list_timeline_events
from app.repositories.project import get_project
from app.simulation.scenario_templates import get_scenario_template


class AgentInitializationService:
    def __init__(self, db: Session):
        self.db = db

    def run(self, *, project_id: uuid.UUID, provider: str | None) -> dict:
        if provider and provider != "rule":
            raise NotImplementedError("agent initialization provider is not implemented yet")

        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        entities = list_entities(self.db, project_id)
        relationships = list_relationships(self.db, project_id)
        timeline = list_timeline_events(self.db, project_id)
        scenario_template = get_scenario_template(project.scenario_type)
        if not entities:
            raise ValueError("no extracted entities available; run extract first")

        clear_project_agents(self.db, project_id)

        rels_by_entity: dict[str, list[dict]] = {}
        for rel in relationships:
            rels_by_entity.setdefault(str(rel.from_entity_id), []).append(
                {"target_id": str(rel.to_entity_id), "type": rel.relation_type}
            )

        entity_id_to_name = {str(item.id): item.name for item in entities}
        knowledge_by_entity: dict[str, list[str]] = {}
        for event in timeline:
            for entity_id in event.related_entity_ids:
                knowledge_by_entity.setdefault(entity_id, []).append(event.event_code)

        agent_rows: list[Agent] = []
        roles: list[str] = []
        for entity in entities:
            role_type = self._infer_role(project.scenario_type, entity.name, entity.entity_type)
            if not role_type:
                continue
            roles.append(role_type)
            agent_rows.append(
                Agent(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    entity_id=entity.id,
                    role_type=role_type,
                    status="active",
                    goals_json=self._goals_for_role(role_type),
                    beliefs_json=self._beliefs_for_role(role_type),
                    traits_json=self._traits_for_role(role_type),
                    knowledge_scope_json=knowledge_by_entity.get(str(entity.id), []),
                    relations_json=rels_by_entity.get(str(entity.id), []),
                    action_space_json=self._actions_for_role(role_type),
                    persona_json={
                        "entity_name": entity.name,
                        "summary": entity.summary,
                        "scenario_type": project.scenario_type,
                        "template_code": scenario_template["code"],
                    },
                    init_source="template",
                )
            )

        if not agent_rows:
            raise ValueError("no agent candidates found from current extraction results")

        create_agents(self.db, agent_rows)
        return {
            "agent_count": len(agent_rows),
            "provider": "rule",
            "roles": sorted(set(roles)),
        }

    def _infer_role(self, scenario_type: str, name: str, entity_type: str) -> str | None:
        if scenario_type == "case_reasoning":
            if "调查者" in name:
                return "investigator"
            if "证人" in name:
                return "witness"
            if entity_type == "person":
                return "suspect"
            return None

        if scenario_type == "social_opinion":
            if "官方" in name:
                return "official"
            if "意见领袖" in name:
                return "opinion_leader"
            if entity_type in {"person", "org"}:
                return "spreader"
        return None

    def _goals_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["collect_evidence", "identify_truth"],
            "witness": ["provide_partial_testimony", "avoid_trouble"],
            "suspect": ["avoid_detection", "protect_secret"],
            "official": ["stabilize_public_opinion", "issue_response"],
            "opinion_leader": ["shape_narrative", "challenge_policy"],
            "spreader": ["amplify_information", "increase_attention"],
        }
        return mapping.get(role_type, [])

    def _beliefs_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["current_clues_are_incomplete"],
            "witness": ["revealing_all_information_has_risk"],
            "suspect": ["investigation_is_progressing"],
            "official": ["public_pressure_is_rising"],
            "opinion_leader": ["audience_is_responsive"],
            "spreader": ["viral_content_gets_more_attention"],
        }
        return mapping.get(role_type, [])

    def _traits_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["methodical", "persistent"],
            "witness": ["cautious"],
            "suspect": ["defensive"],
            "official": ["controlled"],
            "opinion_leader": ["influential"],
            "spreader": ["reactive"],
        }
        return mapping.get(role_type, [])

    def _actions_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["collect", "verify", "question"],
            "witness": ["speak", "withhold"],
            "suspect": ["hide", "deny", "contact"],
            "official": ["announce", "clarify"],
            "opinion_leader": ["comment", "question", "broadcast"],
            "spreader": ["repost", "comment"],
        }
        return mapping.get(role_type, [])
