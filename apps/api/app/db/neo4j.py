from __future__ import annotations

import json
import logging
from collections.abc import Callable
from typing import Any, Optional

from neo4j import Driver, GraphDatabase
from neo4j.exceptions import Neo4jError

from app.core.config import settings

logger = logging.getLogger(__name__)

_driver: Optional[Driver] = None


def get_driver() -> Driver:
    global _driver
    if _driver is None:
        _driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
            connection_timeout=1.5,
            connection_acquisition_timeout=1.5,
            max_transaction_retry_time=0,
        )
    return _driver


def close_neo4j_driver() -> None:
    global _driver
    if _driver is not None:
        _driver.close()
        _driver = None


def run_neo4j_write(callback: Callable[[Any], Any]) -> Any:
    with get_driver().session(database=settings.neo4j_db) as session:
        return session.execute_write(callback)


def run_neo4j_read(callback: Callable[[Any], Any]) -> Any:
    with get_driver().session(database=settings.neo4j_db) as session:
        return session.execute_read(callback)


def check_neo4j_health() -> tuple[bool, str]:
    try:
        run_neo4j_read(lambda tx: tx.run("RETURN 1 AS ok").single())
        return True, "connected"
    except Neo4jError as exc:
        return False, str(exc.__class__.__name__)
    except Exception as exc:  # pragma: no cover - startup diagnostics
        return False, str(exc.__class__.__name__)


def neo4j_clear_project_graph(project_id: str) -> None:
    def _clear(tx):
        tx.run(
            """
            MATCH (n {project_id: $project_id})
            DETACH DELETE n
            """,
            project_id=project_id,
        )

    run_neo4j_write(_clear)


def neo4j_upsert_node(*, project_id: str, node_id: str, label: str, node_type: str, attrs: dict[str, Any]) -> dict[str, Any]:
    def _upsert(tx):
        record = tx.run(
            """
            MERGE (n:ProjectGraphNode {project_id: $project_id, node_id: $node_id})
            SET n.label = $label,
                n.type = $node_type,
                n.attrs_json = $attrs_json,
                n.updated_at = datetime()
            RETURN n.node_id AS id, n.label AS label, n.type AS type, n.attrs_json AS attrs_json
            """,
            project_id=project_id,
            node_id=node_id,
            label=label,
            node_type=node_type,
            attrs_json=json.dumps(attrs, ensure_ascii=False),
        ).single()
        if not record:
            return {}
        payload = dict(record)
        payload["attrs"] = _loads_json(payload.pop("attrs_json", None))
        return payload

    return run_neo4j_write(_upsert)


def neo4j_delete_node(*, project_id: str, node_id: str) -> bool:
    def _delete(tx):
        summary = tx.run(
            """
            MATCH (n:ProjectGraphNode {project_id: $project_id, node_id: $node_id})
            DETACH DELETE n
            """,
            project_id=project_id,
            node_id=node_id,
        ).consume()
        return (summary.counters.nodes_deleted or 0) > 0

    return bool(run_neo4j_write(_delete))


def neo4j_upsert_edge(
    *,
    project_id: str,
    edge_id: str,
    source: str,
    target: str,
    edge_type: str,
    weight: float | None,
    attrs: dict[str, Any],
) -> dict[str, Any]:
    def _upsert(tx):
        record = tx.run(
            """
            MATCH (source:ProjectGraphNode {project_id: $project_id, node_id: $source})
            MATCH (target:ProjectGraphNode {project_id: $project_id, node_id: $target})
            MERGE (source)-[r:PROJECT_GRAPH_EDGE {project_id: $project_id, edge_id: $edge_id}]->(target)
            SET r.type = $edge_type,
                r.weight = $weight,
                r.attrs_json = $attrs_json,
                r.updated_at = datetime()
            RETURN r.edge_id AS id,
                   source.node_id AS source,
                   target.node_id AS target,
                   r.type AS type,
                   r.weight AS weight,
                   r.attrs_json AS attrs_json
            """,
            project_id=project_id,
            edge_id=edge_id,
            source=source,
            target=target,
            edge_type=edge_type,
            weight=weight,
            attrs_json=json.dumps(attrs, ensure_ascii=False),
        ).single()
        if not record:
            return {}
        payload = dict(record)
        payload["attrs"] = _loads_json(payload.pop("attrs_json", None))
        return payload

    return run_neo4j_write(_upsert)


def neo4j_delete_edge(*, project_id: str, edge_id: str) -> bool:
    def _delete(tx):
        summary = tx.run(
            """
            MATCH ()-[r:PROJECT_GRAPH_EDGE {project_id: $project_id, edge_id: $edge_id}]->()
            DELETE r
            """,
            project_id=project_id,
            edge_id=edge_id,
        ).consume()
        return (summary.counters.relationships_deleted or 0) > 0

    return bool(run_neo4j_write(_delete))


