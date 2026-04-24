from __future__ import annotations

import types
import unittest
import uuid

from app.simulation.rule_engine import RuleEngine
from app.simulation.schemas import CandidateAction
from app.simulation.schemas import WorldStateSnapshot
from app.simulation.scenario_adapters import CaseReasoningAdapter
from app.simulation.scenario_adapters import get_scenario_adapter
from app.simulation.termination_engine import TerminationEngine
from app.simulation.scenario_templates import get_scenario_template


class ScenarioAdapterTests(unittest.TestCase):
    def test_case_reasoning_adapter_is_registered(self) -> None:
        adapter = get_scenario_adapter("case_reasoning")
        self.assertEqual(adapter.scenario_type, "case_reasoning")
        template = get_scenario_template("case_reasoning")
        self.assertEqual(template["code"], "case_reasoning_core_v1")
        self.assertIn("termination_rules", template)

    def test_case_reasoning_role_assignment_prefers_investigator_then_witness(self) -> None:
        adapter = CaseReasoningAdapter()
        entities = [
            types.SimpleNamespace(id=uuid.uuid4(), name="调查员张某", entity_type="person", summary="负责办案"),
            types.SimpleNamespace(id=uuid.uuid4(), name="邻居王某", entity_type="person", summary="目击了争执经过"),
            types.SimpleNamespace(id=uuid.uuid4(), name="保安刘某", entity_type="person", summary="与案件存在嫌疑"),
        ]
        assignments = adapter.build_role_assignments(entities)
        self.assertEqual(assignments[str(entities[0].id)], "investigator")
        self.assertEqual(assignments[str(entities[1].id)], "witness")
        self.assertEqual(assignments[str(entities[2].id)], "suspect")

    def test_rule_engine_uses_adapter_specific_rejection(self) -> None:
        witness = types.SimpleNamespace(
            id=uuid.uuid4(),
            entity_id=uuid.uuid4(),
            role_type="witness",
            action_space_json=["speak", "withhold"],
            knowledge_scope_json=[],
        )
        action = CandidateAction(
            actor_agent_id=str(witness.id),
            actor_entity_id=str(witness.entity_id),
            action_type="speak",
            decision_source="llm_deepseek",
            target_entity_id=None,
            target_event_id=None,
            parameters={},
            reason="test",
            confidence=0.9,
        )
        world_state = WorldStateSnapshot(
            round_no=1,
            metrics={"scenario_type": "case_reasoning", "investigation_progress": 0, "active_agents": 1},
        )
        result = RuleEngine().filter(
            candidate_actions=[action],
            world_state=world_state,
            agents_by_id={str(witness.id): witness},
        )
        self.assertEqual(result.rejected_actions[0]["reason"], "witness_not_ready_to_speak")

    def test_termination_engine_accepts_adapter_context(self) -> None:
        should_stop, reason = TerminationEngine().should_stop(
            current_round=1,
            max_rounds=5,
            accepted_action_count=1,
            information_gain={"new_information_count": 2, "current_metrics": {"investigation_progress": 9}},
            scenario_template=get_scenario_template("case_reasoning"),
            scenario_type="case_reasoning",
        )
        self.assertTrue(should_stop)
        self.assertEqual(reason, "goal_reached")

    def test_termination_engine_stops_after_consecutive_low_gain_rounds(self) -> None:
        should_stop, reason = TerminationEngine().should_stop(
            current_round=3,
            max_rounds=6,
            accepted_action_count=2,
            information_gain={"new_information_count": 1, "current_metrics": {"investigation_progress": 2}},
            scenario_template={
                "termination_rules": {
                    "min_information_gain": 0,
                    "low_gain_threshold": 1,
                    "low_gain_rounds_to_stop": 2,
                }
            },
            scenario_type="case_reasoning",
            consecutive_low_gain_rounds=2,
        )
        self.assertTrue(should_stop)
        self.assertEqual(reason, "stagnation_low_gain")

    def test_social_opinion_adapter_exposes_interaction_and_report_presentation(self) -> None:
        adapter = get_scenario_adapter("social_opinion")
        self.assertEqual(adapter.public_session_type(4), "public_discussion")
        self.assertIn("公开传播", adapter.public_session_topic())
        self.assertIn("舆情演化报告", adapter.report_title("测试项目", "第1轮"))
        self.assertEqual(adapter.report_markdown_heading("测试项目"), "# 测试项目 报告")
        self.assertEqual(adapter.event_title(role_type="official", action_type="announce", round_no=1), "official：舆情动作「announce」")
        self.assertEqual(adapter.graph_relation_type(role_type="spreader", action_type="repost"), "amplifies")
        self.assertIn(
            "舆情场景中",
            adapter.event_description(
                role_type="official",
                action_type="announce",
                reason="test",
                decision_summary="发布说明",
                decision_rationale="回应舆论",
                priority_score=0.8,
                risk_score=0.2,
                transcript=[],
            ),
        )

    def test_world_cup_sim_adapter_registered(self) -> None:
        adapter = get_scenario_adapter("world_cup_sim")
        self.assertEqual(adapter.scenario_type, "world_cup_sim")
        t = get_scenario_template("world_cup_sim")
        self.assertEqual(t["code"], "world_cup_sim_core_v1")
        self.assertIn("broadcast_heat", t.get("initial_metrics", {}))
        self.assertEqual(adapter.intent_for_action("headline"), "broadcast")
        self.assertIn("赛会", adapter.round_narrative(
            round_no=1, agent_summaries=[], accepted_action_count=0, event_count=0,
            graph_change_explanation={}, information_gain={},
        ))

    def test_peer_review_adapter_registered(self) -> None:
        adapter = get_scenario_adapter("peer_review")
        self.assertEqual(adapter.scenario_type, "peer_review")
        t = get_scenario_template("peer_review")
        self.assertEqual(t.get("termination_rules", {}).get("goal_metric"), "review_depth")
        self.assertEqual(adapter.graph_relation_type(role_type="reviewer", action_type="score"), "assesses")
        self.assertEqual(adapter.graph_relation_type(role_type="author", action_type="rebut"), "responds_to")

    def test_three_kingdoms_adapter_registered(self) -> None:
        adapter = get_scenario_adapter("three_kingdoms")
        self.assertEqual(adapter.scenario_type, "three_kingdoms")
        t = get_scenario_template("three_kingdoms")
        self.assertEqual(t.get("termination_rules", {}).get("goal_metric"), "plot_momentum")
        self.assertEqual(adapter.actions_for_role("advisor"), ["stratagem", "briefing", "dissuade"])


if __name__ == "__main__":
    unittest.main()
