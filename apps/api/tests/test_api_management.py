from __future__ import annotations

import tempfile
import unittest
import uuid
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.routes import projects as projects_route
from app.db.session import get_db
from app.main import create_app
from app.services.report_service import ReportService
from app.services.document_parse_service import DocumentParseResult


class ManagementApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.dependency_overrides[get_db] = lambda: SimpleNamespace()
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.app.dependency_overrides.clear()

    def test_project_update_and_delete_endpoints(self) -> None:
        project_id = uuid.uuid4()
        project = SimpleNamespace(
            id=project_id,
            code="demo-project",
            name="Old Name",
            scenario_type="case_reasoning",
            status="draft",
            description="old",
            demo_dataset_code=None,
            created_at="2026-03-24T00:00:00Z",
            updated_at="2026-03-24T00:00:00Z",
        )
        updated_project = SimpleNamespace(**{**project.__dict__, "name": "New Name"})

        with (
            patch.object(projects_route, "get_project", return_value=project),
            patch.object(projects_route, "update_project", return_value=updated_project),
            patch.object(projects_route, "delete_project") as delete_project_mock,
            patch.object(projects_route, "neo4j_clear_project_graph") as clear_graph_mock,
        ):
            patch_resp = self.client.patch(f"/api/v1/projects/{project_id}", json={"name": "New Name"})
            delete_resp = self.client.delete(f"/api/v1/projects/{project_id}")

        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(delete_resp.status_code, 200)
        self.assertEqual(patch_resp.json()["data"]["name"], "New Name")
        clear_graph_mock.assert_called_once()
        delete_project_mock.assert_called_once()

    def test_project_dashboard_and_agent_detail_endpoints(self) -> None:
        project_id = uuid.uuid4()
        agent_id = uuid.uuid4()
        project = SimpleNamespace(
            id=project_id,
            code="demo-project",
            name="Demo",
            scenario_type="case_reasoning",
            status="draft",
            description="demo",
            demo_dataset_code=None,
            created_at="2026-03-24T00:00:00Z",
            updated_at="2026-03-24T00:00:00Z",
        )
        agent = SimpleNamespace(
            id=agent_id,
            project_id=project_id,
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
            init_source="template",
            created_at="2026-03-24T00:00:00Z",
            updated_at="2026-03-24T00:00:00Z",
        )
        with (
            patch.object(projects_route, "get_project", return_value=project),
            patch.object(projects_route, "project_summary_counts", return_value={"document_count": 1, "job_count": 1, "entity_count": 2, "relationship_count": 1, "agent_count": 1, "simulation_run_count": 1, "branch_count": 0, "intervention_count": 0}),
            patch.object(projects_route, "SimulationService") as simulation_service_cls,
        ):
            service = simulation_service_cls.return_value
            service.get_project_dashboard.return_value = {
                "counts": {"document_count": 1, "job_count": 1},
                "graph_stats": {"node_count": 2, "edge_count": 1},
                "latest_run": {"run_name": "r1"},
                "latest_round_summary": {"round_no": 1, "narrative_summary": "summary"},
                "latest_report": {"title": "report", "summary": {"headline": "h1"}},
                "scenario_template": {"code": "case_reasoning_core_v1"},
            }
            service.get_agent_detail.return_value = {
                "agent": agent,
                "entity_name": "调查者甲",
                "latest_state": {"selected_action": "collect"},
                "memory_view": {"current_beliefs": []},
                "beliefs_view": {"traits": []},
                "trajectory": [{"round_no": 1, "selected_action": "collect", "last_actions": ["collect"]}],
            }
            service.get_agent_memory.return_value = {
                "agent_id": agent_id,
                "entity_name": "调查者甲",
                "memory_view": {"current_beliefs": []},
                "beliefs_view": {"traits": []},
                "latest_state": {"selected_action": "collect"},
            }
            service.get_agent_sessions.return_value = {
                "agent_id": agent_id,
                "entity_name": "调查者甲",
                "rounds": [
                    {
                        "round_no": 1,
                        "session_key": f"agent-{agent_id}",
                        "observation_summary": {"visible_event_count": 1},
                        "belief_updates": {"beliefs": ["b1"]},
                        "candidate_actions": [{"action_type": "collect"}],
                        "final_decision": {"selected_action_type": "collect"},
                        "reflection_notes": ["selected:collect"],
                        "llm_raw_plan": {"provider": "openai_compatible"},
                        "llm_raw_reflection": {"provider": "openai_compatible"},
                    }
                ],
            }
            dashboard_resp = self.client.get(f"/api/v1/projects/{project_id}/dashboard")
            agent_resp = self.client.get(f"/api/v1/projects/{project_id}/agents/{agent_id}")
            memory_resp = self.client.get(f"/api/v1/projects/{project_id}/agents/{agent_id}/memory")
            sessions_resp = self.client.get(f"/api/v1/projects/{project_id}/agents/{agent_id}/sessions")

        self.assertEqual(dashboard_resp.status_code, 200)
        self.assertEqual(agent_resp.status_code, 200)
        self.assertEqual(memory_resp.status_code, 200)
        self.assertEqual(sessions_resp.status_code, 200)
        self.assertEqual(dashboard_resp.json()["data"]["latest_round_summary"]["round_no"], 1)
        self.assertEqual(dashboard_resp.json()["data"]["latest_report_summary"]["title"], "report")
        self.assertEqual(agent_resp.json()["data"]["entity_name"], "调查者甲")
        self.assertEqual(sessions_resp.json()["data"]["rounds"][0]["final_decision"]["selected_action_type"], "collect")

    def test_report_endpoints(self) -> None:
        project_id = uuid.uuid4()
        run_id = uuid.uuid4()
        report_id = uuid.uuid4()
        report = SimpleNamespace(
            id=report_id,
            project_id=project_id,
            run_id=run_id,
            branch_id=None,
            report_type="summary",
            title="报告A",
            status="ready",
            report_json={"executive_summary": {"headline": "headline"}},
            markdown_content="# report",
            created_at="2026-03-24T00:00:00Z",
            updated_at="2026-03-24T00:00:00Z",
        )
        with patch.object(projects_route, "ReportService") as report_service_cls:
            service = report_service_cls.return_value
            service.create.return_value = {"report_id": report_id, "status": "ready"}
            service.list.return_value = [report]
            service.get.return_value = report
            service.chat.return_value = {
                "answer": "这是基于报告的回答。",
                "citations": [{"round_no": 1, "event_code": "sim_01"}],
                "source_method": "rule_report_chat",
            }
            create_resp = self.client.post(f"/api/v1/projects/{project_id}/reports", json={"run_id": str(run_id)})
            list_resp = self.client.get(f"/api/v1/projects/{project_id}/reports")
            detail_resp = self.client.get(f"/api/v1/projects/{project_id}/reports/{report_id}")
            download_md_resp = self.client.get(f"/api/v1/projects/{project_id}/reports/{report_id}/download")
            download_json_resp = self.client.get(f"/api/v1/projects/{project_id}/reports/{report_id}/download?format=json")
            chat_resp = self.client.post(
                f"/api/v1/projects/{project_id}/reports/{report_id}/chat",
                json={"message": "总结一下"},
            )

        self.assertEqual(create_resp.status_code, 200)
        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(download_md_resp.status_code, 200)
        self.assertEqual(download_json_resp.status_code, 200)
        self.assertEqual(chat_resp.status_code, 200)
        self.assertIn("attachment;", download_md_resp.headers.get("content-disposition", ""))
        self.assertEqual(chat_resp.json()["data"]["source_method"], "rule_report_chat")

    def test_report_create_returns_503_when_llm_required_builder_fails(self) -> None:
        project_id = uuid.uuid4()
        run_id = uuid.uuid4()
        with patch.object(projects_route, "ReportService") as report_service_cls:
            service = report_service_cls.return_value
            service.create.side_effect = RuntimeError("report_section_llm_failed[executive]: APITimeoutError: timeout")
            response = self.client.post(f"/api/v1/projects/{project_id}/reports", json={"run_id": str(run_id)})

        self.assertEqual(response.status_code, 503)
        self.assertIn("report_section_llm_failed", response.json()["detail"])

    def test_report_pdf_renderer_outputs_valid_pdf_bytes(self) -> None:
        service = ReportService(SimpleNamespace())
        pdf_bytes = service.render_pdf(
            {"presentation": {"report_heading": "# 测试报告"}},
            "## 执行摘要\n这是中文 PDF 导出测试。\n",
        )

        self.assertTrue(pdf_bytes.startswith(b"%PDF-"))
        self.assertGreater(len(pdf_bytes), 500)

    def test_document_download_and_preview_endpoints(self) -> None:
        project_id = uuid.uuid4()
        document_id = uuid.uuid4()
        with tempfile.NamedTemporaryFile("w+", suffix=".md", delete=False, encoding="utf-8") as handle:
            handle.write("# hello\npreview body")
            file_path = Path(handle.name)

        document = SimpleNamespace(
            id=document_id,
            project_id=project_id,
            name="demo.md",
            source_type="upload",
            file_type="md",
            storage_path=str(file_path),
            content_text="# hello\npreview body",
            parse_status="success",
            parse_error=None,
            meta_json={"original_filename": "demo.md"},
        )

        try:
            with patch.object(projects_route, "get_document", return_value=document):
                download_resp = self.client.get(f"/api/v1/projects/{project_id}/documents/{document_id}/download")
                preview_resp = self.client.get(f"/api/v1/projects/{project_id}/documents/{document_id}/preview")
        finally:
            file_path.unlink(missing_ok=True)

        self.assertEqual(download_resp.status_code, 200)
        self.assertIn("attachment;", download_resp.headers.get("content-disposition", ""))
        self.assertEqual(preview_resp.status_code, 200)
        self.assertIn("preview body", preview_resp.text)

    def test_upload_document_parses_pdf_to_markdown(self) -> None:
        project_id = uuid.uuid4()
        project = SimpleNamespace(id=project_id, code="demo-project")
        document_id = uuid.uuid4()
        document = SimpleNamespace(id=document_id, parse_status="success", parse_error=None)
        parse_result = DocumentParseResult(
            content_text="# parsed markdown",
            parse_status="success",
            parser="docling",
            parse_error=None,
        )
        with tempfile.TemporaryDirectory() as tmp_dir:
            with (
                patch.object(projects_route, "get_project", return_value=project),
                patch.object(projects_route, "_project_storage_dir", return_value=Path(tmp_dir)),
                patch.object(projects_route, "create_document", return_value=document) as create_document_mock,
                patch.object(projects_route, "create_job"),
                patch.object(projects_route, "DocumentParseService") as parser_cls,
            ):
                parser_cls.return_value.parse_file.return_value = parse_result
                response = self.client.post(
                    f"/api/v1/projects/{project_id}/documents",
                    files={"file": ("demo.pdf", b"%PDF-1.4", "application/pdf")},
                )

        self.assertEqual(response.status_code, 200)
        parser_cls.return_value.parse_file.assert_called_once()
        self.assertEqual(create_document_mock.call_args.kwargs["parse_status"], "success")
        self.assertEqual(create_document_mock.call_args.kwargs["content_text"], "# parsed markdown")
        self.assertEqual(create_document_mock.call_args.kwargs["file_type"], "pdf")

    def test_upload_document_rejects_unsupported_extension(self) -> None:
        project_id = uuid.uuid4()
        project = SimpleNamespace(id=project_id, code="demo-project")
        with tempfile.TemporaryDirectory() as tmp_dir:
            with (
                patch.object(projects_route, "get_project", return_value=project),
                patch.object(projects_route, "_project_storage_dir", return_value=Path(tmp_dir)),
            ):
                response = self.client.post(
                    f"/api/v1/projects/{project_id}/documents",
                    files={"file": ("payload.exe", b"binary", "application/octet-stream")},
                )

        self.assertEqual(response.status_code, 400)
        self.assertIn("unsupported file type", response.json().get("detail", ""))

    def test_agent_crud_endpoints(self) -> None:
        project_id = uuid.uuid4()
        agent_id = uuid.uuid4()
        project = SimpleNamespace(id=project_id)
        agent = SimpleNamespace(
            id=agent_id,
            project_id=project_id,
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
            created_at="2026-03-24T00:00:00Z",
            updated_at="2026-03-24T00:00:00Z",
        )

        with (
            patch.object(projects_route, "get_project", return_value=project),
            patch.object(projects_route, "create_agent", return_value=agent),
            patch.object(projects_route, "get_agent", return_value=agent),
            patch.object(projects_route, "update_agent", return_value=agent),
            patch.object(projects_route, "delete_agent") as delete_agent_mock,
        ):
            create_resp = self.client.post(
                f"/api/v1/projects/{project_id}/agents",
                json={"entity_id": str(agent.entity_id), "role_type": "investigator"},
            )
            update_resp = self.client.patch(
                f"/api/v1/projects/{project_id}/agents/{agent_id}",
                json={"status": "paused"},
            )
            delete_resp = self.client.delete(f"/api/v1/projects/{project_id}/agents/{agent_id}")

        self.assertEqual(create_resp.status_code, 200)
        self.assertEqual(update_resp.status_code, 200)
        self.assertEqual(delete_resp.status_code, 200)
        delete_agent_mock.assert_called_once()

    def test_graph_management_endpoints(self) -> None:
        project_id = uuid.uuid4()
        graph = {
            "nodes": [{"id": "n1", "label": "Node 1", "type": "person", "attrs": {"source_type": "manual"}}],
            "edges": [{"id": "e1", "source": "n1", "target": "n1", "type": "self", "weight": 1.0, "attrs": {"source_type": "manual"}}],
            "stats": {"node_count": 1, "edge_count": 1},
            "metadata": {"storage": "neo4j"},
        }
        with patch.object(projects_route, "GraphService") as graph_service_cls:
            graph_service = graph_service_cls.return_value
            graph_service.get_graph.return_value = graph
            graph_service.sync_project_graph.return_value = graph
            graph_service.create_node.return_value = graph["nodes"][0]
            graph_service.update_node.return_value = graph["nodes"][0]
            graph_service.create_edge.return_value = graph["edges"][0]
            graph_service.update_edge.return_value = graph["edges"][0]

            get_resp = self.client.get(f"/api/v1/projects/{project_id}/graph")
            sync_resp = self.client.post(f"/api/v1/projects/{project_id}/graph/sync")
            create_node_resp = self.client.post(f"/api/v1/projects/{project_id}/graph/nodes", json={"label": "Node 1", "type": "person"})
            update_node_resp = self.client.patch(f"/api/v1/projects/{project_id}/graph/nodes/n1", json={"label": "Node 1"})
            create_edge_resp = self.client.post(
                f"/api/v1/projects/{project_id}/graph/edges",
                json={"source": "n1", "target": "n1", "type": "self"},
            )
            update_edge_resp = self.client.patch(f"/api/v1/projects/{project_id}/graph/edges/e1", json={"weight": 2.0})
            delete_node_resp = self.client.delete(f"/api/v1/projects/{project_id}/graph/nodes/n1")
            delete_edge_resp = self.client.delete(f"/api/v1/projects/{project_id}/graph/edges/e1")

        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(sync_resp.status_code, 200)
        self.assertEqual(create_node_resp.status_code, 200)
        self.assertEqual(update_node_resp.status_code, 200)
        self.assertEqual(create_edge_resp.status_code, 200)
        self.assertEqual(update_edge_resp.status_code, 200)
        self.assertEqual(delete_node_resp.status_code, 200)
        self.assertEqual(delete_edge_resp.status_code, 200)

    def test_promote_graph_node_to_agent_endpoint(self) -> None:
        project_id = uuid.uuid4()
        entity_id = uuid.uuid4()
        agent = SimpleNamespace(
            id=uuid.uuid4(),
            project_id=project_id,
            entity_id=entity_id,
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
            created_at="2026-03-24T00:00:00Z",
            updated_at="2026-03-24T00:00:00Z",
        )
        with patch.object(projects_route, "GraphService") as graph_service_cls:
            graph_service_cls.return_value.promote_node_to_agent.return_value = agent
            response = self.client.post(
                f"/api/v1/projects/{project_id}/graph/nodes/{entity_id}/promote-to-agent",
                json={"entity_id": str(entity_id), "role_type": "investigator"},
            )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["entity_id"], str(entity_id))


if __name__ == "__main__":
    unittest.main()
