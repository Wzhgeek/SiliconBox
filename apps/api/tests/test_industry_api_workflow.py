"""HB-01 end-to-end API acceptance against a disposable local PostgreSQL project.

Set SILICONBOX_RUN_DB_TESTS=1 with the normal local database configured. The
test inserts one uniquely coded project, exercises only that project, and
removes it in teardown. It skips when the opt-in is absent so unit-only test
runs never need infrastructure.
"""

from __future__ import annotations

import os
import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete

from app.db.session import SessionLocal
from app.main import create_app
from app.models.project import Project

pytestmark = pytest.mark.skipif(
    os.environ.get("SILICONBOX_RUN_DB_TESTS") != "1",
    reason="set SILICONBOX_RUN_DB_TESTS=1 to run against local PostgreSQL",
)


def _data(response):
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0, body
    return body["data"]


@pytest.fixture()
def client_and_pid():
    db = SessionLocal()
    pid = uuid.uuid4()
    project = Project(
        id=pid,
        code=f"IT-{pid.hex[:12].upper()}",
        name="HB-01 自动化验收（测试项目）",
        scenario_type="industrial_delivery",
        status="active",
        description="由 test_industry_api_workflow.py 创建并在结束时删除",
    )
    db.add(project)
    db.commit()
    try:
        # This test exercises the industry API against PostgreSQL without
        # requiring the separate graph database/broker. Plain TestClient (not
        # the context manager) skips application lifespan startup by design.
        client = TestClient(create_app())
        try:
            yield client, pid
        finally:
            client.close()
    finally:
        db.execute(delete(Project).where(Project.id == pid))
        db.commit()
        db.close()


def _freeze_hb01(client: TestClient, pid: uuid.UUID):
    base = f"/api/v1/projects/{pid}/industry"
    draft = _data(client.post(base + "/drafts", json={"template_code": "HB-01", "title": "HB-01 验收"}))
    fields = draft["field_state"]["fields"]
    paths = [item["path"] for item in fields if item["status"] in {"assumed", "uncertain", "conflict"}]
    assumptions = [{"statement": "验收口径：交付、缺口与成本按当前冻结规则核算。", "paths": paths}]
    draft = _data(client.patch(f"{base}/drafts/{draft['id']}", json={"revision": draft["revision"], "assumptions": assumptions}))
    frozen = _data(client.post(f"{base}/drafts/{draft['id']}/freeze", json={"revision": draft["revision"], "assumptions": assumptions}))
    return base, draft, frozen


def _compare(client: TestClient, base: str, frozen: dict, budget_fen: int, events: list[str], key: str | None = None):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post(
        base + "/comparisons",
        headers=headers,
        json={
            "snapshot_id": frozen["snapshot"]["id"],
            "source_state_id": frozen["state"]["id"],
            "conditions": {"budget_fen": budget_fen, "event_ids": events},
        },
    )


def _row(comparison: dict, code: str) -> dict:
    return next(item for item in comparison["result"]["options"] if item["code"] == code)