def neo4j_list_graph(project_id: str) -> dict[str, list[dict[str, Any]]]:
    def _read(tx):
        nodes = []
        for record in tx.run(
            """
            MATCH (n:ProjectGraphNode {project_id: $project_id})
            RETURN n.node_id AS id, n.label AS label, n.type AS type, n.attrs_json AS attrs_json
            ORDER BY n.label ASC
            """,
            project_id=project_id,
        ):
            payload = dict(record)
            payload["attrs"] = _loads_json(payload.pop("attrs_json", None))
            nodes.append(payload)

        edges = []
        for record in tx.run(
            """
            MATCH (source:ProjectGraphNode {project_id: $project_id})-[r:PROJECT_GRAPH_EDGE {project_id: $project_id}]->(target:ProjectGraphNode {project_id: $project_id})
            RETURN r.edge_id AS id,
                   source.node_id AS source,
                   target.node_id AS target,
                   r.type AS type,
                   r.weight AS weight,
                   r.attrs_json AS attrs_json
            ORDER BY r.edge_id ASC
            """,
            project_id=project_id,
        ):
            payload = dict(record)
            payload["attrs"] = _loads_json(payload.pop("attrs_json", None))
            edges.append(payload)
        return {"nodes": nodes, "edges": edges}

    return run_neo4j_read(_read)


def _loads_json(value: str | None) -> dict[str, Any]:
    if not value:
        return {}
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        logger.error("Failed to parse JSON from Neo4j attr field: %s", value[:200] if value else "None")
        return {}


def neo4j_ensure_indexes() -> None:
    """Create Neo4j indexes for graph query performance."""

    def _create_indexes(tx):
        tx.run(
            "CREATE INDEX IF NOT EXISTS FOR (n:ProjectGraphNode) ON (n.project_id, n.node_id)"
        )
        tx.run(
            "CREATE INDEX IF NOT EXISTS FOR ()-[r:PROJECT_GRAPH_EDGE]-() ON (r.project_id)"
        )

    try:
        run_neo4j_write(_create_indexes)
        logger.info("Neo4j indexes verified/created")
    except Neo4jError as exc:
        logger.warning("Failed to create Neo4j indexes: %s", exc)


def neo4j_batch_upsert_nodes(nodes: list[dict[str, Any]]) -> None:
    """Batch upsert ProjectGraphNode entities using UNWIND + MERGE.

    Each element in *nodes* must contain the keys:
        project_id, node_id, label, type, attrs (optional dict).
    """
    if not nodes:
        return

    batch_size = 200
    for i in range(0, len(nodes), batch_size):
        chunk = nodes[i : i + batch_size]
        params: list[dict[str, Any]] = []
        for item in chunk:
            params.append({
                "project_id": item["project_id"],
                "node_id": item["node_id"],
                "label": item["label"],
                "type": item["type"],
                "attrs_json": json.dumps(item.get("attrs", {}), ensure_ascii=False),
            })

        def _upsert(tx):
            tx.run(
                """
                UNWIND $nodes AS node
                MERGE (n:ProjectGraphNode {project_id: node.project_id, node_id: node.node_id})
                SET n.label = node.label,
                    n.type = node.type,
                    n.attrs_json = node.attrs_json,
                    n.updated_at = datetime()
                """,
                nodes=params,
            )

        run_neo4j_write(_upsert)


def neo4j_batch_upsert_edges(edges: list[dict[str, Any]]) -> None:
    """Batch upsert PROJECT_GRAPH_EDGE relationships using UNWIND + MERGE.

    Each element in *edges* must contain the keys:
        project_id, edge_id, source, target, type, weight, attrs (optional dict).
    """
    if not edges:
        return

    batch_size = 200
    for i in range(0, len(edges), batch_size):
        chunk = edges[i : i + batch_size]
        params: list[dict[str, Any]] = []
        for item in chunk:
            params.append({
                "project_id": item["project_id"],
                "edge_id": item["edge_id"],
                "source": item["source"],
                "target": item["target"],
                "type": item["type"],
                "weight": item.get("weight"),
                "attrs_json": json.dumps(item.get("attrs", {}), ensure_ascii=False),
            })

        def _upsert(tx):
            tx.run(
                """
                UNWIND $edges AS edge
                MATCH (source:ProjectGraphNode {project_id: edge.project_id, node_id: edge.source})
                MATCH (target:ProjectGraphNode {project_id: edge.project_id, node_id: edge.target})
                MERGE (source)-[r:PROJECT_GRAPH_EDGE {project_id: edge.project_id, edge_id: edge.edge_id}]->(target)
                SET r.type = edge.type,
                    r.weight = edge.weight,
                    r.attrs_json = edge.attrs_json,
                    r.updated_at = datetime()
                """,
                edges=params,
            )

        run_neo4j_write(_upsert)
