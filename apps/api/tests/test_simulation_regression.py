from __future__ import annotations

import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from app.agents.contracts import PlanActionsOutput
from app.agents.contracts import ReflectionOutput
from app.agents.context_builder import build_agent_context
from app.simulation.orchestrator import SimulationOrchestrator
from app.simulation.rule_engine import RuleEngine
from app.simulation.schemas import CandidateAction
from app.simulation.schemas import SimulationRunConfig
from app.simulation.schemas import WorldStateSnapshot
from app.simulation.state_updater import StateUpdater


def _agent(role_type: str, action_space: list[str]) -> SimpleNamespace:
    return SimpleNamespace(
        id=uuid.uuid4(),
        entity_id=uuid.uuid4(),
        role_type=role_type,
        action_space_json=action_space,
        goals_json=["advance_goal"],
        beliefs_json=["initial_belief"],
        traits_json=["cautious"],
        knowledge_scope_json=[],
        relations_json=[],
        persona_json={"style": "test"},
    )


class SimulationRegressionTest(unittest.TestCase):
    def test_orchestrator_persists_llm_details_into_events_and_summary(self) -> None:
        agents = [
            _agent("investigator", ["collect", "verify"]),
            _agent("suspect", ["hide", "deny"]),
        ]
        entities = [
            SimpleNamespace(id=agents[0].entity_id, name="调查者", entity_type="person", entity_code="person_001", summary="调查者", attrs_json={}),
            SimpleNamespace(id=agents[1].entity_id, name="嫌疑人", entity_type="person", entity_code="person_002", summary="嫌疑人", attrs_json={}),
        ]
        relationships = [
            SimpleNamespace(
                id=uuid.uuid4(),
                from_entity_id=agents[0].entity_id,
                to_entity_id=agents[1].entity_id,
                relation_type="suspects",
                weight=0.4,
                attrs_json={},
            )
        ]
        orchestrator = SimulationOrchestrator()
        config = SimulationRunConfig(
            scenario_type="case_reasoning",
            max_rounds=1,
            run_name="regression",
        )

        plan_results = [
            SimpleNamespace(
                parsed=PlanActionsOutput(candidate_actions=["collect", "verify"]),
                raw_content='{"candidate_actions":["collect","verify"]}',
                raw_json_text='{"candidate_actions":["collect","verify"]}',
            ),
            SimpleNamespace(
                parsed=PlanActionsOutput(candidate_actions=["hide", "deny"]),
                raw_content='{"candidate_actions":["hide","deny"]}',
                raw_json_text='{"candidate_actions":["hide","deny"]}',
            ),
        ]
        reflection_results = [
            SimpleNamespace(
                parsed=ReflectionOutput(
                    summary="优先收集证据",
                    selected_action_type="collect",
                    rationale="证据不足，先补充客观线索。",
                    priority_score=0.86,
                    risk_score=0.31,
                    confidence=0.9,
                    notes=["collect_first"],
                ),
                raw_content='{"summary":"优先收集证据","selected_action_type":"collect","rationale":"证据不足，先补充客观线索。","priority_score":0.86,"risk_score":0.31,"confidence":0.9,"notes":["collect_first"]}',
                raw_json_text='{"summary":"优先收集证据","selected_action_type":"collect","rationale":"证据不足，先补充客观线索。","priority_score":0.86,"risk_score":0.31,"confidence":0.9,"notes":["collect_first"]}',
            ),
            SimpleNamespace(
                parsed=ReflectionOutput(
                    summary="先隐藏关键痕迹",
                    selected_action_type="hide",
                    rationale="调查压力上升，需要压缩暴露面。",
                    priority_score=0.78,
                    risk_score=0.72,
                    confidence=0.82,
                    notes=["hide_first"],
                ),
                raw_content='{"summary":"先隐藏关键痕迹","selected_action_type":"hide","rationale":"调查压力上升，需要压缩暴露面。","priority_score":0.78,"risk_score":0.72,"confidence":0.82,"notes":["hide_first"]}',
                raw_json_text='{"summary":"先隐藏关键痕迹","selected_action_type":"hide","rationale":"调查压力上升，需要压缩暴露面。","priority_score":0.78,"risk_score":0.72,"confidence":0.82,"notes":["hide_first"]}',
            ),
        ]

        with (
            patch("app.agents.nodes.plan_actions.get_agent_llm", return_value=object()),
            patch("app.agents.nodes.reflect_and_score.get_agent_llm", return_value=object()),
            patch("app.agents.nodes.plan_actions.invoke_structured_json_with_raw", side_effect=plan_results),
            patch("app.agents.nodes.reflect_and_score.invoke_structured_json_with_raw", side_effect=reflection_results),
        ):
            states, events, branches, summary = orchestrator.run(
                project_id=uuid.uuid4(),
                run_id=uuid.uuid4(),
                config=config,
                agents=agents,
                entities=entities,
                relationships=relationships,
            )

        self.assertEqual(len(states), 1)
        self.assertEqual(len(events), 4)
        self.assertEqual(branches, [])
        self.assertEqual(summary["decision_source_counts"]["llm_deepseek"], 4)
        self.assertEqual(summary["latest_decisions"][0]["selected_action_type"], "collect")
        self.assertIn("collect_first", summary["latest_decisions"][0]["notes"])

        first_payload = events[0].payload_json
        self.assertEqual(first_payload["decision_source"], "llm_deepseek")
        self.assertEqual(first_payload["decision_summary"], "优先收集证据")
        self.assertEqual(first_payload["selected_action_type"], "collect")
        self.assertEqual(first_payload["priority_score"], 0.86)
        self.assertEqual(first_payload["risk_score"], 0.31)
        self.assertEqual(first_payload["llm_raw_plan"]["provider"], "deepseek")
        self.assertEqual(first_payload["llm_raw_reflection"]["provider"], "deepseek")
        self.assertIn("决策总结：优先收集证据。", events[0].description)
        self.assertIn("决策理由：证据不足，先补充客观线索。", events[0].description)
        self.assertIn("graph_snapshot", states[0].snapshot_json)
        self.assertGreaterEqual(len(states[0].snapshot_json["graph_snapshot"]["nodes"]), 2)

    def test_rule_engine_applies_information_and_role_constraints(self) -> None:
        witness = _agent("witness", ["speak", "withhold"])
        investigator = _agent("investigator", ["collect", "verify"])
        world_state = WorldStateSnapshot(
            round_no=2,
            recent_event_ids=[],
            metrics={"active_agents": 2, "scenario_type": "case_reasoning", "investigation_progress": 0},
        )
        actions = [
            CandidateAction(
                actor_agent_id=str(witness.id),
                actor_entity_id=str(witness.entity_id),
                action_type="speak",
                decision_source="llm_deepseek",
                target_entity_id=None,
                target_event_id=None,
                parameters={},
                reason="test",
                confidence=0.8,
            ),
            CandidateAction(
                actor_agent_id=str(investigator.id),
                actor_entity_id=str(investigator.entity_id),
                action_type="verify",
                decision_source="llm_deepseek",
                target_entity_id=None,
                target_event_id=None,
                parameters={},
                reason="test",
                confidence=0.75,
            ),
        ]

        result = RuleEngine().filter(
            candidate_actions=actions,
            world_state=world_state,
            agents_by_id={str(witness.id): witness, str(investigator.id): investigator},
        )

        self.assertEqual(len(result.accepted_actions), 0)
        rejection_reasons = {item["reason"] for item in result.rejected_actions}
        self.assertIn("witness_not_ready_to_speak", rejection_reasons)
        self.assertIn("no_recent_events_to_verify", rejection_reasons)

    def test_state_updater_generates_richer_agent_and_metric_state(self) -> None:
        investigator = _agent("investigator", ["collect", "verify"])
        witness = _agent("witness", ["speak", "withhold"])
        current_state = WorldStateSnapshot(
            round_no=1,
            agent_states=[
                {"agent_id": str(investigator.id), "pressure_level": 0.15, "knowledge_score": 0.1},
                {"agent_id": str(witness.id), "pressure_level": 0.15, "knowledge_score": 0.1},
            ],
            metrics={"active_agents": 2, "scenario_type": "case_reasoning", "investigation_progress": 0, "tension_level": 0.1},
        )
        accepted_actions = [
            CandidateAction(
                actor_agent_id=str(investigator.id),
                actor_entity_id=str(investigator.entity_id),
                action_type="collect",
                decision_source="llm_deepseek",
                target_entity_id=str(witness.entity_id),
                target_event_id=None,
                parameters={},
                reason="test",
                confidence=0.8,
            ),
            CandidateAction(
                actor_agent_id=str(witness.id),
                actor_entity_id=str(witness.entity_id),
                action_type="speak",
                decision_source="llm_deepseek",
                target_entity_id=str(investigator.entity_id),
                target_event_id=None,
                parameters={},
                reason="test",
                confidence=0.7,
            ),
        ]
        events = [
            {"related_entity_ids": [str(investigator.entity_id)]},
            {"related_entity_ids": [str(witness.entity_id)]},
        ]

        next_state = StateUpdater().update(
            current_state=current_state,
            accepted_actions=accepted_actions,
            events=events,
            agents=[investigator, witness],
            scenario_type="case_reasoning",
        )

        self.assertEqual(next_state.round_no, 2)
        self.assertGreater(next_state.metrics["investigation_progress"], 0)
        self.assertGreater(next_state.metrics["witness_cooperation"], 0.15)
        self.assertGreater(next_state.metrics["tension_level"], 0.1)
        self.assertEqual(len(next_state.relationship_deltas), 2)
        self.assertIn("graph_snapshot", next_state.to_dict())
        investigator_state = next(item for item in next_state.agent_states if item["agent_id"] == str(investigator.id))
        self.assertEqual(investigator_state["selected_action"], "collect")
        self.assertIn("collect", investigator_state["last_actions"])

    def test_context_builder_carries_forward_memory_trace(self) -> None:
        investigator = _agent("investigator", ["collect", "verify"])
        world_state = WorldStateSnapshot(
            round_no=3,
            agent_states=[
                {
                    "agent_id": str(investigator.id),
                    "selected_action": "verify",
                    "last_actions": ["collect", "verify"],
                    "pressure_level": 0.42,
                    "knowledge_score": 0.35,
                }
            ],
            metrics={"investigation_progress": 3, "tension_level": 0.4},
        )
        recent_events = [
            {"event_code": "e1", "title": "调查者核验线索", "description": "核验监控记录"},
            {"event_code": "e2", "title": "证人补充证词", "description": "证人提供了新时间线"},
        ]

        context = build_agent_context(
            agent=investigator,
            world_state=world_state,
            recent_events=recent_events,
            intervention_context=None,
        )

        self.assertEqual(context.memory_trace["selected_action"], "verify")
        self.assertEqual(context.memory_trace["last_actions"], ["collect", "verify"])
        self.assertEqual(context.memory_trace["pressure_level"], 0.42)
        self.assertEqual(context.memory_trace["knowledge_score"], 0.35)
        self.assertEqual(context.memory_trace["recent_event_titles"], ["调查者核验线索", "证人补充证词"])

    def test_context_builder_reads_evolved_graph_snapshot(self) -> None:
        investigator = _agent("investigator", ["collect", "verify"])
        witness = _agent("witness", ["speak", "withhold"])
        world_state = WorldStateSnapshot(
            round_no=2,
            agent_states=[
                {
                    "agent_id": str(investigator.id),
                    "entity_id": str(investigator.entity_id),
                    "selected_action": "collect",
                    "last_actions": ["collect"],
                    "pressure_level": 0.22,
                    "knowledge_score": 0.25,
                }
            ],
            graph_snapshot={
                "nodes": [
                    {"id": str(investigator.entity_id), "label": "调查者", "type": "person", "attrs": {}},
                    {"id": str(witness.entity_id), "label": "证人", "type": "person", "attrs": {}},
                ],
                "edges": [
                    {
                        "id": "dynamic:1",
                        "source": str(investigator.entity_id),
                        "target": str(witness.entity_id),
                        "type": "pressure_up",
                        "weight": 0.2,
                        "attrs": {"source_type": "simulation_delta"},
                    }
                ],
            },
            metrics={"investigation_progress": 2, "tension_level": 0.35},
        )

        context = build_agent_context(
            agent=investigator,
            world_state=world_state,
            recent_events=[],
            intervention_context=None,
        )

        self.assertEqual(len(context.observation.known_entities), 2)
        self.assertEqual(len(context.observation.known_relations), 1)
        self.assertEqual(len(context.observation.graph_neighbors), 1)
        self.assertEqual(context.memory_trace["graph_neighbor_count"], 1)


if __name__ == "__main__":
    unittest.main()