def test_hb01_workflow_keeps_history_and_blocks_ineligible_confirmation(client_and_pid):
    client, pid = client_and_pid
    base, draft, frozen = _freeze_hb01(client, pid)

    # Budget boundaries without any event; A remains visible when others exceed budget.
    expected = {890_000: "A", 900_000: "C", 1_910_000: "C", 1_920_000: "B"}
    for budget, recommendation in expected.items():
        data = _data(_compare(client, base, frozen, budget, []))
        assert data["recommended_code"] == recommendation

    # Main case: baseline -> event E05 -> revert to the same S0 rule state.
    g1 = _data(_compare(client, base, frozen, 2_000_000, []))
    assert g1["recommended_code"] == "B"
    assert [_row(g1, c)["delivery"] for c in "ABC"] == [960, 1200, 1140]
    # Display metrics survive the option-row serializer as well as the raw
    # compute result; otherwise the UI renders "—" for every incremental value.
    opts = {c: _row(g1, c) for c in "ABC"}
    assert (opts["B"]["incremental_quantity"], opts["B"]["incremental_unit"]) == (240, "片")
    assert opts["B"]["unit_price_yuan"] == 80
    assert opts["B"]["new_output"] == 840
    assert opts["B"]["fulfillment_rate"] == 1.0
    assert opts["C"]["incremental_quantity"] == 180
    assert opts["C"]["unit_price_yuan"] == 50
    sid = frozen["snapshot"]["id"]
    g2_response = client.post(base + "/comparisons", json={
        "snapshot_id": sid,
        "source_state_id": g1["state_id"],
        "conditions": {"budget_fen": 2_000_000, "event_ids": ["E05"]},
    })
    g2 = _data(g2_response)
    assert g2["conditions"]["state_label"] == "S1"
    assert g2["recommended_code"] == "C"
    assert [_row(g2, c)["delivery"] for c in "ABC"] == [960, 1080, 1140]
    g3 = _data(_compare(client, base, frozen, 2_000_000, [], key="hb01-revert-comparison"))

    assert len({g1["id"], g2["id"], g3["id"]}) == 3
    assert g3["conditions"]["state_label"] == "S0"
    # The event state does not overwrite the original result.
    assert [_row(g1, c)["delivery"] for c in "ABC"] == [960, 1200, 1140]
    assert g1["id"] != g2["id"] and g1["revision"] == 1
    replay = _data(_compare(client, base, frozen, 2_000_000, [], key="hb01-revert-comparison"))
    assert replay["id"] == g3["id"]

    # Strict budget: B/C are visible but ineligible and cannot be adopted.
    tight = _data(_compare(client, base, frozen, 890_000, ["E05"]))
    assert tight["recommended_code"] == "A"
    assert _row(tight, "B")["eligible"] is False
    assert _row(tight, "C")["eligible"] is False
    rejected = client.post(base + "/decisions", json={
        "comparison_id": tight["id"], "expected_revision": tight["revision"], "option_code": "B", "reason": "不应允许",
    })
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "option_ineligible"

    # A rules-first review is always available; an AI request must not claim a provider call.
    review = _data(client.post(f"{base}/comparisons/{g1['id']}/review", json={"mode": "ai"}))
    assert review["mode"] == "rules"
    assert review["usage"]["provider_called"] is False
    assert review["notice"] == "本次以规则复核意见交付。"
    assert len(review["proposals"]) == 4

    # Confirm C without duplicating decisions/actions on the same idempotency key.
    decision_payload = {
        "comparison_id": g2["id"], "expected_revision": g2["revision"], "option_code": "C", "reason": "优先缩减缺口并控制增量费用",
    }
    headers = {"Idempotency-Key": "hb01-decision-c"}
    decision = _data(client.post(base + "/decisions", headers=headers, json=decision_payload))
    replay_decision = _data(client.post(base + "/decisions", headers=headers, json=decision_payload))
    assert replay_decision["id"] == decision["id"]
    assert len(decision["actions"]) >= 3
    conflict = client.post(base + "/decisions", headers=headers, json={**decision_payload, "reason": "不同参数"})
    assert conflict.status_code == 409
    assert conflict.json()["detail"]["code"] == "idempotency_conflict"

    # Action progress is recorded with an audit trail.
    action = decision["actions"][0]
    updated_action = _data(client.patch(f"{base}/actions/{action['id']}", json={"status": "done", "owner": "计划负责人"}))
    assert updated_action["status"] == "done" and updated_action["owner"] == "计划负责人"

    # Report freezes a snapshot of the decision; later comparisons/changes do not rewrite it.
    report = _data(client.post(f"{base}/decisions/{decision['id']}/reports", json={}))
    assert "可交 1140" in report["content_markdown"] and "9,000.00" in report["content_markdown"]
    assert "可回到来源证据、计算口径与登记版本" in report["content_markdown"]
    later = _data(_compare(client, base, frozen, 1_920_000, []))
    assert later["recommended_code"] == "B"
    stored_report = client.get(f"{base}/reports/{report['id']}/download?format=markdown")
    assert stored_report.status_code == 200
    assert "可交 1140" in stored_report.text

    # Outcome records stay append-only and report actual-predicted variance.
    outcome = _data(client.post(f"{base}/decisions/{decision['id']}/outcomes", json={
        "actual_delivery": 1120, "actual_cost_fen": 900_000, "reason": "验收实际交付",
    }))
    assert outcome["predicted"]["delivery"] == 1140
    assert outcome["variance"]["delivery"] == -20
    assert outcome["variance"]["cost_fen"] == 0
    again = _data(client.post(f"{base}/decisions/{decision['id']}/outcomes", json={
        "actual_delivery": 1110, "actual_cost_fen": 900_000, "reason": "第二批实交",
    }))
    assert len(again["history"]) == 2 and again["variance"]["delivery"] == -30
    assert again["history"][0]["actual_delivery"] == 1120

    # A different project cannot read records by ID through this project's path.
    other_db = SessionLocal()
    other_pid = uuid.uuid4()
    try:
        other_db.add(Project(id=other_pid, code=f"IT-{other_pid.hex[:12].upper()}", name="other", scenario_type="industrial_delivery", status="draft"))
        other_db.commit()
        foreign = client.get(f"/api/v1/projects/{other_pid}/industry/comparisons/{g1['id']}")
        assert foreign.status_code == 404
    finally:
        other_db.execute(delete(Project).where(Project.id == other_pid))
        other_db.commit()
        other_db.close()

    overview = _data(client.get(base + "/overview"))
    assert len(overview["comparisons"]) >= 8
    assert len(overview["drafts"]) == 1 and overview["drafts"][0]["id"] == draft["id"]
    assert overview["capabilities"]["rules_engine"] is True
    assert any(item["action"].startswith("decision") for item in overview["audit"])


