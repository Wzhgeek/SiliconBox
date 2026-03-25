from __future__ import annotations

import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from app.agents.context_builder import build_agent_context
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
        ):
            result = AgentInitializationService(db=object()).run(project_id=project_id, provider="rule")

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
        self.assertIn("掌握案件核心真相", suspect.persona_json["private_truth"]["hidden_facts"][0])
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
