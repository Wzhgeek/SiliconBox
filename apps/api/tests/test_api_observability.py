from __future__ import annotations

import unittest
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.api.routes import observability as observability_route
from app.db.session import get_db
from app.main import create_app


class ObservabilityApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self.app = create_app()
        self.app.dependency_overrides[get_db] = lambda: SimpleNamespace()
        self.client = TestClient(self.app)
        self.now = datetime.now(timezone.utc)

    def tearDown(self) -> None:
        self.app.dependency_overrides.clear()

    def test_observability_endpoints(self) -> None:
        trace_id = uuid.uuid4()
        run_id = uuid.uuid4()
        scenario_id = uuid.uuid4()
        trace = SimpleNamespace(
            id=trace_id,
            project_id=None,
            run_id=run_id,
            report_id=None,
            job_id=None,
            task_type="simulation_decision",
            mode="balanced",
            provider_code="volcengine",
            model_code="doubao-lite",
            source_method="real_llm",
            latency_ms=123,
            prompt_tokens=10,
            completion_tokens=20,
            total_tokens=30,
            cache_hit=False,
            fallback_used=False,
            status="ok",
            error_code=None,
            error_message=None,
            meta_json={},
            created_at=self.now,
        )
        metric = SimpleNamespace(
            run_id=run_id,
            decision_phase_ms=1,
            rule_phase_ms=2,
            interaction_phase_ms=3,
            event_phase_ms=4,
            graph_judge_phase_ms=5,
            state_update_phase_ms=6,
            report_build_ms=7,
            graph_update_source_counts={"rule_graph_judge": 1},
            fallback_counts={"plan": 0},
            created_at=self.now,
        )
        scenario_error = SimpleNamespace(
            id=uuid.uuid4(),
            scenario_id=scenario_id,
            scenario_type="organization_conflict",
            code="invalid_scenario_config",
            message="scenario config validation failed",
            field_errors=[{"field": "roles", "message": "required"}],
            created_at=self.now,
        )
        with patch.object(observability_route, "ObservabilityService") as service_cls:
            service = service_cls.return_value
            service.list_llm_calls.return_value = [trace]
            service.get_llm_call.return_value = trace
            service.get_simulation_metrics.return_value = metric
            service.list_scenario_errors.return_value = [scenario_error]

            list_resp = self.client.get("/api/v1/observability/llm-calls")
            detail_resp = self.client.get(f"/api/v1/observability/llm-calls/{trace_id}")
            metric_resp = self.client.get(f"/api/v1/observability/simulations/{run_id}/metrics")
            scenario_resp = self.client.get("/api/v1/observability/scenario-errors")

        self.assertEqual(list_resp.status_code, 200)
        self.assertEqual(detail_resp.status_code, 200)
        self.assertEqual(metric_resp.status_code, 200)
        self.assertEqual(scenario_resp.status_code, 200)


if __name__ == "__main__":
    unittest.main()