def test_hb01_five_source_documents_recover_the_frozen_drill(client_and_pid):
    """The published demo package must be usable through the real upload route.

    These files are self-contained synthetic planning materials, not customer
    records. Recovering the frozen HB-01 inputs here also verifies the source
    status and field-state contract consumed by the industrial workbench.
    """
    from pathlib import Path

    client, pid = client_and_pid
    demo_dir = Path(__file__).resolve().parents[3] / "docs" / "iterations" / "002-hb01-industry-delivery" / "demo"
    document_ids = []
    for path in sorted(demo_dir.iterdir()):
        if path.suffix.lower() not in {".csv", ".md"}:
            continue
        content_type = "text/csv" if path.suffix.lower() == ".csv" else "text/markdown"
        uploaded = _data(client.post(
            f"/api/v1/projects/{pid}/documents",
            data={"source_type": "upload", "name": path.name},
            files={"file": (path.name, path.read_bytes(), content_type)},
        ))
        assert uploaded["parse_status"] == "success"
        document_ids.append(uploaded["document_id"])
    assert len(document_ids) == 5

    base = f"/api/v1/projects/{pid}/industry"
    draft = _data(client.post(base + "/drafts", json={
        "template_code": "HB-01",
        "document_ids": document_ids,
        "title": "上传五份材料后恢复 HB-01",
    }))
    assert draft["document_ids"] == document_ids
    assert draft["field_state"]["document_count"] == 5
    assert all(item["status"] == "verified" for item in draft["field_state"]["fields"])
    # Source ids and displayed excerpts point to the uploaded source families.
    sources = {item["id"]: item for item in draft["sources"]}
    assert set(sources) == {"E01", "E02", "E03", "E04", "E05"}
    assert "ORD-002" in sources["E01"]["excerpt"] or "十堰装配厂" in sources["E01"]["excerpt"]
    assert "台账" not in sources["E02"]["source_ref"] and "02-可用资源.csv" in sources["E02"]["source_ref"]
    assert draft["data"]["orders"][0]["qty"] == 800

    frozen = _data(client.post(f"{base}/drafts/{draft['id']}/freeze", json={
        "revision": draft["revision"], "assumptions": [],
    }))
    base_cmp = _data(_compare(client, base, frozen, 2_000_000, []))
    shocked = _data(_compare(client, base, frozen, 2_000_000, ["E05"]))
    assert base_cmp["recommended_code"] == "B"
    assert [_row(base_cmp, c)["delivery"] for c in "ABC"] == [960, 1200, 1140]
    assert shocked["recommended_code"] == "C"
    assert [_row(shocked, c)["delivery"] for c in "ABC"] == [960, 1080, 1140]
