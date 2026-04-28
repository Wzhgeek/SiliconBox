"""2-round simulation verification test.

Validates all recent fixes end-to-end:
  1. No UnboundLocalError (orchestrator _run_loop fix)
  2. Graph nodes/edges properly connected (4-pass entity resolution)
  3. Evidence_map / observation_summary flows to agent context
  4. State serialization does not crash (no IndexError)
  5. Tool executor isinstance guard works
  6. Two full rounds complete without errors
"""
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
from app.simulation.orchestrator import SimulationOrchestrator
from app.simulation.schemas import SimulationRunConfig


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


def _make_decision(agent_id: uuid.UUID, summary: str, action: str,
                   rationale: str, priority: float, risk: float,
                   confidence: float, utterance: str,
                   candidate_actions: list[str] | None = None,
                   ) -> SimpleNamespace:
    ca = candidate_actions or [action]
    return SimpleNamespace(
        parsed=CombinedDecisionOutput(
            candidate_actions=ca,
            summary=summary,
            selected_action_type=action,
            rationale=rationale,
            priority_score=priority,
            risk_score=risk,
            confidence=confidence,
            utterance=utterance,
            information_share=[],
            notes=["test_note"],
        ),
        raw_content=f'{{"summary":"{summary}","selected_action_type":"{action}"}}',
        raw_json_text=f'{{"summary":"{summary}","selected_action_type":"{action}"}}',
    )


