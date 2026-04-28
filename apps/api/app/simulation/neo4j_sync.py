from __future__ import annotations

import logging
from typing import Any

from app.db.neo4j import neo4j_batch_upsert_edges
from app.db.neo4j import neo4j_batch_upsert_nodes

logger = logging.getLogger(__name__)

# Track already-synced fingerprints per project to avoid redundant writes.
# Format: {project_id: (node_fingerprints: set[str], edge_fingerprints: set[str])}
_KNOWN_FINGERPRINTS: dict[str, tuple[set[str], set[str]]] = {}


def _node_fingerprint(node: dict) -> str:
    return f"{node.get('id', '')}:{node.get('label', '')}:{node.get('type', '')}"


def _edge_fingerprint(edge: dict) -> str:
    return f"{edge.get('id', '')}:{edge.get('source', '')}->{edge.get('target', '')}:{edge.get('type', '')}"


def _diff_known(project_id: str) -> tuple[set[str], set[str]]:
    """Get or initialize the known-fingerprint tracking sets for a project."""
    if project_id not in _KNOWN_FINGERPRINTS:
        _KNOWN_FINGERPRINTS[project_id] = (set(), set())
    return _KNOWN_FINGERPRINTS[project_id]


def reset_sync_tracking(project_id: str | None = None) -> None:
    """Clear sync tracking.  Call at the start of a simulation run."""
    if project_id:
        _KNOWN_FINGERPRINTS.pop(project_id, None)
    else:
        _KNOWN_FINGERPRINTS.clear()


def sync_graph_to_neo4j(graph_snapshot: dict, project_id: str) -> None:
    """Write new/changed nodes and edges from the in-memory graph snapshot
    into Neo4j for tool-query access.

    Uses dirty tracking: only writes nodes/edges whose fingerprint hasn't
    been seen before for this project.  Since graph_snapshot only grows
    (nodes/edges are never removed from it), this is safe and avoids
    redundant writes.

    Args:
        graph_snapshot: dict with keys "nodes" and "edges".
        project_id: The project UUID string to scope all graph data.
    """
    nodes = graph_snapshot.get("nodes", [])
    edges = graph_snapshot.get("edges", [])
    known_nodes, known_edges = _diff_known(project_id)

    # Filter to new nodes only
    node_batch: list[dict[str, Any]] = []
    for node in nodes:
        nid = node.get("id")
        if not nid:
            continue
        fp = _node_fingerprint(node)
        if fp in known_nodes:
            continue
        known_nodes.add(fp)
        node_batch.append({
            "project_id": project_id,
            "node_id": str(nid),
            "label": str(node.get("label", "") or ""),
            "type": str(node.get("type", "") or ""),
            "attrs": dict(node.get("attrs", {}) or {}),
        })

    # Filter to new edges only
    edge_batch: list[dict[str, Any]] = []
    for edge in edges:
        eid = edge.get("id")
        src = edge.get("source")
        tgt = edge.get("target")
        if not eid or not src or not tgt:
            continue
        fp = _edge_fingerprint(edge)
        if fp in known_edges:
            continue
        known_edges.add(fp)
        edge_batch.append({
            "project_id": project_id,
            "edge_id": str(eid),
            "source": str(src),
            "target": str(tgt),
            "type": str(edge.get("type", "") or ""),
            "weight": edge.get("weight"),
            "attrs": dict(edge.get("attrs", {}) or {}),
        })

    if node_batch:
        try:
            neo4j_batch_upsert_nodes(node_batch)
            logger.debug("Synced %d new nodes to Neo4j for project %s", len(node_batch), project_id)
        except Exception as exc:
            logger.warning("Neo4j node sync failed for project %s: %s", project_id, exc)

    if edge_batch:
        try:
            neo4j_batch_upsert_edges(edge_batch)
            logger.debug("Synced %d new edges to Neo4j for project %s", len(edge_batch), project_id)
        except Exception as exc:
            logger.warning("Neo4j edge sync failed for project %s: %s", project_id, exc)

    if not node_batch and not edge_batch:
        logger.debug("No new graph data to sync for project %s", project_id)
