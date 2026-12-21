"""API contract tests for the read-only Trust endpoint (no database/lifespan)."""

from __future__ import annotations

import uuid
from datetime import datetime
from datetime import timezone
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api.routes import trust as trust_route
from app.core.config import settings
from app.db.session import get_db
from app.main import create_app
from app.schemas.common import ApiResponse
from app.schemas.trust import TRUST_DISCLAIMER
from app.schemas.trust import TrustBranchItem
from app.schemas.trust import TrustCheckItem
from app.schemas.trust import TrustCompleteness
from app.schemas.trust import TrustModelCalls
from app.schemas.trust import TrustReportItem
from app.schemas.trust import TrustReproducibility
from app.schemas.trust import TrustRunInfo
from app.schemas.trust import TrustSnapshot
from app.schemas.trust import TrustWorldStateItem
from app.services.trust_service import TrustNotFoundError

PROJECT_ID = uuid.UUID("00000000-0000-4000-8000-000000000101")
RUN_ID = uuid.UUID("00000000-0000-4000-8000-000000000202")
OTHER_RUN_ID = uuid.UUID("00000000-0000-4000-8000-000000000303")
NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
URL = f"/api/v1/projects/{PROJECT_ID}/simulations/{RUN_ID}/trust"
MISSING_ID = uuid.UUID("ffffffff-ffff-4fff-8fff-ffffffffffff")

CHECK_CODES = [
    "config_recorded",
    "scenario_snapshot",
    "state_recorded",
    "timeline",
    "report_evidence",
    "model_attribution",
]

CHECK_LABELS = [
    "配置登记",
    "场景快照",
    "状态标识",
    "时间线",
    "报告证据",
    "模型归属",
]


def make_snapshot(project_id: uuid.UUID = PROJECT_ID, run_id: uuid.UUID = RUN_ID) -> TrustSnapshot:
    return TrustSnapshot(
        generated_at=NOW,
        project_id=project_id,
        run_id=run_id,
        run=TrustRunInfo(
            run_name="主世界线_v1",
            status="success",
            scenario_type="case_reasoning",
            current_round=2,
            max_rounds=2,
            stop_reason="completed",
            scenario_id=None,
            scenario_version_no=1,
            parent_run_id=None,
            based_on_branch_id=None,
        ),
        reproducibility=TrustReproducibility(
            config_fingerprint="a" * 64,
            scenario_snapshot_present=True,
            world_states=[
                TrustWorldStateItem(
                    id=uuid.UUID("00000000-0000-4000-8000-000000000011"),
                    round_no=1,
                    state_hash="hash-1",
                    is_checkpoint=True,
                )
            ],
            model_calls=TrustModelCalls(
                total=2,
                succeeded=1,
                fallback_used=1,
                providers=["anthropic", "openai"],
                models=["claude", "gpt-4.1"],
                total_tokens=100,
            ),
            input_document_count=3,
        ),
        reports=[
            TrustReportItem(
                id=uuid.UUID("00000000-0000-4000-8000-000000000031"),
                title="报告",
                status="complete",
                report_type="simple",
                citation_count=2,
                event_citations_mapped=1,
                has_generation_metrics=True,
            )
        ],
        branches=[
            TrustBranchItem(
                id=uuid.UUID("00000000-0000-4000-8000-000000000041"),
                branch_name="分支",
                probability_score=None,
                risk_score=0.6,
                has_evidence_reference=True,
            )
        ],
        event_count=1,
        timeline_event_ids=[uuid.UUID("00000000-0000-4000-8000-000000000021")],
        checks=[
            TrustCheckItem(
                code=code,
                label=label,
                status="pass",
                detail="已登记",
            )
            for code, label in zip(CHECK_CODES, CHECK_LABELS)
        ],
        gaps=[],
        completeness=TrustCompleteness(
            status="traced",
            passed=6,
            total=6,
            label="6 / 6 项可核对",
        ),
    )


@pytest.fixture()
def client(monkeypatch):
    # Keep tests independent of deployment auth configuration. The security
    # layer is expected to bypass API keys in the test environment.
    monkeypatch.setattr(settings, "app_env", "test", raising=False)
    app = create_app()
    app.dependency_overrides[get_db] = lambda: SimpleNamespace()

    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.clear()
        app.router.routes.clear()


