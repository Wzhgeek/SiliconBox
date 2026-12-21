from __future__ import annotations

import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from app.agents.context_builder import build_agent_context
from app.agents.contracts import AgentInitItem
from app.agents.contracts import AgentInitPersonaBlock
from app.agents.contracts import AgentInitializationLLMOutput
from app.services.agent_service import AgentInitializationService
from app.simulation.schemas import WorldStateSnapshot


class AgentInitializationServiceTest(unittest.TestCase):
    def test_case_reasoning_init_assigns_private_truth_and_richer_roles(self) -> None:
        project_id = uuid.uuid4()
        investigator_entity = SimpleNamespace(
            id=uuid.uuid4(),
            name="调查者张警官",
            entity_type="person",
            summary="负责推进案件调查。",
        )
        witness_entity = SimpleNamespace(
            id=uuid.uuid4(),
            name="证人李某",
            entity_type="person",
            summary="目击到关键争执，但不愿完全公开细节。",
        )
        suspect_entity = SimpleNamespace(
            id=uuid.uuid4(),
            name="王某",
            entity_type="person",
            summary="与死者存在争执和债务纠纷，行为可疑并疑似隐瞒时间线。",
        )
        entities = [investigator_entity, witness_entity, suspect_entity]
        relationships = [
            SimpleNamespace(
                from_entity_id=investigator_entity.id,
                to_entity_id=suspect_entity.id,
                relation_type="investigates",
            ),
            SimpleNamespace(
                from_entity_id=witness_entity.id,
                to_entity_id=suspect_entity.id,
                relation_type="mentions",
            ),
        ]
        timeline = [
            SimpleNamespace(event_code="evt_001", related_entity_ids=[str(witness_entity.id), str(suspect_entity.id)]),
            SimpleNamespace(event_code="evt_002", related_entity_ids=[str(suspect_entity.id)]),
        ]
        created_agents: list = []
        llm_out = AgentInitializationLLMOutput(
            agents=[
                AgentInitItem(
                    entity_id=str(investigator_entity.id),
                    persona=AgentInitPersonaBlock(
                        role_type="investigator",
                        role_directive="缩小嫌疑并核对时间线。",
                        goals=["identify_perpetrator", "cross_check_timeline", "narrow_suspects", "collect_evidence"],
                        beliefs=["current_clues_are_incomplete", "timeline_conflicts_hide_truth", "suspect_ranking_is_unstable"],
                        traits=["methodical", "persistent", "skeptical"],
                        actions=["collect", "verify", "question"],
                        is_primary_perpetrator=False,
                        hidden_facts=[],
                        narrative_summary="主办侦查方向。",
                    ),
                ),
                AgentInitItem(
                    entity_id=str(witness_entity.id),
                    persona=AgentInitPersonaBlock(
                        role_type="witness",
                        role_directive="在风险下选择透露范围。",
                        goals=["provide_partial_testimony", "protect_self", "decide_whom_to_trust"],
                        beliefs=["revealing_all_information_has_risk", "some_people_cannot_be_fully_trusted"],
                        traits=["cautious", "impressionistic"],
                        actions=["speak", "withhold", "clarify"],
                        is_primary_perpetrator=False,
                        hidden_facts=["部分记忆并不完整，且对公开全部信息保持顾虑。"],
                        narrative_summary="关键目击证人。",
                    ),
                ),
                AgentInitItem(
                    entity_id=str(suspect_entity.id),
                    persona=AgentInitPersonaBlock(
                        role_type="suspect",
                        role_directive="降低被锁定概率。",
                        goals=["avoid_detection", "protect_secret", "shape_narrative", "reduce_exposure"],
                        beliefs=["investigation_is_progressing", "small_contradictions_can_trigger_exposure", "i_know_the_core_truth"],
                        traits=["defensive", "self_protective"],
                        actions=["hide", "deny", "contact"],
                        is_primary_perpetrator=True,
                        hidden_facts=["王某掌握案件核心真相，并知道自己与关键事件存在直接关联。"],
                        narrative_summary="重点嫌疑人。",
                    ),
                ),
            ]
        )
        raw_llm = SimpleNamespace(parsed=llm_out, raw_content="", raw_json_text="{}")

        with (
            patch("app.services.agent_service.get_project", return_value=SimpleNamespace(id=project_id, scenario_type="case_reasoning")),
            patch("app.services.agent_service.list_entities", return_value=entities),
            patch("app.services.agent_service.list_relationships", return_value=relationships),
            patch("app.services.agent_service.list_timeline_events", return_value=timeline),
            patch("app.services.agent_service.clear_project_agents"),
            patch(
                "app.services.agent_service.create_agents",
                side_effect=lambda _db, agents: created_agents.extend(agents) or agents,
            ),
            patch("app.services.agent_service.invoke_structured_json_with_raw", return_value=raw_llm),
        ):
            # The service now records and updates an observability Job, so it
            # needs a DB-like double rather than a bare object().
            result = AgentInitializationService(db=MagicMock()).run(
                project_id=project_id, provider="llm"
            )

        self.assertEqual(result["agent_count"], 3)
        self.assertIn("investigator", result["roles"])
        self.assertIn("witness", result["roles"])
        self.assertIn("suspect", result["roles"])

        investigator = next(agent for agent in created_agents if agent.role_type == "investigator")
        witness = next(agent for agent in created_agents if agent.role_type == "witness")
        suspect = next(agent for agent in created_agents if agent.role_type == "suspect")

        self.assertIn("identify_perpetrator", investigator.goals_json)
        self.assertIn("cross_check_timeline", investigator.goals_json)
        self.assertIn("decide_whom_to_trust", witness.goals_json)
        self.assertIn("reduce_exposure", suspect.goals_json)
        self.assertFalse(investigator.persona_json["private_truth"]["is_perpetrator"])
        self.assertTrue(suspect.persona_json["private_truth"]["is_perpetrator"])
        self.assertTrue(suspect.persona_json["private_truth"]["must_keep_hidden"])
        self.assertIn("核心真相", suspect.persona_json["private_truth"]["hidden_facts"][0])
        self.assertEqual(suspect.persona_json["investigation_objective"]["primary"], "avoid_detection")

    def test_context_builder_preserves_private_truth_for_agent(self) -> None:
        agent = SimpleNamespace(
            id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            role_type="suspect",
            goals_json=["avoid_detection"],
            beliefs_json=["investigation_is_progressing"],
            traits_json=["defensive"],
            knowledge_scope_json=[],
            relations_json=[],
            action_space_json=["hide", "deny"],
            persona_json={
                "entity_name": "王某",
                "private_truth": {
                    "is_perpetrator": True,
                    "must_keep_hidden": True,
                    "hidden_facts": ["王某知道自己参与了关键事件。"],
                },
            },
        )
        world_state = WorldStateSnapshot(
            round_no=1,
            graph_snapshot={"nodes": [{"id": str(agent.entity_id), "label": "王某"}], "edges": []},
            agent_states=[],
            metrics={"investigation_progress": 1},
        )
        context = build_agent_context(agent=agent, world_state=world_state, recent_events=[], intervention_context=None)

        self.assertTrue(context.persona["private_truth"]["is_perpetrator"])
        self.assertTrue(context.memory_trace["private_truth_active"])
        self.assertEqual(context.persona["entity_name"], "王某")


if __name__ == "__main__":
    unittest.main()
