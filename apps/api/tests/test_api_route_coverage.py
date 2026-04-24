from __future__ import annotations

import tempfile
import unittest
import uuid
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.routes import health as health_route
from app.api.routes import jobs as jobs_route
from app.api.routes import projects as projects_route
from app.db.session import get_db
from app.main import create_app
from app.schemas.extraction import GraphResponse


class ApiRouteCoverageTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.dependency_overrides[get_db] = lambda: SimpleNamespace()
        self.client = TestClient(self.app)
        self.now = datetime.now(timezone.utc)
        self.project_id = uuid.uuid4()
        self.run_id = uuid.uuid4()
        self.document_id = uuid.uuid4()
        self.agent_id = uuid.uuid4()
        self.branch_id = uuid.uuid4()
        self.intervention_id = uuid.uuid4()
        self.job_id = uuid.uuid4()
        self.report_id = uuid.uuid4()

    def tearDown(self) -> None:
        self.app.dependency_overrides.clear()

    def _project(self) -> SimpleNamespace:
        return SimpleNamespace(
            id=self.project_id,
            code="route-coverage-project",
            name="Route Coverage Project",
            scenario_type="case_reasoning",
            status="draft",
            description="coverage",
            demo_dataset_code="case_demo_001",
            created_at=self.now,
            updated_at=self.now,
        )

    def _document(self) -> SimpleNamespace:
        return SimpleNamespace(
            id=self.document_id,
            project_id=self.project_id,
            name="材料.md",
            source_type="upload",
            file_type="md",
            storage_path="/tmp/material.md",
            content_text="# material",
            parse_status="success",
            parse_error=None,
            meta_json={"original_filename": "材料.md"},
            created_at=self.now,
            updated_at=self.now,
        )

    def _agent(self) -> SimpleNamespace:
        return SimpleNamespace(
            id=self.agent_id,
            project_id=self.project_id,
            entity_id=uuid.uuid4(),
            role_type="investigator",
            status="active",
            goals_json=[],
            beliefs_json=[],
            traits_json=[],
            knowledge_scope_json=[],
            relations_json=[],
            action_space_json=[],
            persona_json={},
            init_source="manual",
            created_at=self.now,
            updated_at=self.now,
        )

    def _run(self) -> SimpleNamespace:
        return SimpleNamespace(
            id=self.run_id,
            project_id=self.project_id,
            parent_run_id=None,
            based_on_branch_id=None,
            run_name="coverage_run",
            scenario_type="case_reasoning",
            status="success",
            max_rounds=2,
            current_round=2,
            stop_reason="completed",
            config_json={},
            summary_json={},
            created_at=self.now,
            started_at=self.now,
            finished_at=self.now,
        )

    def _state(self) -> SimpleNamespace:
        return SimpleNamespace(
            id=uuid.uuid4(),
            project_id=self.project_id,
            run_id=self.run_id,
            branch_id=None,
            round_no=1,
            snapshot_json={"metrics": {"tension_level": 0.2}},
            state_hash="hash-1",
            is_checkpoint=True,
            created_at=self.now,
        )

    def _event(self) -> SimpleNamespace:
        return SimpleNamespace(
            id=uuid.uuid4(),
            project_id=self.project_id,
            run_id=self.run_id,
            branch_id=None,
            event_code="sim_test_01",
            event_type="simulated",
            title="investigator 执行 collect 第1轮",
            description="desc",
            happened_at_label="第1轮",
            happened_at_ts=None,
            round_no=1,
            importance_score=0.9,
            cause_event_ids=[],
            related_entity_ids=[],
            payload_json={"decision_source": "llm_deepseek"},
            created_at=self.now,
        )

    def _graph(self) -> dict:
        return {
            "nodes": [{"id": "n1", "label": "Node 1", "type": "person", "attrs": {"source_type": "manual"}}],
            "edges": [{"id": "e1", "source": "n1", "target": "n1", "type": "self", "weight": 1.0, "attrs": {"source_type": "manual"}}],
            "stats": {"node_count": 1, "edge_count": 1},
            "metadata": {"storage": "neo4j"},
        }

    def test_health_and_job_routes(self) -> None:
        job = SimpleNamespace(
            id=self.job_id,
            project_id=self.project_id,
            job_type="extract",
            status="success",
            progress=100,
            request_json={},
            result_json={},
            error_message=None,
            started_at=self.now,
            finished_at=self.now,
            created_at=self.now,
        )
        with (
            patch.object(health_route, "check_postgres_health", return_value=(True, "connected")),
            patch.object(health_route, "check_neo4j_health", return_value=(True, "connected")),
            patch.object(jobs_route, "get_job", return_value=job),
        ):
            health_resp = self.client.get("/api/v1/health")
            job_resp = self.client.get(f"/api/v1/jobs/{self.job_id}")

        self.assertEqual(health_resp.status_code, 200)
        self.assertEqual(job_resp.status_code, 200)

    def test_project_and_document_routes(self) -> None:
        project = self._project()
        document = self._document()
        updated_project = SimpleNamespace(**{**project.__dict__, "name": "Renamed"})

        with tempfile.TemporaryDirectory() as tmp_dir:
            temp_file = Path(tmp_dir) / "upload.md"
            temp_file.write_text("# upload", encoding="utf-8")
            document_for_preview = SimpleNamespace(**{**document.__dict__, "storage_path": str(temp_file), "content_text": "# upload"})

            with (
                patch.object(projects_route, "create_project", return_value=project),
                patch.object(projects_route, "list_projects", return_value=([project], False, None)),
                patch.object(projects_route, "get_project", return_value=project),
                patch.object(projects_route, "ScenarioRegistryService") as scenario_service_cls,
                patch.object(projects_route, "project_summary_counts", return_value={"document_count": 1, "job_count": 1}),
                patch.object(projects_route, "SimulationService") as simulation_service_cls,
                patch.object(projects_route, "update_project", return_value=updated_project),
                patch.object(projects_route, "delete_project"),
                patch.object(projects_route, "neo4j_clear_project_graph"),
                patch.object(projects_route, "_project_storage_dir", return_value=Path(tmp_dir)),
                patch.object(projects_route, "create_document", return_value=document),
                patch.object(projects_route, "create_job"),
                patch.object(projects_route, "list_documents", return_value=[document]),
                patch.object(projects_route, "get_document", return_value=document_for_preview),
                patch.object(projects_route, "get_demo_document_payload", return_value={"name": "demo.md", "file_type": "md", "storage_filename": "demo.md", "content_text": "# demo", "meta_json": {}}),
                patch.object(projects_route, "ensure_demo_storage", return_value=str(temp_file)),
            ):
                scenario_service_cls.return_value.get_by_type.return_value = SimpleNamespace(
                    id=uuid.uuid4(),
                    scenario_type="case_reasoning",
                    enabled=True,
                )
                simulation_service_cls.return_value.get_project_dashboard.return_value = {
                    "counts": {"document_count": 1, "job_count": 1},
                    "graph_stats": {"node_count": 0, "edge_count": 0},
                    "latest_run": None,
                    "latest_round_summary": None,
                    "latest_report": None,
                    "scenario_template": {"code": "case_reasoning_core_v1"},
                }
                create_resp = self.client.post("/api/v1/projects", json={"name": "P1", "scenario_type": "case_reasoning"})
                list_resp = self.client.get("/api/v1/projects")
                detail_resp = self.client.get(f"/api/v1/projects/{self.project_id}")
                dashboard_resp = self.client.get(f"/api/v1/projects/{self.project_id}/dashboard")
                patch_resp = self.client.patch(f"/api/v1/projects/{self.project_id}", json={"name": "Renamed"})
                upload_resp = self.client.post(
                    f"/api/v1/projects/{self.project_id}/documents",
                    data={"source_type": "upload", "name": "材料"},
                    files={"file": ("upload.md", b"# upload", "text/markdown")},
                )
                docs_resp = self.client.get(f"/api/v1/projects/{self.project_id}/documents")
                doc_resp = self.client.get(f"/api/v1/projects/{self.project_id}/documents/{self.document_id}")
                import_resp = self.client.post(
                    f"/api/v1/projects/{self.project_id}/documents/import-demo",
                    json={"demo_dataset_code": "case_demo_001"},
                )
                download_resp = self.client.get(f"/api/v1/projects/{self.project_id}/documents/{self.document_id}/download")
                preview_resp = self.client.get(f"/api/v1/projects/{self.project_id}/documents/{self.document_id}/preview")
                delete_resp = self.client.delete(f"/api/v1/projects/{self.project_id}")

        for resp in (create_resp, list_resp, detail_resp, dashboard_resp, patch_resp, upload_resp, docs_resp, doc_resp, import_resp, download_resp, preview_resp, delete_resp):
            self.assertEqual(resp.status_code, 200)

    def test_create_project_validates_scenario_type(self) -> None:
        with (
            patch.object(projects_route, "ScenarioRegistryService") as scenario_service_cls,
            patch.object(projects_route, "create_project") as create_project_mock,
        ):
            scenario_service_cls.return_value.get_by_type.return_value = None
            not_found_resp = self.client.post("/api/v1/projects", json={"name": "P1", "scenario_type": "unknown"})
            self.assertEqual(not_found_resp.status_code, 400)
            self.assertIn("scenario_type not found", not_found_resp.json()["detail"])
            create_project_mock.assert_not_called()

            scenario_service_cls.return_value.get_by_type.return_value = SimpleNamespace(enabled=False)
            disabled_resp = self.client.post("/api/v1/projects", json={"name": "P1", "scenario_type": "case_reasoning"})
            self.assertEqual(disabled_resp.status_code, 400)
            self.assertIn("scenario_type disabled", disabled_resp.json()["detail"])
            create_project_mock.assert_not_called()

    def test_extraction_entity_timeline_graph_and_agent_routes(self) -> None:
        project = self._project()
        agent = self._agent()
        event = self._event()
        graph = self._graph()
        with (
            patch.object(projects_route, "get_project", return_value=project),
            patch.object(projects_route, "ExtractionService") as extraction_service_cls,
            patch.object(projects_route, "list_entities", return_value=[]),
            patch.object(projects_route, "list_timeline_events", return_value=[event]),
            patch.object(projects_route, "GraphService") as graph_service_cls,
            patch.object(projects_route, "AgentInitializationService") as agent_init_cls,
            patch.object(projects_route, "list_agents", return_value=[agent]),
            patch.object(projects_route, "create_agent", return_value=agent),
            patch.object(projects_route, "get_agent", return_value=agent),
            patch.object(projects_route, "update_agent", return_value=agent),
            patch.object(projects_route, "delete_agent"),
        ):
            extraction_service_cls.return_value.run.return_value = {
                "job_id": self.job_id,
                "status": "success",
                "provider": "llm",
                "entity_count": 1,
                "relationship_count": 1,
                "timeline_event_count": 1,
            }
            graph_service = graph_service_cls.return_value
            graph_service.get_graph.return_value = GraphResponse(**graph)
            graph_service.sync_project_graph.return_value = GraphResponse(**graph)
            graph_service.create_node.return_value = graph["nodes"][0]
            graph_service.update_node.return_value = graph["nodes"][0]
            graph_service.create_edge.return_value = graph["edges"][0]
            graph_service.update_edge.return_value = graph["edges"][0]
            agent_init_cls.return_value.run.return_value = {"agent_count": 1, "provider": "llm", "roles": ["investigator"]}
            simulation_service_cls = None

            extract_resp = self.client.post(f"/api/v1/projects/{self.project_id}/extract", json={"provider": "llm"})
            entities_resp = self.client.get(f"/api/v1/projects/{self.project_id}/entities")
            timeline_resp = self.client.get(f"/api/v1/projects/{self.project_id}/timeline")
            graph_resp = self.client.get(f"/api/v1/projects/{self.project_id}/graph")
            sync_resp = self.client.post(f"/api/v1/projects/{self.project_id}/graph/sync")
            node_create_resp = self.client.post(f"/api/v1/projects/{self.project_id}/graph/nodes", json={"label": "Node 1", "type": "person"})
            node_update_resp = self.client.patch(f"/api/v1/projects/{self.project_id}/graph/nodes/n1", json={"label": "Node 1"})
            node_delete_resp = self.client.delete(f"/api/v1/projects/{self.project_id}/graph/nodes/n1")
            graph_service.promote_node_to_agent.return_value = agent
            promote_agent_resp = self.client.post(
                f"/api/v1/projects/{self.project_id}/graph/nodes/{agent.entity_id}/promote-to-agent",
                json={"entity_id": str(agent.entity_id), "role_type": "investigator"},
            )
            edge_create_resp = self.client.post(f"/api/v1/projects/{self.project_id}/graph/edges", json={"source": "n1", "target": "n1", "type": "self"})
            edge_update_resp = self.client.patch(f"/api/v1/projects/{self.project_id}/graph/edges/e1", json={"weight": 2.0})
            edge_delete_resp = self.client.delete(f"/api/v1/projects/{self.project_id}/graph/edges/e1")
            agent_init_resp = self.client.post(f"/api/v1/projects/{self.project_id}/agents/init", json={})
            agents_resp = self.client.get(f"/api/v1/projects/{self.project_id}/agents")
            with patch.object(projects_route, "SimulationService") as simulation_service_cls:
                simulation_service_cls.return_value.get_agent_detail.return_value = {
                    "agent": agent,
                    "entity_name": "调查者",
                    "latest_state": {},
                    "memory_view": {},
                    "beliefs_view": {},
                    "trajectory": [],
                }
                simulation_service_cls.return_value.get_agent_memory.return_value = {
                    "agent_id": self.agent_id,
                    "entity_name": "调查者",
                    "memory_view": {},
                    "beliefs_view": {},
                    "latest_state": {},
                }
                simulation_service_cls.return_value.get_agent_sessions.return_value = {
                    "agent_id": self.agent_id,
                    "entity_name": "调查者",
                    "rounds": [],
                }
                agent_detail_resp = self.client.get(f"/api/v1/projects/{self.project_id}/agents/{self.agent_id}")
                agent_memory_resp = self.client.get(f"/api/v1/projects/{self.project_id}/agents/{self.agent_id}/memory")
                agent_sessions_resp = self.client.get(f"/api/v1/projects/{self.project_id}/agents/{self.agent_id}/sessions")
            agent_create_resp = self.client.post(
                f"/api/v1/projects/{self.project_id}/agents",
                json={"entity_id": str(agent.entity_id), "role_type": "investigator"},
            )
            agent_update_resp = self.client.patch(f"/api/v1/projects/{self.project_id}/agents/{self.agent_id}", json={"status": "paused"})
            agent_delete_resp = self.client.delete(f"/api/v1/projects/{self.project_id}/agents/{self.agent_id}")

        for resp in (
            extract_resp, entities_resp, timeline_resp, graph_resp, sync_resp, node_create_resp,
            node_update_resp, node_delete_resp, promote_agent_resp, edge_create_resp, edge_update_resp, edge_delete_resp,
            agent_init_resp, agents_resp, agent_detail_resp, agent_memory_resp, agent_sessions_resp, agent_create_resp, agent_update_resp, agent_delete_resp
        ):
            self.assertEqual(resp.status_code, 200)

    def test_simulation_and_branch_routes(self) -> None:
        project = self._project()
        run = self._run()
        state = self._state()
        event = self._event()
        graph = GraphResponse(**self._graph())
        intervention = SimpleNamespace(
            id=self.intervention_id,
            project_id=self.project_id,
            run_id=self.run_id,
            branch_id=None,
            target_round_no=1,
            intervention_type="manual_adjustment",
            title="I1",
            raw_input="change",
            normalized_json={},
            impact_scope_json={},
            status="created",
            created_at=self.now,
            applied_at=None,
        )
        branch = SimpleNamespace(
            id=self.branch_id,
            project_id=self.project_id,
            run_id=self.run_id,
            parent_branch_id=None,
            source_state_id=None,
            branch_name="B1",
            trigger_type="threshold",
            trigger_round_no=1,
            trigger_reason="reason",
            probability_score=0.6,
            risk_score=0.3,
            branch_status="generated",
            branch_summary={},
            created_at=self.now,
        )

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
            patch.object(projects_route, "get_project", return_value=project),
            patch.object(projects_route, "SimulationService") as simulation_service_cls,
            patch.object(projects_route, "SimulationGraphService") as simulation_graph_service_cls,
            patch.object(projects_route, "asyncio", _mock_asyncio),
            patch.object(projects_route, "BranchService") as branch_service_cls,
            patch.object(projects_route, "ReportService") as report_service_cls,
        ):
            simulation_service = simulation_service_cls.return_value
            simulation_service.run.side_effect = lambda **kwargs: (
                kwargs["event_callback"]({"type": "round_started", "round_no": 1}) if kwargs.get("event_callback") else None
            ) or {"run_id": self.run_id, "status": "success", "current_round": 2, "total_events": 1}
            simulation_service.get_run_detail.return_value = {"run": run, "states": [state], "events": [event]}
            simulation_service.get_rounds.return_value = {"run": run, "rounds": [{"round_no": 1, "state": state, "events": [event]}]}
            simulation_service.get_round_detail.return_value = {"run": run, "round": {"round_no": 1, "state": state, "events": [event]}}
            simulation_service.get_agent_interactions.return_value = {
                "run_id": self.run_id,
                "interaction_matrix": [],
                "influence_edges": [],
                "agent_compare": [],
            }
            simulation_graph_service_cls.return_value.get_run_graph.return_value = graph
            simulation_graph_service_cls.return_value.get_round_graph.return_value = graph
            branch_service = branch_service_cls.return_value
            branch_service.create_intervention.return_value = {"intervention_id": self.intervention_id, "status": "created"}
            branch_service.list_interventions.return_value = [intervention]
            branch_service.apply_intervention.return_value = {"branch_id": self.branch_id, "run_id": self.run_id, "status": "success"}
            branch_service.list_branches.return_value = [branch]
            report = SimpleNamespace(
                id=self.report_id,
                project_id=self.project_id,
                run_id=self.run_id,
                branch_id=None,
                report_type="summary",
                title="Report 1",
                status="ready",
                report_json={"executive_summary": {"headline": "headline"}},
                markdown_content="# report",
                created_at=self.now,
                updated_at=self.now,
            )
            report_service_cls.return_value.create.return_value = {"report_id": self.report_id, "status": "ready"}
            report_service_cls.return_value.list.return_value = [report]
            report_service_cls.return_value.get.return_value = report
            report_service_cls.return_value.render_pdf.return_value = b"%PDF-1.4\n"
            report_service_cls.return_value.chat.return_value = {
                "answer": "report answer",
                "citations": [{"round_no": 1, "event_code": "sim_test_01"}],
                "source_method": "rule_report_chat",
            }

            sim_create_resp = self.client.post(f"/api/v1/projects/{self.project_id}/simulations", json={"run_name": "r1", "max_rounds": 2})
            sim_detail_resp = self.client.get(f"/api/v1/projects/{self.project_id}/simulations/{self.run_id}")
            sim_rounds_resp = self.client.get(f"/api/v1/projects/{self.project_id}/simulations/{self.run_id}/rounds")
            sim_round_resp = self.client.get(f"/api/v1/projects/{self.project_id}/simulations/{self.run_id}/rounds/1")
            sim_interactions_resp = self.client.get(f"/api/v1/projects/{self.project_id}/simulations/{self.run_id}/agent-interactions")
            sim_stream_resp = self.client.post(f"/api/v1/projects/{self.project_id}/simulations/stream", json={"run_name": "sse", "max_rounds": 1})
            sim_graph_resp = self.client.get(f"/api/v1/projects/{self.project_id}/simulations/{self.run_id}/graph")
            sim_round_graph_resp = self.client.get(f"/api/v1/projects/{self.project_id}/simulations/{self.run_id}/graph/rounds/1")
            intervention_create_resp = self.client.post(
                f"/api/v1/projects/{self.project_id}/interventions",
                json={"run_id": str(self.run_id), "intervention_type": "manual_adjustment", "title": "I1", "raw_input": "change"},
            )
            interventions_resp = self.client.get(f"/api/v1/projects/{self.project_id}/interventions")
            intervention_apply_resp = self.client.post(
                f"/api/v1/projects/{self.project_id}/interventions/{self.intervention_id}/apply",
                json={"new_run_name": "rerun", "max_rounds": 2},
            )
            branches_resp = self.client.get(f"/api/v1/projects/{self.project_id}/branches")
            report_create_resp = self.client.post(f"/api/v1/projects/{self.project_id}/reports", json={"run_id": str(self.run_id)})
            reports_resp = self.client.get(f"/api/v1/projects/{self.project_id}/reports")
            report_detail_resp = self.client.get(f"/api/v1/projects/{self.project_id}/reports/{self.report_id}")
            report_download_md_resp = self.client.get(f"/api/v1/projects/{self.project_id}/reports/{self.report_id}/download")
            report_download_json_resp = self.client.get(f"/api/v1/projects/{self.project_id}/reports/{self.report_id}/download?format=json")
            report_download_pdf_resp = self.client.get(f"/api/v1/projects/{self.project_id}/reports/{self.report_id}/download?format=pdf")
            report_chat_resp = self.client.post(
                f"/api/v1/projects/{self.project_id}/reports/{self.report_id}/chat",
                json={"message": "请总结"},
            )

        for resp in (
            sim_create_resp, sim_detail_resp, sim_rounds_resp, sim_round_resp, sim_interactions_resp, sim_stream_resp,
            sim_graph_resp, sim_round_graph_resp, intervention_create_resp, interventions_resp,
            intervention_apply_resp, branches_resp, report_create_resp, reports_resp, report_detail_resp,
            report_download_md_resp, report_download_json_resp, report_download_pdf_resp, report_chat_resp
        ):
            self.assertEqual(resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