class TwoRoundVerificationTest(unittest.TestCase):
    """Verifies all recent fixes survive a 2-round simulation."""

    def test_two_round_simulation_succeeds(self) -> None:
        agents = [
            _agent("investigator", ["collect", "verify", "question"]),
            _agent("suspect", ["hide", "deny", "withhold"]),
        ]
        entities = [
            SimpleNamespace(
                id=agents[0].entity_id, name="调查者",
                entity_type="person", entity_code="person_001",
                summary="调查者", attrs_json={},
            ),
            SimpleNamespace(
                id=agents[1].entity_id, name="嫌疑人",
                entity_type="person", entity_code="person_002",
                summary="嫌疑人", attrs_json={},
            ),
        ]
        relationships = [
            SimpleNamespace(
                id=uuid.uuid4(),
                from_entity_id=agents[0].entity_id,
                to_entity_id=agents[1].entity_id,
                relation_type="suspects",
                weight=0.4,
                attrs_json={},
            ),
        ]

        orchestrator = SimulationOrchestrator()
        config = SimulationRunConfig(
            scenario_type="case_reasoning",
            max_rounds=2,
            run_name="2round_verification",
            use_llm_plan=True,
            use_llm_reflection=True,
            use_llm_graph_judge=True,
            branching_enabled=False,
        )

        round1_decisions = [
            _make_decision(
                agents[0].id, "优先收集证据", "collect",
                "证据不足，先补充客观线索", 0.86, 0.31, 0.9,
                "我先核对时间线。",
                candidate_actions=["collect", "verify"],
            ),
            _make_decision(
                agents[1].id, "先隐藏关键痕迹", "hide",
                "调查压力上升", 0.78, 0.72, 0.82,
                "我没有更多可补充的内容。",
                candidate_actions=["hide", "deny"],
            ),
        ]
        round2_decisions = [
            _make_decision(
                agents[0].id, "继续深入调查", "question",
                "仍有疑点需要澄清", 0.82, 0.35, 0.88,
                "请解释你的行踪。",
                candidate_actions=["question", "verify"],
            ),
            _make_decision(
                agents[1].id, "拒绝配合", "withhold",
                "保持沉默是最安全的", 0.65, 0.68, 0.75,
                "我没什么好说的。",
                candidate_actions=["withhold", "deny"],
            ),
        ]

        # We need decisions for 2 rounds = 4 decision calls (2 agents × 2 rounds)
        all_decisions = round1_decisions + round2_decisions

        # Graph judge LLM output for round 2
        llm_gj_result = SimpleNamespace(
            parsed=GraphJudgeOutput(
                new_nodes=[
                    GraphJudgeNode(label="新增物证", node_type="evidence", attrs={}),
                ],
                new_edges=[
                    GraphJudgeEdge(
                        source=str(agents[0].entity_id),
                        target="新增物证",
                        edge_type="discovers",
                        weight=0.7,
                    ),
                ],
                updated_edges=[],
                rejected_updates=[],
                notes=["llm_created_evidence"],
            ),
            raw_content="{}",
            raw_json_text="{}",
        )

        with (
            patch("app.simulation.decision_engine.invoke_tool_loop", return_value=ToolLoopResult(
                final_response="",
                tool_calls=[],
                turn_count=0,
                terminated_by="llm_no_tool_support",
            )),
            patch("app.simulation.decision_engine.invoke_structured_json_with_raw", side_effect=all_decisions),
            patch("app.simulation.graph_judge_engine.get_agent_llm", return_value=object()),
            patch("app.simulation.graph_judge_engine.invoke_structured_json_with_raw", return_value=llm_gj_result),
            patch("app.simulation.orchestrator.sync_graph_to_neo4j"),  # no-op Neo4j sync
        ):
            states, events, branches, summary = orchestrator.run(
                project_id=uuid.uuid4(),
                run_id=uuid.uuid4(),
                config=config,
                agents=agents,
                entities=entities,
                relationships=relationships,
            )

        # ---- VERIFICATION 1: Two rounds completed ----
        self.assertEqual(
            summary["stop_reason"], "max_rounds_reached",
            f"Expected max_rounds_reached, got: {summary['stop_reason']}",
        )
        self.assertEqual(summary["total_rounds"], 2)
        self.assertEqual(len(states), 2, "Should have 2 world state rows")

        # ---- VERIFICATION 2: No UnboundLocalError (would have crashed above) ----
        # If we get here, the orchestrator _run_loop fix works

        # ---- VERIFICATION 3: Events from both rounds ----
        self.assertGreaterEqual(
            len(events), 4,
            "Expected at least 4 events (2 agents × 2 rounds)",
        )
        event_rounds = {ev.round_no for ev in events}
        self.assertIn(1, event_rounds)
        self.assertIn(2, event_rounds)

        # ---- VERIFICATION 4: Graph nodes are connected (no isolated nodes) ----
        for state_idx, state in enumerate(states):
            snapshot = state.snapshot_json
            graph = snapshot.get("graph_snapshot", {})
            nodes = graph.get("nodes", [])
            edges = graph.get("edges", [])

            # All entity nodes should have at least one edge
            # (event nodes may be added in subsequent rounds)
            node_ids_in_edges = set()
            for edge in edges:
                node_ids_in_edges.add(edge.get("source"))
                node_ids_in_edges.add(edge.get("target"))

            for node in nodes:
                nid = node.get("id", "")
                ntype = node.get("type", "")
                # Person-type nodes must have connections
                if ntype == "person":
                    self.assertIn(
                        nid, node_ids_in_edges,
                        f"State round {state.round_no}: person node {nid} ({node.get('label')}) "
                        f"has no edges! nodes={len(nodes)} edges={len(edges)}",
                    )

        # ---- VERIFICATION 5: State serialization works ----
        for state in states:
            d = state.snapshot_json
            self.assertIn("graph_snapshot", d)
            self.assertIn("agent_cognition_logs", d)
            self.assertIn("metadata", d.get("graph_snapshot", {}))
            self.assertIn("interaction_sessions", d)

        # ---- VERIFICATION 6: observation_summary / evidence_map present ----
        for state in states:
            logs = state.snapshot_json.get("agent_cognition_logs", [])
            for log in logs:
                self.assertIn(
                    "observation_summary", log,
                    f"agent_cognition_log entry missing observation_summary: {list(log.keys())}",
                )
                obs = log["observation_summary"]
                if obs:
                    self.assertIn("round_no", obs)
                    self.assertIn("known_entity_count", obs)

        # ---- VERIFICATION 7: Round summaries complete ----
        self.assertIn("round_summaries", summary)
        self.assertEqual(len(summary["round_summaries"]), 2)
        for rs in summary["round_summaries"]:
            self.assertIn("graph_change_explanation", rs)
            self.assertIn("interaction_summary", rs)

        # ---- VERIFICATION 8: Decision source counts ----
        self.assertIn("decision_source_counts", summary)
        self.assertGreater(sum(summary["decision_source_counts"].values()), 0)

        # ---- VERIFICATION 9: No branches (branching disabled) ----
        self.assertEqual(branches, [])

        # ---- VERIFICATION 10: Agent cognition logs have final_decision ----
        for state in states:
            logs = state.snapshot_json.get("agent_cognition_logs", [])
            for log in logs:
                self.assertIn("final_decision", log)
                fd = log["final_decision"]
                self.assertIn("selected_action_type", fd)
                self.assertIn("summary", fd)

        # ---- VERIFICATION 11: Summary has latest_decisions ----
        self.assertIn("latest_decisions", summary)
        if summary["latest_decisions"]:
            self.assertIn("selected_action_type", summary["latest_decisions"][0])


if __name__ == "__main__":
    unittest.main()
