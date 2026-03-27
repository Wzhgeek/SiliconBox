from __future__ import annotations

import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.routes import scenarios as scenarios_route
from app.db.session import get_db
from app.main import create_app


class ScenarioApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.dependency_overrides[get_db] = lambda: SimpleNamespace()
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.app.dependency_overrides.clear()

    def test_scenario_crud_endpoints(self) -> None:
        scenario_id = uuid.uuid4()
        scenario = SimpleNamespace(
            id=scenario_id,
            scenario_type="organization_conflict",
            display_name="组织冲突",
            description="用于组织内部博弈推演",
            enabled=True,
            version_no=1,
            config_json={"initial_metrics": {"tension_level": 0.2}, "role_templates": []},
            published_at=None,
            created_at="2026-03-26T00:00:00Z",
            updated_at="2026-03-26T00:00:00Z",
        )
        updated = SimpleNamespace(**{**scenario.__dict__, "display_name": "组织冲突 v2"})

        with patch.object(scenarios_route, "ScenarioRegistryService") as service_cls:
            service = service_cls.return_value
            service.list.return_value = [scenario]
            service.create.return_value = scenario
            service.get.return_value = scenario
            service.update.return_value = updated
            service.validate.return_value = {
                "valid": True,
                "scenario_id": scenario_id,
                "scenario_type": "organization_conflict",
                "version_no": 2,
                "field_errors": [],
            }
            service.publish.return_value = SimpleNamespace(
                id=scenario_id,
                scenario_type="organization_conflict",
                version_no=2,
                published_at="2026-03-26T01:00:00Z",
            )

            list_resp = self.client.get("/api/v1/scenarios")
            create_resp = self.client.post(
                "/api/v1/scenarios",
                json={
                    "scenario_type": "organization_conflict",
                    "display_name": "组织冲突",
                    "description": "用于组织内部博弈推演",
                    "enabled": True,
                    "config_json": {"role_templates": []},
                },
            )
            get_resp = self.client.get(f"/api/v1/scenarios/{scenario_id}")
            update_resp = self.client.patch(
                f"/api/v1/scenarios/{scenario_id}",
                json={"display_name": "组织冲突 v2"},
            )
            validate_resp = self.client.get(f"/api/v1/scenarios/{scenario_id}/validate")
            publish_resp = self.client.post(f"/api/v1/scenarios/{scenario_id}/publish")
            delete_resp = self.client.delete(f"/api/v1/scenarios/{scenario_id}")

        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(create_resp.status_code, 200)
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(update_resp.status_code, 200)
        self.assertEqual(validate_resp.status_code, 200)
        self.assertEqual(publish_resp.status_code, 200)
        self.assertEqual(delete_resp.status_code, 200)
        self.assertEqual(list_resp.json()["data"][0]["scenario_type"], "organization_conflict")
        self.assertEqual(update_resp.json()["data"]["display_name"], "组织冲突 v2")
        self.assertEqual(validate_resp.json()["data"]["valid"], True)
        self.assertEqual(publish_resp.json()["data"]["version_no"], 2)
        self.assertEqual(delete_resp.json()["data"]["status"], "deleted")

    def test_scenario_subresource_endpoints(self) -> None:
        scenario_id = uuid.uuid4()
        role_id = uuid.uuid4()
        rule_id = uuid.uuid4()
        interaction_id = uuid.uuid4()
        graph_policy_id = uuid.uuid4()
        report_template_id = uuid.uuid4()

        role = SimpleNamespace(
            id=role_id,
            scenario_id=scenario_id,
            role_type="mediator",
            display_name="协调者",
            entity_match_rules={"entity_type": "person"},
            config_json={"goals": ["stabilize_group"]},
            created_at="2026-03-26T00:00:00Z",
            updated_at="2026-03-26T00:00:00Z",
        )
        rule = SimpleNamespace(
            id=rule_id,
            scenario_id=scenario_id,
            config_json={"rule_flags": {"allow_public_response": True}},
            created_at="2026-03-26T00:00:00Z",
            updated_at="2026-03-26T00:00:00Z",
        )
        interaction = SimpleNamespace(
            id=interaction_id,
            scenario_id=scenario_id,
            template_code="default",
            display_name="默认互动模板",
            config_json={"public_session_type": "townhall"},
            created_at="2026-03-26T00:00:00Z",
            updated_at="2026-03-26T00:00:00Z",
        )
        graph_policy = SimpleNamespace(
            id=graph_policy_id,
            scenario_id=scenario_id,
            policy_code="default",
            display_name="默认图谱策略",
            config_json={"relation_mapping": {"announce": "amplifies"}},
            created_at="2026-03-26T00:00:00Z",
            updated_at="2026-03-26T00:00:00Z",
        )
        report_template = SimpleNamespace(
            id=report_template_id,
            scenario_id=scenario_id,
            template_code="default",
            display_name="默认报告模板",
            config_json={"title_template": "{project_name} - 社会协同报告"},
            created_at="2026-03-26T00:00:00Z",
            updated_at="2026-03-26T00:00:00Z",
        )

        with patch.object(scenarios_route, "ScenarioRegistryService") as service_cls:
            service = service_cls.return_value
            service.list_role_templates.return_value = [role]
            service.create_role_template.return_value = role
            service.update_role_template.return_value = role
            service.list_rule_configs.return_value = [rule]
            service.create_rule_config.return_value = rule
            service.update_rule_config.return_value = rule
            service.list_interaction_templates.return_value = [interaction]
            service.create_interaction_template.return_value = interaction
            service.update_interaction_template.return_value = interaction
            service.list_graph_policies.return_value = [graph_policy]
            service.create_graph_policy.return_value = graph_policy
            service.update_graph_policy.return_value = graph_policy
            service.list_report_templates.return_value = [report_template]
            service.create_report_template.return_value = report_template
            service.update_report_template.return_value = report_template

            role_list_resp = self.client.get(f"/api/v1/scenarios/{scenario_id}/roles")
            role_create_resp = self.client.post(
                f"/api/v1/scenarios/{scenario_id}/roles",
                json={"role_type": "mediator", "display_name": "协调者", "entity_match_rules": {}, "config_json": {}},
            )
            role_update_resp = self.client.patch(
                f"/api/v1/scenarios/{scenario_id}/roles/{role_id}",
                json={"display_name": "协调者"},
            )
            role_delete_resp = self.client.delete(f"/api/v1/scenarios/{scenario_id}/roles/{role_id}")

            rule_list_resp = self.client.get(f"/api/v1/scenarios/{scenario_id}/rules")
            rule_create_resp = self.client.post(f"/api/v1/scenarios/{scenario_id}/rules", json={"config_json": {}})
            rule_update_resp = self.client.patch(
                f"/api/v1/scenarios/{scenario_id}/rules/{rule_id}",
                json={"config_json": {"rule_flags": {"allow_public_response": True}}},
            )
            rule_delete_resp = self.client.delete(f"/api/v1/scenarios/{scenario_id}/rules/{rule_id}")

            interaction_list_resp = self.client.get(f"/api/v1/scenarios/{scenario_id}/interactions")
            interaction_create_resp = self.client.post(
                f"/api/v1/scenarios/{scenario_id}/interactions",
                json={"template_code": "default", "display_name": "默认互动模板", "config_json": {}},
            )
            interaction_update_resp = self.client.patch(
                f"/api/v1/scenarios/{scenario_id}/interactions/{interaction_id}",
                json={"display_name": "默认互动模板"},
            )
            interaction_delete_resp = self.client.delete(f"/api/v1/scenarios/{scenario_id}/interactions/{interaction_id}")

            graph_list_resp = self.client.get(f"/api/v1/scenarios/{scenario_id}/graph-policies")
            graph_create_resp = self.client.post(
                f"/api/v1/scenarios/{scenario_id}/graph-policies",
                json={"policy_code": "default", "display_name": "默认图谱策略", "config_json": {}},
            )
            graph_update_resp = self.client.patch(
                f"/api/v1/scenarios/{scenario_id}/graph-policies/{graph_policy_id}",
                json={"display_name": "默认图谱策略"},
            )
            graph_delete_resp = self.client.delete(f"/api/v1/scenarios/{scenario_id}/graph-policies/{graph_policy_id}")

            report_list_resp = self.client.get(f"/api/v1/scenarios/{scenario_id}/report-templates")
            report_create_resp = self.client.post(
                f"/api/v1/scenarios/{scenario_id}/report-templates",
                json={"template_code": "default", "display_name": "默认报告模板", "config_json": {}},
            )
            report_update_resp = self.client.patch(
                f"/api/v1/scenarios/{scenario_id}/report-templates/{report_template_id}",
                json={"display_name": "默认报告模板"},
            )
            report_delete_resp = self.client.delete(f"/api/v1/scenarios/{scenario_id}/report-templates/{report_template_id}")

        for response in (
            role_list_resp,
            role_create_resp,
            role_update_resp,
            role_delete_resp,
            rule_list_resp,
            rule_create_resp,
            rule_update_resp,
            rule_delete_resp,
            interaction_list_resp,
            interaction_create_resp,
            interaction_update_resp,
            interaction_delete_resp,
            graph_list_resp,
            graph_create_resp,
            graph_update_resp,
            graph_delete_resp,
            report_list_resp,
            report_create_resp,
            report_update_resp,
            report_delete_resp,
        ):
            self.assertEqual(response.status_code, 200)

        self.assertEqual(role_list_resp.json()["data"][0]["role_type"], "mediator")
        self.assertEqual(rule_list_resp.json()["data"][0]["config_json"]["rule_flags"]["allow_public_response"], True)
        self.assertEqual(interaction_list_resp.json()["data"][0]["template_code"], "default")
        self.assertEqual(graph_list_resp.json()["data"][0]["policy_code"], "default")
        self.assertEqual(report_list_resp.json()["data"][0]["template_code"], "default")
