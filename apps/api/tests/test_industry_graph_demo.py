"""HB-01 decision-graph seed acceptance against disposable local PostgreSQL.

The fixture follows test_industry_api_workflow.py: each test inserts uniquely
coded project rows, exercises only those projects, and deletes them afterward.
If no local PostgreSQL is configured, the DB-backed tests skip explicitly.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError

from app.db.session import SessionLocal
from app.main import create_app
from app.models.extraction import Entity, Relationship
from app.models.industry import IndustryDraft
from app.models.project import Document, Project
from app.services.industry import hb01_graph_seed as seed_spec

EXPECTED_KEYS = {
    "EVT-DELAY",
    "EVT-SHOCK",
    "ORG-SUPPLIER",
    "ORG-PLANT",
    "ORG-CUSTOMER-XY",
    "ORG-CUSTOMER-SY",
    "RES-DB-BOOK",
    "RES-DB-FROZEN",
    "RES-DB-INT",
    "RES-DB-DELAYED",
    "RES-FG",
    "RES-CAP",
    "RES-PRODUCT",
    "RES-OUTPUT",
    "ORD-101",
    "ORD-102",
    "OPT-A",
    "OPT-B",
    "OPT-C",
    "CON-BUDGET",
    "CON-EX01",
    "CON-DEADLINE",
    "CON-FROZEN",
    "E01",
    "E02",
    "E03",
    "E04",
    "E05",
}
EXPECTED_RELATION_PAIRS = {
    ("ORG-SUPPLIER", "EVT-DELAY"),
    ("EVT-DELAY", "RES-DB-DELAYED"),
    ("RES-DB-DELAYED", "RES-OUTPUT"),
    ("RES-DB-DELAYED", "RES-DB-INT"),
    ("RES-DB-INT", "RES-OUTPUT"),
    ("RES-DB-BOOK", "RES-OUTPUT"),
    ("RES-FG", "RES-OUTPUT"),
    ("RES-CAP", "RES-OUTPUT"),
    ("EVT-SHOCK", "OPT-B"),
    ("EVT-SHOCK", "OPT-C"),
    ("CON-BUDGET", "OPT-B"),
    ("CON-BUDGET", "OPT-C"),
    ("CON-EX01", "OPT-B"),
    ("CON-EX01", "OPT-C"),
    ("OPT-B", "RES-OUTPUT"),
    ("OPT-C", "RES-OUTPUT"),
    ("OPT-B", "ORD-102"),
    ("RES-OUTPUT", "ORD-101"),
    ("RES-OUTPUT", "ORD-102"),
    ("E01", "ORD-101"),
    ("E02", "RES-DB-BOOK"),
    ("E03", "RES-OUTPUT"),
    ("E04", "OPT-B"),
    ("E05", "EVT-SHOCK"),
}


@pytest.fixture()
def db_and_project_factory():
    db = SessionLocal()
    try:
        db.execute(select(1))
    except OperationalError as exc:  # pragma: no cover - only without local DB
        db.close()
        pytest.skip(f"local PostgreSQL unavailable: {exc}")
    project_ids: list[uuid.UUID] = []

    def make_project(*, scenario_type: str = "industrial_delivery") -> uuid.UUID:
        project_id = uuid.uuid4()
        db.add(
            Project(
                id=project_id,
                code=f"HBG-{project_id.hex[:12].upper()}",
                name="HB-01 决策图谱自动化测试（临时项目）",
                scenario_type=scenario_type,
                status="active",
            )
        )
        db.commit()
        project_ids.append(project_id)
        return project_id

    try:
        yield db, make_project
    finally:
        for project_id in project_ids:
            db.execute(delete(Project).where(Project.id == project_id))
        db.commit()
        db.close()


@pytest.fixture()
def client():
    test_client = TestClient(create_app())
    try:
        yield test_client
    finally:
        test_client.close()


def _data(response):
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["code"] == 0, body
    return body["data"]


def _snapshot(project_id: uuid.UUID) -> dict:
    """Read fresh rows in a short-lived session and return plain dicts."""
    with SessionLocal() as db:
        documents = list(
            db.scalars(
                select(Document).where(Document.project_id == project_id).order_by(Document.name)
            ).all()
        )
        entities = list(
            db.scalars(select(Entity).where(Entity.project_id == project_id)).all()
        )
        relationships = list(
            db.scalars(
                select(Relationship).where(Relationship.project_id == project_id)
            ).all()
        )
        return {
            "documents": [
                {
                    "id": str(row.id),
                    "name": row.name,
                    "source_type": row.source_type,
                    "file_type": row.file_type,
                    "content_text": row.content_text,
                    "parse_status": row.parse_status,
                    "meta": dict(row.meta_json or {}),
                }
                for row in documents
            ],
            "entities": [
                {
                    "id": str(row.id),
                    "entity_code": row.entity_code,
                    "entity_type": row.entity_type,
                    "name": row.name,
                    "attrs": dict(row.attrs_json or {}),
                    "dedup_key": row.dedup_key,
                    "source_document_ids": list(row.source_document_ids or []),
                    "confidence_score": row.confidence_score,
                }
                for row in entities
            ],
            "relationships": [
                {
                    "id": str(row.id),
                    "relation_code": row.relation_code,
                    "from_entity_id": str(row.from_entity_id),
                    "to_entity_id": str(row.to_entity_id),
                    "relation_type": row.relation_type,
                    "attrs": dict(row.attrs_json or {}),
                    "dedup_key": row.dedup_key,
                    "source_document_ids": list(row.source_document_ids or []),
                    "confidence_score": row.confidence_score,
                }
                for row in relationships
            ],
        }


def _key_of(node: dict) -> str:
    return str(node["attrs"]["entity_code"]).split(":", 1)[1]


def _assert_graph_shape(graph: dict) -> None:
    nodes_by_key = {_key_of(node): node for node in graph["nodes"]}
    assert set(nodes_by_key) == EXPECTED_KEYS
    assert len(nodes_by_key) == len(graph["nodes"]) == len(seed_spec.HB01_NODES) == 28
    assert graph["stats"]["node_count"] == len(graph["nodes"])
    assert graph["stats"]["edge_count"] == len(graph["edges"])
    assert len(graph["edges"]) == len(seed_spec.HB01_EDGES) == 55

    node_types = {node["type"] for node in graph["nodes"]}
    assert {
        "event",
        "org",
        "resource",
        "order",
        "offer",
        "constraint",
        "evidence",
    } <= node_types
    assert nodes_by_key["OPT-B"]["type"] == "offer"
    assert nodes_by_key["OPT-C"]["type"] == "offer"
    assert nodes_by_key["CON-BUDGET"]["type"] == "constraint"
    assert nodes_by_key["CON-EX01"]["type"] == "constraint"

    # Every node carries short hover attrs with evidence codes + source.
    for node in graph["nodes"]:
        attrs = node["attrs"]
        assert attrs["template_code"] == "HB-01"
        assert attrs["seed_source"] == "hb01-demo"
        assert isinstance(attrs["evidence_codes"], list) and attrs["evidence_codes"]
        assert set(attrs["evidence_codes"]) <= {"E01", "E02", "E03", "E04", "E05"}
        assert isinstance(attrs["source"], str) and attrs["source"]
        # Keep the Cytoscape hover card readable (GraphView shows <= 12 props
        # after hiding summary/description/label/id/name).
        reserved = {"summary", "description", "desc", "content", "label", "name", "id", "uuid"}
        displayed = [key for key in attrs if key not in reserved]
        assert len(displayed) <= 12, displayed

    # Evidence nodes expose the packaged provenance / excerpt for the UI.
    for code, filename in [
        ("E01", "订单.csv"),
        ("E02", "台账.csv"),
        ("E03", "产能.md"),
        ("E04", "报价.csv"),
        ("E05", "演练脚本.md"),
    ]:
        node = nodes_by_key[code]
        assert node["type"] == "evidence"
        attrs = node["attrs"]
        assert attrs["evidence_code"] == code
        assert attrs["evidence_codes"] == [code]
        assert filename in attrs["source"]
        assert attrs["label"] and attrs["excerpt"]

    opt_b_attrs = nodes_by_key["OPT-B"]["attrs"]
    assert opt_b_attrs["evidence_codes"] == ["E04", "E05"]
    assert "报价.csv" in opt_b_attrs["source"] and "演练脚本.md" in opt_b_attrs["source"]
    assert opt_b_attrs["increment_qty"] == 240
    assert opt_b_attrs["shock_qty"] == 120
    assert opt_b_attrs["cost_yuan"] == 19200
    assert opt_b_attrs["shock_cost_yuan"] == 9600
    assert nodes_by_key["OPT-C"]["attrs"]["evidence_codes"] == ["E04", "E05"]
    assert nodes_by_key["EVT-SHOCK"]["attrs"]["quantity_after"] == 120
    assert nodes_by_key["RES-OUTPUT"]["attrs"]["baseline_delivery"] == 960
    assert nodes_by_key["RES-DB-BOOK"]["attrs"]["book_qty"] == 600
    assert nodes_by_key["RES-DB-FROZEN"]["attrs"]["quantity"] == 120
    assert nodes_by_key["RES-DB-INT"]["attrs"]["quantity"] == 120
    assert nodes_by_key["RES-FG"]["attrs"]["quantity"] == 360
    assert nodes_by_key["RES-CAP"]["attrs"]["max_new_output"] == 840

    node_id_by_key = {key: node["id"] for key, node in nodes_by_key.items()}
    pairs = {(edge["source"], edge["target"]) for edge in graph["edges"]}
    expected_pairs = {
        (node_id_by_key[source_key], node_id_by_key[target_key])
        for source_key, target_key in EXPECTED_RELATION_PAIRS
    }
    assert expected_pairs <= pairs
    assert len(pairs) == len(graph["edges"]) == 55

    for edge in graph["edges"]:
        attrs = edge["attrs"]
        assert isinstance(edge["type"], str) and edge["type"]
        assert any("\u4e00" <= char <= "\u9fff" for char in edge["type"]), edge["type"]
        assert attrs["template_code"] == "HB-01"
        assert attrs["seed_source"] == "hb01-demo"
        assert isinstance(attrs["evidence_codes"], list) and attrs["evidence_codes"]
        assert isinstance(attrs["source"], str) and attrs["source"]

    edges_by_pair = {
        (edge["source"], edge["target"]): edge for edge in graph["edges"]
    }
    supplier_delay = edges_by_pair[(node_id_by_key["ORG-SUPPLIER"], node_id_by_key["EVT-DELAY"])]
    assert supplier_delay["type"] == "触发延期"
    assert supplier_delay["attrs"]["evidence_codes"] == ["E05"]
    shock_b = edges_by_pair[(node_id_by_key["EVT-SHOCK"], node_id_by_key["OPT-B"])]
    assert shock_b["type"] == "削减可增补量"


def test_hb01_graph_seed_writes_real_rows_and_is_idempotent(
    db_and_project_factory, client: TestClient
):
    _db, make_project = db_and_project_factory
    project_id = make_project()
    base = f"/api/v1/projects/{project_id}"

    # A fresh industrial_delivery project with no draft can seed directly.
    empty_graph = _data(client.get(f"{base}/graph"))
    assert empty_graph["nodes"] == [] and empty_graph["edges"] == []

    first = _data(client.post(f"{base}/industry/hb01/graph"))
    assert first["template_code"] == "HB-01"
    assert first["seeded"] is True
    assert first["document_count"] == 5
    assert first["created_documents"] == 5
    assert first["updated_documents"] == 0
    assert first["created_nodes"] == 28
    assert first["updated_nodes"] == 0
    assert first["created_edges"] == 55
    assert first["updated_edges"] == 0
    _assert_graph_shape(first["graph"])
    assert first["graph"]["metadata"]["project_id"] == str(project_id)
    assert first["graph"]["metadata"]["storage"] in {"neo4j", "postgres_fallback"}

    coverage = {item["code"]: item for item in first["evidence_coverage"]}
    assert set(coverage) == {"E01", "E02", "E03", "E04", "E05"}
    assert all(item["node_count"] > 0 for item in coverage.values())
    assert all(item["document_id"] for item in coverage.values())
    assert coverage["E01"]["label"] == "订单优先级"
    assert "订单.csv" in coverage["E01"]["source"]

    # Real PostgreSQL rows: 5 Document, 28 Entity, 55 Relationship.
    snap = _snapshot(project_id)
    assert len(snap["documents"]) == 5
    assert len(snap["entities"]) == 28
    assert len(snap["relationships"]) == 55

    docs_by_code = {row["meta"]["evidence_code"]: row for row in snap["documents"]}
    assert set(docs_by_code) == {"E01", "E02", "E03", "E04", "E05"}
    expected_filenames = {
        "E01": "订单.csv",
        "E02": "台账.csv",
        "E03": "产能.md",
        "E04": "报价.csv",
        "E05": "演练脚本.md",
    }
    for evidence in seed_spec.HB01_EVIDENCE:
        row = docs_by_code[evidence.code]
        assert row["name"].startswith(f"{evidence.code} ")
        assert expected_filenames[evidence.code] in row["name"]
        assert row["source_type"] == "industry_demo"
        assert row["file_type"] == evidence.file_type
        assert row["parse_status"] == "success"
        assert row["content_text"] == evidence.content
        assert row["meta"]["template_code"] == "HB-01"
        assert row["meta"]["seed_source"] == "hb01-demo"
        assert row["meta"]["filename"] == evidence.filename
        assert evidence.source_ref == row["meta"]["source_ref"]
    assert "O-101,襄阳整车厂,显示模组,800,套,1,D3 18:00,是" in docs_by_code["E01"]["content_text"]
    assert "武汉厂原料库,驱动板,600,120,片,L-120,待检不可用" in docs_by_code["E02"]["content_text"]
    assert "最多新增 840 套" in docs_by_code["E03"]["content_text"]
    assert "B,跨仓加急,240,片,80,D2 08:00,已核准,EX-01" in docs_by_code["E04"]["content_text"]
    assert "加急车次减半" in docs_by_code["E05"]["content_text"]
    document_ids = {row["id"] for row in snap["documents"]}
    assert coverage["E01"]["document_id"] == docs_by_code["E01"]["id"]

    # Entities persisted via the real tables with seed provenance.
    entities_by_key = {row["entity_code"].split(":", 1)[1]: row for row in snap["entities"]}
    assert set(entities_by_key) == EXPECTED_KEYS
    doc_id_by_code = {code: row["id"] for code, row in docs_by_code.items()}
    for key, row in entities_by_key.items():
        assert row["dedup_key"] == f"hb01:entity:{key}"
        assert row["confidence_score"] == 1.0
        assert row["attrs"]["seed_source"] == "hb01-demo"
        assert row["attrs"]["template_code"] == "HB-01"
        assert row["source_document_ids"], key
        assert set(row["source_document_ids"]) <= document_ids
        assert set(row["source_document_ids"]) == {
            doc_id_by_code[code] for code in row["attrs"]["evidence_codes"]
        }
    assert set(entities_by_key["OPT-B"]["source_document_ids"]) == {
        doc_id_by_code["E04"],
        doc_id_by_code["E05"],
    }
    # Every one of the 5 evidence documents is linked from at least one entity.
    linked_docs = {
        doc_id for row in snap["entities"] for doc_id in row["source_document_ids"]
    }
    assert linked_docs == document_ids

    # Relationships persisted with endpoints, Chinese types and evidence docs.
    entity_id_by_key = {key: row["id"] for key, row in entities_by_key.items()}
    rel_pairs = {(row["from_entity_id"], row["to_entity_id"]) for row in snap["relationships"]}
    assert {
        (entity_id_by_key[source_key], entity_id_by_key[target_key])
        for source_key, target_key in EXPECTED_RELATION_PAIRS
    } <= rel_pairs
    for row in snap["relationships"]:
        assert row["dedup_key"] == f"hb01:rel:{row['relation_code'].removeprefix('HB01:R:')}"
        assert row["confidence_score"] == 1.0
        assert any("\u4e00" <= char <= "\u9fff" for char in row["relation_type"])
        assert row["attrs"]["seed_source"] == "hb01-demo"
        assert row["attrs"]["template_code"] == "HB-01"
        assert row["source_document_ids"]
        assert set(row["source_document_ids"]) <= document_ids
    supplier_delay = next(
        row
        for row in snap["relationships"]
        if row["from_entity_id"] == entity_id_by_key["ORG-SUPPLIER"]
        and row["to_entity_id"] == entity_id_by_key["EVT-DELAY"]
    )
    assert supplier_delay["relation_type"] == "触发延期"
    assert supplier_delay["source_document_ids"] == [doc_id_by_code["E05"]]

    # The existing GET graph route reads the seeded Postgres graph (Neo4j optional).
    get_graph = _data(client.get(f"{base}/graph"))
    assert get_graph["stats"]["node_count"] == 28
    assert get_graph["stats"]["edge_count"] == 55
    assert {node["id"] for node in get_graph["nodes"]} == {
        node["id"] for node in first["graph"]["nodes"]
    }
    get_by_key = {_key_of(node): node for node in get_graph["nodes"]}
    assert get_by_key["OPT-B"]["attrs"]["evidence_codes"] == ["E04", "E05"]
    assert get_by_key["RES-DB-DELAYED"]["attrs"]["new_arrival"] == "D4"

    # Second call: no new documents / entities / relationships, stable ids.
    second = _data(client.post(f"{base}/industry/hb01/graph"))
    assert second["template_code"] == "HB-01"
    assert second["seeded"] is True
    assert second["document_count"] == 5
    assert second["created_documents"] == 0
    assert second["updated_documents"] == 0
    assert second["created_nodes"] == 0
    assert second["updated_nodes"] == 0
    assert second["created_edges"] == 0
    assert second["updated_edges"] == 0
    _assert_graph_shape(second["graph"])
    assert {node["id"] for node in second["graph"]["nodes"]} == {
        node["id"] for node in first["graph"]["nodes"]
    }
    assert {edge["id"] for edge in second["graph"]["edges"]} == {
        edge["id"] for edge in first["graph"]["edges"]
    }
    assert second["evidence_coverage"] == first["evidence_coverage"]

    snap_again = _snapshot(project_id)
    assert len(snap_again["documents"]) == 5
    assert len(snap_again["entities"]) == 28
    assert len(snap_again["relationships"]) == 55
    assert {row["id"] for row in snap_again["documents"]} == document_ids
    assert {row["id"] for row in snap_again["entities"]} == {
        row["id"] for row in snap["entities"]
    }
    assert {row["id"] for row in snap_again["relationships"]} == {
        row["id"] for row in snap["relationships"]
    }


def test_seed_preserves_existing_non_seed_entity(
    db_and_project_factory, client: TestClient
):
    db, make_project = db_and_project_factory
    project_id = make_project()
    base = f"/api/v1/projects/{project_id}"

    manual_entity_id = uuid.uuid4()
    db.add(
        Entity(
            id=manual_entity_id,
            project_id=project_id,
            entity_code="MANUAL-KEEP-1",
            entity_type="note",
            name="已有非 seed 实体",
            summary="人工添加，seed 不得删除",
            description="",
            attrs_json={"source": "manual", "seed_source": "manual"},
            confidence_score=0.5,
            source_document_ids=[],
            dedup_key="manual:keep-1",
        )
    )
    db.commit()

    result = _data(client.post(f"{base}/industry/hb01/graph"))
    assert result["created_nodes"] == 28
    assert len(result["graph"]["nodes"]) == 29

    snap = _snapshot(project_id)
    assert len(snap["entities"]) == 29
    kept = next(row for row in snap["entities"] if row["id"] == str(manual_entity_id))
    assert kept["entity_code"] == "MANUAL-KEEP-1"
    assert kept["name"] == "已有非 seed 实体"
    assert kept["attrs"] == {"source": "manual", "seed_source": "manual"}
    assert kept["dedup_key"] == "manual:keep-1"

    # Idempotency still holds when unrelated project rows already exist.
    again = _data(client.post(f"{base}/industry/hb01/graph"))
    assert again["created_nodes"] == 0
    assert again["updated_nodes"] == 0
    assert len(again["graph"]["nodes"]) == 29
    assert len(_snapshot(project_id)["entities"]) == 29
    graph = _data(client.get(f"{base}/graph"))
    assert any(node["id"] == str(manual_entity_id) for node in graph["nodes"])


def test_non_hb01_projects_are_rejected_without_writes(
    db_and_project_factory, client: TestClient
):
    db, make_project = db_and_project_factory
    case_project_id = make_project(scenario_type="case_reasoning")
    case_response = client.post(
        f"/api/v1/projects/{case_project_id}/industry/hb01/graph"
    )
    assert case_response.status_code == 409, case_response.text
    assert case_response.json()["detail"]["code"] == "project_not_hb01"
    assert _snapshot(case_project_id)["documents"] == []
    assert _snapshot(case_project_id)["entities"] == []
    assert _snapshot(case_project_id)["relationships"] == []

    industrial_project_id = make_project(scenario_type="industrial_delivery")
    db.add(
        IndustryDraft(
            id=uuid.uuid4(),
            project_id=industrial_project_id,
            template_code="HB-02",
            title="HB-02 其他模板草稿",
        )
    )
    db.commit()
    other_template_response = client.post(
        f"/api/v1/projects/{industrial_project_id}/industry/hb01/graph"
    )
    assert other_template_response.status_code == 409, other_template_response.text
    assert other_template_response.json()["detail"]["code"] == "project_not_hb01"
    other_snap = _snapshot(industrial_project_id)
    assert other_snap["documents"] == []
    assert other_snap["entities"] == []
    assert other_snap["relationships"] == []


def test_hb01_draft_enables_seed_for_project_without_industry_scenario(
    db_and_project_factory, client: TestClient
):
    db, make_project = db_and_project_factory
    project_id = make_project(scenario_type="case_reasoning")
    db.add(
        IndustryDraft(
            id=uuid.uuid4(),
            project_id=project_id,
            template_code="HB-01",
            title="HB-01 已启用模板",
        )
    )
    db.commit()

    result = _data(client.post(f"/api/v1/projects/{project_id}/industry/hb01/graph"))
    assert result["template_code"] == "HB-01"
    assert result["document_count"] == 5
    assert len(result["graph"]["nodes"]) == 28
    assert len(result["graph"]["edges"]) == 55
