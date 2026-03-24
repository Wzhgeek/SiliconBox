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


if __name__ == "__main__":
    unittest.main()
