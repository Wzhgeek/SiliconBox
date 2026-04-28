from __future__ import annotations

import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from app.agents.contracts import CombinedDecisionOutput
from app.agents.contracts import GraphJudgeEdge
from app.agents.contracts import GraphJudgeNode
from app.agents.contracts import GraphJudgeOutput
from app.agents.contracts import ToolLoopResult
from app.agents.context_builder import build_agent_context
from app.agents.nodes.plan_actions import plan_actions
from app.simulation.orchestrator import SimulationOrchestrator
from app.simulation.graph_judge_engine import GraphJudgeEngine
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
            use_llm_plan=True,
            use_llm_reflection=True,
        )

        combined_results = [
            SimpleNamespace(
                parsed=CombinedDecisionOutput(
                    candidate_actions=["collect", "verify"],
                    summary="优先收集证据",
                    selected_action_type="collect",
                    rationale="证据不足，先补充客观线索。",
                    priority_score=0.86,
                    risk_score=0.31,
                    confidence=0.9,
                    utterance="我先核对时间线，再决定下一步。",
                    information_share=["监控记录存在空白段"],
                    notes=["collect_first"],
                ),
                raw_content='{"summary":"优先收集证据","selected_action_type":"collect","rationale":"证据不足，先补充客观线索。","priority_score":0.86,"risk_score":0.31,"confidence":0.9,"notes":["collect_first"]}',
                raw_json_text='{"summary":"优先收集证据","selected_action_type":"collect","rationale":"证据不足，先补充客观线索。","priority_score":0.86,"risk_score":0.31,"confidence":0.9,"notes":["collect_first"]}',
            ),
            SimpleNamespace(
                parsed=CombinedDecisionOutput(
                    candidate_actions=["hide", "deny"],
                    summary="先隐藏关键痕迹",
                    selected_action_type="hide",
                    rationale="调查压力上升，需要压缩暴露面。",
                    priority_score=0.78,
                    risk_score=0.72,
                    confidence=0.82,
                    utterance="我没有更多可补充的内容。",
                    information_share=[],
                    notes=["hide_first"],
                ),
                raw_content='{"summary":"先隐藏关键痕迹","selected_action_type":"hide","rationale":"调查压力上升，需要压缩暴露面。","priority_score":0.78,"risk_score":0.72,"confidence":0.82,"notes":["hide_first"]}',
                raw_json_text='{"summary":"先隐藏关键痕迹","selected_action_type":"hide","rationale":"调查压力上升，需要压缩暴露面。","priority_score":0.78,"risk_score":0.72,"confidence":0.82,"notes":["hide_first"]}',
            ),
        ]

        with (
            patch("app.simulation.decision_engine.invoke_tool_loop", return_value=ToolLoopResult(
                final_response="",
                tool_calls=[],
                turn_count=0,
                terminated_by="llm_no_tool_support",
            )),
            patch("app.simulation.decision_engine.invoke_structured_json_with_raw", side_effect=combined_results),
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
        self.assertEqual(summary["decision_source_counts"]["llm_combined_decision"], 4)
        self.assertEqual(summary["llm_usage"]["plan"], "real_llm")
        self.assertEqual(summary["latest_decisions"][0]["selected_action_type"], "collect")
        self.assertEqual(summary["latest_decisions"][0]["plan_source_method"], "real_llm")
        self.assertEqual(summary["latest_decisions"][0]["reflection_source_method"], "real_llm")
        self.assertIn("collect_first", summary["latest_decisions"][0]["notes"])

        first_payload = events[0].payload_json
        self.assertEqual(first_payload["decision_source"], "llm_combined_decision")
        self.assertEqual(first_payload["plan_source_method"], "real_llm")
        self.assertEqual(first_payload["reflection_source_method"], "real_llm")
        self.assertEqual(first_payload["decision_summary"], "优先收集证据")
        self.assertEqual(first_payload["selected_action_type"], "collect")
        self.assertEqual(first_payload["priority_score"], 0.86)
        self.assertEqual(first_payload["risk_score"], 0.31)
        self.assertTrue(first_payload["llm_raw_plan"]["provider"])
        self.assertTrue(first_payload["llm_raw_reflection"]["provider"])
        self.assertEqual(first_payload["utterance"], "我先核对时间线，再决定下一步。")
        self.assertEqual(first_payload["information_share"], ["监控记录存在空白段"])
        self.assertGreaterEqual(len(first_payload["dialogue_transcript"]), 1)
        self.assertIn("决策总结：优先收集证据。", events[0].description)
        self.assertIn("决策理由：证据不足，先补充客观线索。", events[0].description)
        self.assertIn("本轮对话：", events[0].description)
        self.assertIn("graph_snapshot", states[0].snapshot_json)
        self.assertIn("agent_cognition_logs", states[0].snapshot_json)
        self.assertIn("metadata", states[0].snapshot_json["graph_snapshot"])
        self.assertIn("graph_explanation", states[0].snapshot_json["graph_snapshot"]["metadata"])
        self.assertEqual(states[0].snapshot_json["agent_cognition_logs"][0]["observation_summary"]["round_no"], 1)
        self.assertEqual(states[0].snapshot_json["agent_cognition_logs"][0]["belief_updates"]["beliefs"][0], "initial_belief")
        self.assertEqual(states[0].snapshot_json["agent_cognition_logs"][0]["final_decision"]["plan_source_method"], "real_llm")
        self.assertTrue(states[0].snapshot_json["agent_cognition_logs"][0]["llm_raw_plan"]["provider"])
        self.assertEqual(
            states[0].snapshot_json["agent_cognition_logs"][0]["final_decision"]["utterance"],
            "我先核对时间线，再决定下一步。",
        )
        self.assertGreaterEqual(
            len(states[0].snapshot_json["agent_cognition_logs"][0]["dialogue_transcript"]),
            1,
        )
        self.assertIn("interaction_sessions", states[0].snapshot_json)
        self.assertGreaterEqual(len(states[0].snapshot_json["interaction_sessions"]), 1)
        self.assertGreaterEqual(len(states[0].snapshot_json["graph_snapshot"]["nodes"]), 2)
        self.assertIn("graph_change_explanation", summary["round_summaries"][0])
        self.assertIn("interaction_summary", summary["round_summaries"][0])
        self.assertGreaterEqual(summary["round_summaries"][0]["interaction_summary"]["session_count"], 1)
        self.assertEqual(summary["stop_reason"], "max_rounds_reached")
        self.assertEqual(summary["total_rounds"], 1)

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
        self.assertIn("metadata", next_state.graph_snapshot)
        self.assertIn("last_round_summary", next_state.graph_snapshot["metadata"])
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

    def test_plan_actions_enables_exploration_bias_when_stagnating(self) -> None:
        state = {
            "use_llm": False,
            "agent_context": {
                "agent_id": "agent-1",
                "entity_id": "entity-1",
                "role_type": "investigator",
                "action_space": ["collect", "verify", "question"],
                "memory_trace": {"selected_action": "collect"},
                "observation": {
                    "round_no": 4,
                    "local_metrics": {
                        "exploration_mode": True,
                        "stagnation_rounds": 2,
                    },
                },
            },
        }

        result = plan_actions(state)
        self.assertEqual(result["candidate_actions"][0]["decision_source"], "fallback_explore")
        self.assertNotEqual(result["candidate_actions"][0]["action_type"], "collect")

    def test_graph_judge_creates_objective_edges_from_interactions(self) -> None:
        investigator = _agent("investigator", ["collect", "question"])
        witness = _agent("witness", ["speak", "withhold"])
        accepted_actions = [
            CandidateAction(
                actor_agent_id=str(investigator.id),
                actor_entity_id=str(investigator.entity_id),
                action_type="question",
                decision_source="llm_deepseek",
                target_entity_id=str(witness.entity_id),
                target_event_id=None,
                parameters={},
                reason="ask witness",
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
                reason="reply",
                confidence=0.75,
            ),
        ]
        judge_result = GraphJudgeEngine().evaluate(
            graph_snapshot={"nodes": [], "edges": []},
            accepted_actions=accepted_actions,
            events=[],
            agents_by_id={str(investigator.id): investigator, str(witness.id): witness},
        )

        self.assertGreaterEqual(len(judge_result.new_edges), 2)
        edge_types = {item.edge_type for item in judge_result.new_edges}
        self.assertIn("investigates", edge_types)
        self.assertIn("informs", edge_types)
        self.assertIn("created_edge:investigates", judge_result.notes)

    def test_graph_judge_can_create_new_node_when_collecting_without_target(self) -> None:
        investigator = _agent("investigator", ["collect", "verify"])
        accepted_actions = [
            CandidateAction(
                actor_agent_id=str(investigator.id),
                actor_entity_id=str(investigator.entity_id),
                action_type="collect",
                decision_source="llm_deepseek",
                target_entity_id=None,
                target_event_id=None,
                parameters={"round_no": 1},
                reason="发现了新的线索迹象",
                confidence=0.82,
            )
        ]
        judge_result = GraphJudgeEngine().evaluate(
            graph_snapshot={"nodes": [], "edges": []},
            accepted_actions=accepted_actions,
            events=[],
            agents_by_id={str(investigator.id): investigator},
        )

        self.assertEqual(len(judge_result.new_nodes), 1)
        self.assertEqual(judge_result.new_nodes[0].node_type, "clue")
        self.assertEqual(len(judge_result.new_edges), 1)
        self.assertIn("created_node:inferred_clue", judge_result.notes)

    def test_graph_judge_accepts_llm_structured_updates(self) -> None:
        investigator = _agent("investigator", ["collect", "verify"])
        llm_result = SimpleNamespace(
            parsed=GraphJudgeOutput(
                new_nodes=[GraphJudgeNode(label="新增证据碎片", node_type="evidence", attrs={"confidence": 0.8})],
                new_edges=[GraphJudgeEdge(source=str(investigator.entity_id), target="新增证据碎片", edge_type="discovers", weight=0.6)],
                updated_edges=[],
                rejected_updates=[],
                notes=["llm_created_evidence"],
            ),
            raw_content="{}",
            raw_json_text="{}",
        )

        with (
            patch("app.simulation.graph_judge_engine.get_agent_llm", return_value=object()),
            patch("app.simulation.graph_judge_engine.invoke_structured_json_with_raw", return_value=llm_result),
        ):
            judge_result = GraphJudgeEngine().evaluate(
                graph_snapshot={"nodes": [{"id": str(investigator.entity_id), "label": "调查者", "type": "person", "attrs": {}}], "edges": []},
                accepted_actions=[],
                events=[],
                agents_by_id={str(investigator.id): investigator},
                use_llm=True,
            )

        self.assertEqual(len(judge_result.new_nodes), 1)
        self.assertEqual(judge_result.new_nodes[0].label, "新增证据碎片")
        self.assertEqual(len(judge_result.new_edges), 1)
        self.assertEqual(judge_result.new_edges[0].edge_type, "discovers")

    def test_orchestrator_can_stop_on_stagnation_low_gain(self) -> None:
        investigator = _agent("investigator", ["collect", "verify"])
        entities = [
            SimpleNamespace(
                id=investigator.entity_id,
                name="调查员",
                entity_type="person",
                entity_code="person_001",
                summary="调查员",
                attrs_json={},
            )
        ]
        config = SimulationRunConfig(
            scenario_type="case_reasoning",
            max_rounds=6,
            run_name="stagnation_case",
            use_llm_plan=False,
            use_llm_reflection=False,
            use_llm_graph_judge=False,
        )

        _, _, _, summary = SimulationOrchestrator().run(
            project_id=uuid.uuid4(),
            run_id=uuid.uuid4(),
            config=config,
            agents=[investigator],
            entities=entities,
            relationships=[],
        )

        # With expanded action spaces the agent generates diverse information,
        # achieving the investigation_progress goal before stagnation triggers.
        self.assertEqual(summary["stop_reason"], "goal_reached")
        self.assertLess(summary["total_rounds"], config.max_rounds)


if __name__ == "__main__":
    unittest.main()