def test_get_trust_returns_200_api_response_with_snapshot(client):
    snapshot = make_snapshot()

    with patch.object(trust_route, "TrustService") as service_class:
        service_class.return_value.get_trust_snapshot.return_value = snapshot

        response = client.get(URL)

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == 0
    assert body["message"] == "ok"
    data = body["data"]

    # Serialized shape must match the declared response model exactly.
    assert data == snapshot.model_dump(mode="json")
    assert data == ApiResponse(data=snapshot).model_dump(mode="json")["data"]

    assert data["schema_version"] == "1.0"
    assert data["generated_at"] == "2026-12-21T12:00:00Z"
    assert data["project_id"] == str(PROJECT_ID)
    assert data["run_id"] == str(RUN_ID)
    assert data["run"]["run_name"] == "主世界线_v1"
    assert data["reproducibility"]["config_fingerprint"] == "a" * 64
    assert data["reproducibility"]["scenario_snapshot_present"] is True
    assert data["reproducibility"]["input_document_count"] == 3
    assert data["reproducibility"]["input_document_scope"] == "project"
    assert data["reproducibility"]["model_calls"] == {
        "total": 2,
        "succeeded": 1,
        "fallback_used": 1,
        "providers": ["anthropic", "openai"],
        "models": ["claude", "gpt-4.1"],
        "total_tokens": 100,
    }
    assert data["reports"][0]["citation_count"] == 2
    assert data["reports"][0]["event_citations_mapped"] == 1
    assert data["reports"][0]["has_generation_metrics"] is True
    assert data["branches"][0]["has_evidence_reference"] is True
    assert data["branches"][0]["probability_score"] is None
    assert data["branches"][0]["risk_score"] == 0.6
    assert data["event_count"] == 1
    assert data["timeline_event_ids"] == ["00000000-0000-4000-8000-000000000021"]
    assert [check["code"] for check in data["checks"]] == CHECK_CODES
    assert all(check["status"] == "pass" for check in data["checks"])
    assert data["gaps"] == []
    assert data["completeness"] == {
        "status": "traced",
        "passed": 6,
        "total": 6,
        "label": "6 / 6 项可核对",
    }
    assert data["disclaimer"] == TRUST_DISCLAIMER
    assert data["disclaimer"] == "基于已登记记录，可回到证据、版本与运行记录逐项核对。"
    assert set(data) == {
        "schema_version",
        "generated_at",
        "project_id",
        "run_id",
        "run",
        "reproducibility",
        "reports",
        "branches",
        "event_count",
        "timeline_event_ids",
        "checks",
        "gaps",
        "completeness",
        "disclaimer",
    }
    assert "probability" not in data and "score" not in data and "confidence" not in data

    service_class.assert_called_once()
    service_class.return_value.get_trust_snapshot.assert_called_once_with(
        project_id=PROJECT_ID, run_id=RUN_ID
    )


def test_get_trust_response_parses_back_as_api_response_snapshot(client):
    snapshot = make_snapshot()
    with patch.object(trust_route, "TrustService") as service_class:
        service_class.return_value.get_trust_snapshot.return_value = snapshot
        response = client.get(URL)

    assert response.status_code == 200
    # Pydantic validates the serialized payload against ApiResponse[TrustSnapshot].
    from app.schemas.common import ApiResponse as ResponseModel

    parsed = ResponseModel[TrustSnapshot].model_validate(response.json())
    assert parsed.data == snapshot
    assert parsed.code == 0


def test_get_trust_returns_404_when_project_is_missing(client):
    with patch.object(trust_route, "TrustService") as service_class:
        service_class.return_value.get_trust_snapshot.side_effect = TrustNotFoundError(
            "project not found"
        )
        response = client.get(
            f"/api/v1/projects/{MISSING_ID}/simulations/{RUN_ID}/trust"
        )

    assert response.status_code == 404
    assert response.json() == {"detail": "project not found"}
    service_class.return_value.get_trust_snapshot.assert_called_once_with(
        project_id=MISSING_ID, run_id=RUN_ID
    )


def test_get_trust_returns_404_when_run_is_missing_or_belongs_to_another_project(client):
    with patch.object(trust_route, "TrustService") as service_class:
        service_class.return_value.get_trust_snapshot.side_effect = TrustNotFoundError(
            "simulation run not found"
        )
        response = client.get(URL)

    assert response.status_code == 404
    assert response.json() == {"detail": "simulation run not found"}
    service_class.return_value.get_trust_snapshot.assert_called_once_with(
        project_id=PROJECT_ID, run_id=RUN_ID
    )


def test_404_response_is_fastapi_default_error_shape_not_api_response(client):
    with patch.object(trust_route, "TrustService") as service_class:
        service_class.return_value.get_trust_snapshot.side_effect = TrustNotFoundError(
            "project not found"
        )
        response = client.get(f"/api/v1/projects/{MISSING_ID}/simulations/{RUN_ID}/trust")

    body = response.json()
    assert response.status_code == 404
    assert set(body) == {"detail"}
    assert "data" not in body


def test_unknown_other_run_id_is_forwarded_not_short_circuited(client):
    with patch.object(trust_route, "TrustService") as service_class:
        service_class.return_value.get_trust_snapshot.return_value = make_snapshot(
            project_id=PROJECT_ID, run_id=OTHER_RUN_ID
        )
        response = client.get(
            f"/api/v1/projects/{PROJECT_ID}/simulations/{OTHER_RUN_ID}/trust"
        )

    assert response.status_code == 200
    assert response.json()["data"]["run_id"] == str(OTHER_RUN_ID)
    service_class.return_value.get_trust_snapshot.assert_called_once_with(
        project_id=PROJECT_ID, run_id=OTHER_RUN_ID
    )


def test_non_uuid_project_or_run_id_is_rejected_before_service(client):
    with patch.object(trust_route, "TrustService") as service_class:
        bad_project = client.get(f"/api/v1/projects/not-a-uuid/simulations/{RUN_ID}/trust")
        bad_run = client.get(f"/api/v1/projects/{PROJECT_ID}/simulations/not-a-uuid/trust")

    assert bad_project.status_code == 422
    assert bad_run.status_code == 422
    service_class.assert_not_called()


def test_route_is_registered_under_api_v1_and_only_as_get(client):
    paths = {(route.path, frozenset(getattr(route, "methods", set()))) for route in client.app.routes}
    project_path = "/api/v1/projects/{project_id}/simulations/{run_id}/trust"
    matches = [methods for path, methods in paths if path == project_path]
    assert matches == [frozenset({"GET"})]
