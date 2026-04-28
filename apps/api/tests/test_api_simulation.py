from __future__ import annotations

import unittest
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.routes import projects as projects_route
from app.db.session import get_db
from app.main import create_app
from app.schemas.extraction import GraphEdge
from app.schemas.extraction import GraphNode
from app.schemas.extraction import GraphResponse


class SimulationApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.dependency_overrides[get_db] = lambda: SimpleNamespace()
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.app.dependency_overrides.clear()

    def test_create_simulation_endpoint_returns_run_metadata(self) -> None:
        project_id = uuid.uuid4()
        run_id = uuid.uuid4()

        with (
            patch.object(projects_route, "get_project", return_value=SimpleNamespace(id=project_id)),
            patch.object(projects_route, "SimulationService") as simulation_service_cls,
        ):
            simulation_service_cls.return_value.run.return_value = {
                "run_id": run_id,
                "status": "success",
                "current_round": 2,
                "total_events": 6,
                "provider": "llm",
            }
            response = self.client.post(
                f"/api/v1/projects/{project_id}/simulations",
                json={"run_name": "api_test_run", "max_rounds": 2, "provider": "rule"},
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["data"]["run_id"], str(run_id))
        self.assertEqual(payload["data"]["status"], "success")
        self.assertEqual(payload["data"]["current_round"], 2)
        self.assertEqual(payload["data"]["total_events"], 6)
        self.assertEqual(payload["data"]["provider"], "llm")

    def test_get_simulation_endpoint_exposes_llm_payload_fields(self) -> None:
        project_id = uuid.uuid4()
        run_id = uuid.uuid4()
        event_id = uuid.uuid4()
        now = datetime.now(timezone.utc)

        run = SimpleNamespace(
            id=run_id,
            project_id=project_id,
            parent_run_id=None,
            based_on_branch_id=None,
            run_name="api_test_run",
            scenario_type="case_reasoning",
            status="success",
            max_rounds=2,
            current_round=2,
            stop_reason="completed",
            config_json={"provider": "rule"},
            summary_json={
                "decision_source_counts": {"llm_deepseek": 4},
                "llm_usage": {"plan": "real_llm", "reflection": "template_fallback", "graph_judge": "template_fallback"},
                "stop_reason": "max_rounds_reached",
                "latest_decisions": [{"summary": "优先收集证据", "selected_action_type": "collect"}],
                "round_summaries": [{
                    "round_no": 1,
                    "narrative_summary": "第1轮总结",
                    "graph_judge_source_method": "template_fallback",
                    "graph_change_explanation": {"summary": "新增1条边"},
                }],
            },
            created_at=now,
            started_at=now,
            finished_at=now,
        )
        state = SimpleNamespace(
            id=uuid.uuid4(),
            project_id=project_id,
            run_id=run_id,
            branch_id=None,
            round_no=1,
            snapshot_json={"metrics": {"investigation_progress": 2}},
            state_hash="hash-1",
            is_checkpoint=True,
            created_at=now,
        )
        event = SimpleNamespace(
            id=event_id,
            project_id=project_id,
            run_id=run_id,
            branch_id=None,
            event_code="sim_test_01_01",
            event_type="simulated",
            title="investigator 执行 collect 第1轮",
            description="investigator 采取 `collect` 动作。 决策总结：优先收集证据。",
            happened_at_label="第1轮",
            happened_at_ts=None,
            round_no=1,
            importance_score=0.91,
            cause_event_ids=[],
            related_entity_ids=[],
            payload_json={
                "decision_source": "llm_deepseek",
                "plan_source_method": "real_llm",
                "reflection_source_method": "template_fallback",
                "llm_error": None,
                "decision_summary": "优先收集证据",
                "decision_rationale": "证据不足，先补充客观线索。",
                "selected_action_type": "collect",
                "priority_score": 0.86,
                "risk_score": 0.31,
                "utterance": "我先核对时间线，再决定下一步。",
                "information_share": ["监控记录存在空白段"],
                "dialogue_transcript": [{"kind": "utterance", "text": "我先核对时间线，再决定下一步。"}],
                "reflection_notes": ["collect_first"],
                "llm_raw_plan": {"provider": "fast"},
                "llm_raw_reflection": {"provider": "fast"},
            },
            created_at=now,
        )

        with (
            patch.object(projects_route, "get_project", return_value=SimpleNamespace(id=project_id)),
            patch.object(projects_route, "SimulationService") as simulation_service_cls,
        ):
            simulation_service_cls.return_value.get_run_detail.return_value = {
                "run": run,
                "states": [state],
                "events": [event],
            }
            response = self.client.get(f"/api/v1/projects/{project_id}/simulations/{run_id}")

        self.assertEqual(response.status_code, 200)
        payload = response.json()["data"]
        self.assertEqual(payload["run"]["summary_json"]["decision_source_counts"]["llm_deepseek"], 4)
        self.assertEqual(payload["run"]["summary_json"]["llm_usage"]["plan"], "real_llm")
        self.assertEqual(payload["run"]["summary_json"]["stop_reason"], "max_rounds_reached")
        self.assertEqual(payload["round_summaries"][0]["round_no"], 1)
        self.assertEqual(payload["round_summaries"][0]["graph_judge_source_method"], "template_fallback")
        self.assertEqual(payload["round_summaries"][0]["graph_change_explanation"]["summary"], "新增1条边")
        self.assertEqual(payload["events"][0]["payload_json"]["decision_summary"], "优先收集证据")
        self.assertEqual(payload["events"][0]["payload_json"]["plan_source_method"], "real_llm")
        self.assertEqual(payload["events"][0]["payload_json"]["decision_rationale"], "证据不足，先补充客观线索。")
        self.assertEqual(payload["events"][0]["payload_json"]["utterance"], "我先核对时间线，再决定下一步。")
        self.assertEqual(payload["events"][0]["payload_json"]["llm_raw_plan"]["provider"], "fast")

    def test_rounds_endpoints_return_grouped_round_data(self) -> None:
        project_id = uuid.uuid4()
        run_id = uuid.uuid4()
        now = datetime.now(timezone.utc)
        run = SimpleNamespace(
            id=run_id,
            project_id=project_id,
            parent_run_id=None,
            based_on_branch_id=None,
            run_name="rounds_run",
            scenario_type="case_reasoning",
            status="success",
            max_rounds=2,
            current_round=2,
            stop_reason="completed",
            config_json={"provider": "rule"},
            summary_json={"round_summaries": [{"round_no": 1, "narrative_summary": "r1 summary"}]},
            created_at=now,
            started_at=now,
            finished_at=now,
        )
        state = SimpleNamespace(
            id=uuid.uuid4(),
            project_id=project_id,
            run_id=run_id,
            branch_id=None,
            round_no=1,
            snapshot_json={"metrics": {"investigation_progress": 1}},
            state_hash="hash-1",
            is_checkpoint=True,
            created_at=now,
        )
        event = SimpleNamespace(
            id=uuid.uuid4(),
            project_id=project_id,
            run_id=run_id,
            branch_id=None,
            event_code="sim_round_01",
            event_type="simulated",
            title="r1",
            description="round 1 event",
            happened_at_label="第1轮",
            happened_at_ts=None,
            round_no=1,
            importance_score=0.8,
            cause_event_ids=[],
            related_entity_ids=[],
            payload_json={"decision_source": "llm_deepseek"},
            created_at=now,
        )

        with (
            patch.object(projects_route, "get_project", return_value=SimpleNamespace(id=project_id)),
            patch.object(projects_route, "SimulationService") as simulation_service_cls,
        ):
            simulation_service_cls.return_value.get_rounds.return_value = {
                "run": run,
                "rounds": [{"round_no": 1, "state": state, "events": [event]}],
            }
            rounds_response = self.client.get(f"/api/v1/projects/{project_id}/simulations/{run_id}/rounds")
            simulation_service_cls.return_value.get_round_detail.return_value = {
                "run": run,
                "round": {"round_no": 1, "state": state, "events": [event]},
            }
            round_response = self.client.get(f"/api/v1/projects/{project_id}/simulations/{run_id}/rounds/1")

        self.assertEqual(rounds_response.status_code, 200)
        self.assertEqual(round_response.status_code, 200)
        self.assertEqual(rounds_response.json()["data"]["rounds"][0]["round_no"], 1)
        self.assertEqual(rounds_response.json()["data"]["round_summaries"][0]["narrative_summary"], "r1 summary")
        self.assertEqual(round_response.json()["data"]["summary"]["round_no"], 1)
        self.assertEqual(round_response.json()["data"]["round"]["events"][0]["event_code"], "sim_round_01")

    def test_stream_endpoint_emits_sse_events(self) -> None:
        project_id = uuid.uuid4()

        import asyncio as _asyncio
        import queue as _queue

        class _FakeAsyncQueue:
            def __init__(self):
                self._q = _queue.Queue()
            async def put(self, item):
                self._q.put(item)
            def put_nowait(self, item):
                self._q.put_nowait(item)
            async def get(self):
                return self._q.get()

        def _run_coro_sync(coro):
            loop = _asyncio.new_event_loop()
            try:
                return loop.run_until_complete(coro)
            finally:
                loop.close()

        async def _fake_run_in_executor(_executor, fn):
            return fn()

        _mock_asyncio = SimpleNamespace(
            Queue=_FakeAsyncQueue,
            create_task=_run_coro_sync,
            get_running_loop=lambda: SimpleNamespace(
                call_soon_threadsafe=lambda fn, *args: fn(*args),
                run_in_executor=_fake_run_in_executor,
            ),
        )

        with (
            patch.object(projects_route, "get_project", return_value=SimpleNamespace(id=project_id)),
            patch.object(projects_route, "asyncio", _mock_asyncio),
        ):

            with patch.object(projects_route, "SimulationService") as simulation_service_cls:
                def run_side_effect(**kwargs):
                    kwargs["event_callback"]({"type": "round_started", "round_no": 1})
                    kwargs["event_callback"]({"type": "simulation_completed", "summary": {"total_rounds": 1}})
                    return {"run_id": uuid.uuid4(), "status": "success", "current_round": 1, "total_events": 0}

                simulation_service_cls.return_value.run.side_effect = run_side_effect

                response = self.client.post(
                    f"/api/v1/projects/{project_id}/simulations/stream",
                    json={"run_name": "stream_run", "max_rounds": 1, "provider": "rule"},
                )

        self.assertEqual(response.status_code, 200)
        body = response.text
        self.assertIn("event: simulation_started", body)
        self.assertIn("event: round_started", body)
        self.assertIn("event: simulation_completed", body)
        self.assertIn("event: simulation_result", body)

    def test_agent_interactions_endpoint_returns_aggregate_payload(self) -> None:
        project_id = uuid.uuid4()
        run_id = uuid.uuid4()

        with (
            patch.object(projects_route, "get_project", return_value=SimpleNamespace(id=project_id)),
            patch.object(projects_route, "SimulationService") as simulation_service_cls,
        ):
            simulation_service_cls.return_value.get_agent_interactions.return_value = {
                "run_id": run_id,
                "interaction_matrix": [
                    {"source_agent_id": "a1", "target_agent_id": "a2", "action_type": "question", "count": 2}
                ],
                "influence_edges": [
                    {"source_agent_id": "a1", "target_agent_id": "a2", "relation_type": "pressure_up", "round_no": 1}
                ],
                "agent_compare": [
                    {"agent_id": "a1", "interaction_count": 2}
                ],
            }
            response = self.client.get(f"/api/v1/projects/{project_id}/simulations/{run_id}/agent-interactions")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["interaction_matrix"][0]["count"], 2)

    def test_simulation_graph_endpoints_return_dynamic_graph_payload(self) -> None:
        project_id = uuid.uuid4()
        run_id = uuid.uuid4()
        graph = GraphResponse(
            nodes=[
                GraphNode(
                    id="entity-1",
                    label="嫌疑人A",
                    type="person",
                    attrs={"dynamic_state": {"exposure_score": 0.42}},
                ),
                GraphNode(
                    id="event-1",
                    label="investigator 执行 collect 第1轮",
                    type="simulation_event",
                    attrs={"round_no": 1, "decision_source": "llm_deepseek"},
                ),
            ],
            edges=[
                GraphEdge(
                    id="delta:1",
                    source="entity-1",
                    target="entity-1",
                    type="pressure_up",
                    weight=1.0,
                    attrs={"source_type": "simulation_delta"},
                )
            ],
            stats={"node_count": 2, "edge_count": 1},
            metadata={"run_id": str(run_id), "graph_mode": "simulation_round", "round_no": 1, "graph_explanation": {"source_of_truth": "world_state_graph_snapshot"}},
        )

        with (
            patch.object(projects_route, "get_project", return_value=SimpleNamespace(id=project_id)),
            patch.object(projects_route, "SimulationGraphService") as graph_service_cls,
        ):
            graph_service_cls.return_value.get_run_graph.return_value = graph
            run_graph_response = self.client.get(f"/api/v1/projects/{project_id}/simulations/{run_id}/graph")
            graph_service_cls.return_value.get_round_graph.return_value = graph
            round_graph_response = self.client.get(f"/api/v1/projects/{project_id}/simulations/{run_id}/graph/rounds/1")

        self.assertEqual(run_graph_response.status_code, 200)
        self.assertEqual(round_graph_response.status_code, 200)
        self.assertEqual(run_graph_response.json()["data"]["metadata"]["run_id"], str(run_id))
        self.assertIn("graph_explanation", run_graph_response.json()["data"]["metadata"])
        self.assertEqual(round_graph_response.json()["data"]["nodes"][1]["type"], "simulation_event")
        self.assertEqual(round_graph_response.json()["data"]["edges"][0]["attrs"]["source_type"], "simulation_delta")


if __name__ == "__main__":
    unittest.main()
