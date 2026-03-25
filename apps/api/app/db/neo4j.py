from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from app.core.config import settings


def _get_driver():
    return GraphDatabase.driver(
        settings.neo4j_uri,
        auth=(settings.neo4j_user, settings.neo4j_password),
        connection_timeout=1.5,
        connection_acquisition_timeout=1.5,
        max_transaction_retry_time=0,
    )


def run_neo4j_write(callback: Callable[[Any], Any]) -> Any:
    driver = _get_driver()
    try:
        with driver.session(database=settings.neo4j_db) as session:
            return session.execute_write(callback)
    finally:
        driver.close()


def run_neo4j_read(callback: Callable[[Any], Any]) -> Any:
    driver = _get_driver()
    try:
        with driver.session(database=settings.neo4j_db) as session:
            return session.execute_read(callback)
    finally:
        driver.close()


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
        return {}
