from __future__ import annotations

import json
import logging
from typing import Any

from app.db.neo4j import run_neo4j_read

logger = logging.getLogger(__name__)


def graph_traverse_nodes(
    project_id: str,
    node_id: str,
    hops: int = 2,
    max_results: int = 15,
) -> dict[str, list[dict[str, Any]]]:
    """Multi-hop graph traversal from a starting node.

    Returns:
        {"nodes": [...], "edges": [...], "start_node": {...}}
    """
    hops = max(1, min(hops, 3))
    max_results = max(1, min(max_results, 20))

    def _traverse(tx):
        # Get the start node first
        start_record = tx.run(
            """
            MATCH (n:ProjectGraphNode {project_id: $project_id, node_id: $node_id})
            RETURN n.node_id AS id, n.label AS label, n.type AS type, n.attrs_json AS attrs_json
            """,
            project_id=project_id,
            node_id=node_id,
        ).single()
        start_node = _format_record(start_record) if start_record else None

        # Multi-hop path traversal
        nodes_map: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []

        # Only traverse if start node exists
        if start_node:
            result = tx.run(
                f"""
                MATCH path = (start:ProjectGraphNode {{project_id: $project_id, node_id: $node_id}})-[:PROJECT_GRAPH_EDGE*1..{hops}]-(other:ProjectGraphNode)
                WHERE ALL(n IN nodes(path) WHERE n.project_id = $project_id)
                WITH path, other
                LIMIT $max_results
                RETURN path
                """,
                project_id=project_id,
                node_id=node_id,
                hops=hops,
                max_results=max_results,
            )
            for record in result:
                path = record["path"]
                for node in path.nodes:
                    nid = node.get("node_id", "")
                    if nid and nid not in nodes_map:
                        nodes_map[nid] = {
                            "id": nid,
                            "label": node.get("label", ""),
                            "type": node.get("type", ""),
                            "attrs": _load_attrs(node.get("attrs_json")),
                        }
                for rel in path.relationships:
                    edge = _format_edge(rel)
                    if edge and edge["id"] not in {e["id"] for e in edges}:
                        edges.append(edge)

        return {
            "start_node": start_node or {},
            "nodes": list(nodes_map.values()),
            "edges": edges,
        }

    try:
        return run_neo4j_read(_traverse)
    except Exception as exc:
        logger.warning("graph_traverse_nodes failed for node_id=%s hops=%d: %s", node_id, hops, exc)
        return {"start_node": {}, "nodes": [], "edges": []}


def graph_path_between(
    project_id: str,
    source_id: str,
    target_id: str,
    max_depth: int = 6,
) -> dict[str, list[dict[str, Any]]]:
    """Find the shortest path between two nodes.

    Returns:
        {"nodes": [...], "edges": [...], "found": bool}
    """
    max_depth = max(1, min(max_depth, 10))

    def _path(tx):
        result = tx.run(
            """
            MATCH path = shortestPath(
                (source:ProjectGraphNode {project_id: $project_id, node_id: $source_id})
                -[:PROJECT_GRAPH_EDGE*1..$max_depth]-
                (target:ProjectGraphNode {project_id: $project_id, node_id: $target_id})
            )
            WHERE source.node_id <> target.node_id
            RETURN path
            """,
            project_id=project_id,
            source_id=source_id,
            target_id=target_id,
            max_depth=max_depth,
        )
        record = result.single()
        if not record:
            return {"nodes": [], "edges": [], "found": False}

        path = record["path"]
        nodes_map: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []

        for node in path.nodes:
            nid = node.get("node_id", "")
            if nid and nid not in nodes_map:
                nodes_map[nid] = {
                    "id": nid,
                    "label": node.get("label", ""),
                    "type": node.get("type", ""),
                    "attrs": _load_attrs(node.get("attrs_json")),
                }

        for rel in path.relationships:
            edge = _format_edge(rel)
            if edge and edge["id"] not in {e["id"] for e in edges}:
                edges.append(edge)

        return {
            "nodes": list(nodes_map.values()),
            "edges": edges,
            "found": True,
        }

    try:
        return run_neo4j_read(_path)
    except Exception as exc:
        logger.warning("graph_path_between failed: %s -> %s : %s", source_id, target_id, exc)
        return {"nodes": [], "edges": [], "found": False}


def graph_neighbors(
    project_id: str,
    node_id: str,
    max_results: int = 20,
) -> dict[str, list[dict[str, Any]]]:
    """Get immediate neighbors of a node (1-hop)."""
    max_results = max(1, min(max_results, 20))

    def _neighbors(tx):
        nodes_map: dict[str, dict[str, Any]] = {}
        edges: list[dict[str, Any]] = []

        result = tx.run(
            """
            MATCH (start:ProjectGraphNode {project_id: $project_id, node_id: $node_id})
            -[r:PROJECT_GRAPH_EDGE]-(neighbor:ProjectGraphNode)
            WHERE neighbor.project_id = $project_id
            RETURN start, r, neighbor
            LIMIT $max_results
            """,
            project_id=project_id,
            node_id=node_id,
            max_results=max_results,
        )
        for record in result:
            start = record["start"]
            neighbor = record["neighbor"]
            rel = record["r"]

            for node in (start, neighbor):
                nid = node.get("node_id", "")
                if nid and nid not in nodes_map:
                    nodes_map[nid] = {
                        "id": nid,
                        "label": node.get("label", ""),
                        "type": node.get("type", ""),
                        "attrs": _load_attrs(node.get("attrs_json")),
                    }

            edge = _format_edge(rel)
            if edge and edge["id"] not in {e["id"] for e in edges}:
                edges.append(edge)

        return {
            "nodes": list(nodes_map.values()),
            "edges": edges,
        }

    try:
        return run_neo4j_read(_neighbors)
    except Exception as exc:
        logger.warning("graph_neighbors failed for node_id=%s: %s", node_id, exc)
        return {"nodes": [], "edges": []}


def _format_record(record) -> dict[str, Any]:
    payload = dict(record)
    payload["attrs"] = _load_attrs(payload.pop("attrs_json", None))
    return payload


def _format_edge(rel) -> dict[str, Any] | None:
    try:
        return {
            "id": rel.get("edge_id", ""),
            "source": rel.get("source_node_id") or rel.nodes[0].get("node_id", ""),
            "target": rel.get("target_node_id") or rel.nodes[1].get("node_id", ""),
            "type": rel.get("type", ""),
            "weight": rel.get("weight"),
            "attrs": _load_attrs(rel.get("attrs_json")),
        }
    except Exception:
        return None


def _load_attrs(value: Any) -> dict[str, Any]:
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, dict) else {}
        except Exception:
            return {}
    if isinstance(value, dict):
        return value
    return {}
