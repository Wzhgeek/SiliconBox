import uuid
from collections import Counter

from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.repositories.agent import clear_project_agents
from app.repositories.agent import create_agents
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.extraction import list_timeline_events
from app.repositories.project import get_project
from app.simulation.scenario_adapters import get_scenario_adapter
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
        adapter = get_scenario_adapter(project.scenario_type)
        scenario_template = adapter.to_template()
        if not entities:
            raise ValueError("no extracted entities available; run extract first")

        clear_project_agents(self.db, project_id)

        entity_id_to_name = {str(item.id): item.name for item in entities}
        rels_by_entity: dict[str, list[dict]] = {}
        relation_degree: Counter[str] = Counter()
        for rel in relationships:
            rels_by_entity.setdefault(str(rel.from_entity_id), []).append(
                {
                    "target_id": str(rel.to_entity_id),
                    "target_name": entity_id_to_name.get(str(rel.to_entity_id)),
                    "type": rel.relation_type,
                }
            )
            relation_degree[str(rel.from_entity_id)] += 1
            relation_degree[str(rel.to_entity_id)] += 1

        knowledge_by_entity: dict[str, list[str]] = {}
        timeline_mentions: Counter[str] = Counter()
        for event in timeline:
            for entity_id in event.related_entity_ids:
                knowledge_by_entity.setdefault(entity_id, []).append(event.event_code)
                timeline_mentions[entity_id] += 1

        role_assignments = adapter.build_role_assignments(entities)
        perpetrator_entity_id = adapter.select_primary_perpetrator(
            entities=entities,
            role_assignments=role_assignments,
            relation_degree=relation_degree,
            timeline_mentions=timeline_mentions,
        )

        agent_rows: list[Agent] = []
        roles: list[str] = []
        for entity in entities:
            role_type = role_assignments.get(str(entity.id))
            if not role_type:
                continue
            roles.append(role_type)
            is_perpetrator = str(entity.id) == perpetrator_entity_id
            agent_rows.append(
                Agent(
                    id=uuid.uuid4(),
                    project_id=project.id,
                    entity_id=entity.id,
                    role_type=role_type,
                    status="active",
                    goals_json=adapter.goals_for_role(role_type),
                    beliefs_json=adapter.beliefs_for_role(role_type, is_perpetrator=is_perpetrator),
                    traits_json=adapter.traits_for_role(role_type),
                    knowledge_scope_json=knowledge_by_entity.get(str(entity.id), []),
                    relations_json=rels_by_entity.get(str(entity.id), []),
                    action_space_json=adapter.actions_for_role(role_type),
                    persona_json=self._build_persona(
                        project_id=project.id,
                        scenario_type=project.scenario_type,
                        template_code=scenario_template["code"],
                        entity=entity,
                        adapter=adapter,
                        role_type=role_type,
                        is_perpetrator=is_perpetrator,
                        relation_degree=relation_degree.get(str(entity.id), 0),
                        timeline_mentions=timeline_mentions.get(str(entity.id), 0),
                    ),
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

    def _build_role_assignments(self, scenario_type: str, entities: list) -> dict[str, str]:
        assignments: dict[str, str] = {}
        if scenario_type != "case_reasoning":
            for entity in entities:
                role_type = self._infer_role(scenario_type, entity.name, entity.entity_type, entity.summary or "")
                if role_type:
                    assignments[str(entity.id)] = role_type
            return assignments

        people = [entity for entity in entities if entity.entity_type == "person"]
        investigator_candidates = [
            entity
            for entity in people
            if self._has_keyword(entity.name, entity.summary, ["调查者", "调查员", "警官", "侦探", "民警", "办案"])
        ]
        witness_candidates = [
            entity
            for entity in people
            if self._has_keyword(entity.name, entity.summary, ["证人", "目击", "旁观", "同事", "邻居", "朋友"])
        ]
        if investigator_candidates:
            assignments[str(investigator_candidates[0].id)] = "investigator"
        elif people:
            assignments[str(people[0].id)] = "investigator"

        for entity in witness_candidates:
            assignments.setdefault(str(entity.id), "witness")

        for entity in people:
            assignments.setdefault(str(entity.id), "suspect")

        return assignments

    def _infer_role(self, scenario_type: str, name: str, entity_type: str, summary: str = "") -> str | None:
        if scenario_type == "case_reasoning":
            if self._has_keyword(name, summary, ["调查者", "调查员", "警官", "侦探", "民警", "办案"]):
                return "investigator"
            if self._has_keyword(name, summary, ["证人", "目击", "旁观"]):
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
            "investigator": ["collect_evidence", "cross_check_timeline", "narrow_suspects", "identify_perpetrator"],
            "witness": ["provide_partial_testimony", "protect_self", "decide_whom_to_trust"],
            "suspect": ["avoid_detection", "protect_secret", "shape_narrative", "reduce_exposure"],
            "official": ["stabilize_public_opinion", "issue_response"],
            "opinion_leader": ["shape_narrative", "challenge_policy"],
            "spreader": ["amplify_information", "increase_attention"],
        }
        return mapping.get(role_type, [])

    def _beliefs_for_role(self, role_type: str, *, is_perpetrator: bool = False) -> list[str]:
        mapping = {
            "investigator": ["current_clues_are_incomplete", "timeline_conflicts_hide_truth", "suspect_ranking_is_unstable"],
            "witness": ["revealing_all_information_has_risk", "some_people_cannot_be_fully_trusted"],
            "suspect": ["investigation_is_progressing", "small_contradictions_can_trigger_exposure"],
            "official": ["public_pressure_is_rising"],
            "opinion_leader": ["audience_is_responsive"],
            "spreader": ["viral_content_gets_more_attention"],
        }
        beliefs = list(mapping.get(role_type, []))
        if role_type == "suspect" and is_perpetrator:
            beliefs.extend(["i_know_the_core_truth", "revealing_real_timeline_will_expose_me"])
        return beliefs

    def _traits_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["methodical", "persistent", "skeptical"],
            "witness": ["cautious", "impressionistic"],
            "suspect": ["defensive", "self_protective"],
            "official": ["controlled"],
            "opinion_leader": ["influential"],
            "spreader": ["reactive"],
        }
        return mapping.get(role_type, [])

    def _actions_for_role(self, role_type: str) -> list[str]:
        mapping = {
            "investigator": ["collect", "verify", "question"],
            "witness": ["speak", "withhold", "clarify"],
            "suspect": ["hide", "deny", "contact"],
            "official": ["announce", "clarify"],
            "opinion_leader": ["comment", "question", "broadcast"],
            "spreader": ["repost", "comment"],
        }
        return mapping.get(role_type, [])

    def _build_persona(
        self,
        *,
        project_id,
        scenario_type: str,
        template_code: str,
        entity,
        adapter,
        role_type: str,
        is_perpetrator: bool,
        relation_degree: int,
        timeline_mentions: int,
    ) -> dict:
        return {
            "entity_name": entity.name,
            "summary": entity.summary,
            "scenario_type": scenario_type,
            "template_code": template_code,
            "public_profile": {
                "entity_name": entity.name,
                "entity_type": entity.entity_type,
                "summary": entity.summary,
                "project_id": str(project_id),
            },
            "role_directive": adapter.role_directive(role_type),
            "narrative_role": role_type,
            "investigation_objective": adapter.scenario_objective(role_type),
            "suspicion_profile": {
                "relation_degree": relation_degree,
                "timeline_mentions": timeline_mentions,
                "is_primary_suspect": role_type == "suspect" and is_perpetrator,
            },
            "private_truth": {
                "is_perpetrator": is_perpetrator,
                "must_keep_hidden": role_type == "suspect" and is_perpetrator,
                "hidden_facts": adapter.hidden_facts(role_type, is_perpetrator, entity.name),
            },
        }

    def _role_directive(self, role_type: str) -> str:
        mapping = {
            "investigator": "持续缩小嫌疑范围，优先寻找可验证的新证据和时间线冲突。",
            "witness": "基于风险判断决定透露多少信息，必要时补充澄清但不应轻易全盘托出。",
            "suspect": "优先保护自身不被锁定，谨慎管理暴露风险并影响他人判断。",
        }
        return mapping.get(role_type, "根据角色目标推进情节。")

    def _investigation_objective(self, role_type: str) -> dict:
        mapping = {
            "investigator": {"primary": "identify_perpetrator", "secondary": ["validate_evidence", "resolve_timeline"]},
            "witness": {"primary": "survive_interrogation", "secondary": ["share_partial_truth"]},
            "suspect": {"primary": "avoid_detection", "secondary": ["distort_timeline", "protect_secret"]},
        }
        return mapping.get(role_type, {"primary": "advance_role_goal", "secondary": []})

    def _hidden_facts(self, role_type: str, is_perpetrator: bool, entity_name: str) -> list[str]:
        if role_type == "suspect" and is_perpetrator:
            return [
                f"{entity_name}掌握案件核心真相，并知道自己与关键事件存在直接关联。",
                "如果时间线被完整核对，隐藏事实会提高被锁定的概率。",
            ]
        if role_type == "witness":
            return ["部分记忆并不完整，且对公开全部信息保持顾虑。"]
        return []

    def _select_primary_perpetrator(
        self,
        *,
        scenario_type: str,
        entities: list,
        role_assignments: dict[str, str],
        relation_degree: Counter[str],
        timeline_mentions: Counter[str],
    ) -> str | None:
        if scenario_type != "case_reasoning":
            return None
        suspect_entities = [entity for entity in entities if role_assignments.get(str(entity.id)) == "suspect"]
        if not suspect_entities:
            return None
        ranked = sorted(
            suspect_entities,
            key=lambda entity: (
                self._suspicion_score(entity, relation_degree.get(str(entity.id), 0), timeline_mentions.get(str(entity.id), 0)),
                str(entity.id),
            ),
            reverse=True,
        )
        return str(ranked[0].id)

    def _suspicion_score(self, entity, relation_degree: int, timeline_mentions: int) -> float:
        score = 1.0 + relation_degree * 0.3 + timeline_mentions * 0.2
        summary = (entity.summary or "").lower()
        name = (entity.name or "").lower()
        suspicious_keywords = ["嫌疑", "争执", "冲突", "隐瞒", "威胁", "欠债", "可疑", "异常", "逃离", "动机"]
        for keyword in suspicious_keywords:
            if keyword in summary or keyword in name:
                score += 1.0
        if self._has_keyword(entity.name, entity.summary, ["调查者", "警官", "侦探", "证人", "目击"]):
            score -= 1.5
        return score

    def _has_keyword(self, name: str, summary: str | None, keywords: list[str]) -> bool:
        haystack = f"{name} {summary or ''}"
        return any(keyword in haystack for keyword in keywords)
