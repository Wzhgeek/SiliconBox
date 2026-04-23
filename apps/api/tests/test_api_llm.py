from __future__ import annotations

import unittest
import uuid
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class LLMControlPlaneApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_list_providers_endpoint(self) -> None:
        provider_id = uuid.uuid4()
        with patch("app.api.routes.llm.LLMRegistryService.list_providers") as list_providers:
            list_providers.return_value = [
                type(
                    "Provider",
                    (),
                    {
                        "id": provider_id,
                        "provider_code": "volc",
                        "display_name": "Volcano",
                        "provider_kind": "openai_compatible",
                        "base_url": "https://example.com/v1",
                        "api_key": "secret-token",
                        "enabled": True,
                        "config_json": {},
                        "created_at": "2026-03-26T00:00:00Z",
                        "updated_at": "2026-03-26T00:00:00Z",
                    },
                )()
            ]
            response = self.client.get("/api/v1/llm/providers")
        self.assertEqual(response.status_code, 200)
        payload = response.json()["data"][0]
        self.assertEqual(payload["provider_code"], "volc")
        self.assertTrue(payload["api_key_masked"].startswith("secr"))

    def test_resolve_endpoint(self) -> None:
        resolved = type(
            "Resolved",
            (),
            {
                "source": "database_policy",
                "action_type": "route",
                "provider_name": "fast",
                "provider_kind": "openai_compatible",
                "transport_kind": "openai_compatible",
                "endpoint_type": "chat_completions",
                "base_url": "https://ark.example.com/v3",
                "api_key": "x",
                "model_code": "ep-fast",
                "policy": type(
                    "Policy",
                    (),
                    {
                        "policy_code": "fast-simulation",
                        "task_type": "simulation_decision",
                        "mode": "fast",
                        "project_id": None,
                        "priority": 10,
                    },
                )(),
                "candidates": [
                    type(
                        "Candidate",
                        (),
                        {
                            "provider_name": "fast",
                            "provider_kind": "openai_compatible",
                            "transport_kind": "openai_compatible",
                            "endpoint_type": "chat_completions",
                            "model_code": "ep-fast",
                            "source": "database_policy",
                            "order_no": 1,
                            "policy_code": "fast-simulation",
                            "candidate_id": None,
                            "timeout_seconds": 18,
                            "max_retries": 1,
                            "api_key": "x",
                        },
                    )()
                ],
                "timeout_seconds": 18,
                "max_retries": 1,
            },
        )()
        with patch("app.api.routes.llm.LLMRegistryService.resolve_route", return_value=resolved):
            response = self.client.get("/api/v1/llm/resolve?task_type=simulation_decision&mode=fast")
        self.assertEqual(response.status_code, 200)
        payload = response.json()["data"]
        self.assertEqual(payload["source"], "database_policy")
        self.assertEqual(payload["provider"]["provider_code"], "fast")
        self.assertEqual(payload["model"]["model_code"], "ep-fast")


if __name__ == "__main__":
    unittest.main()
