"""Incremental snapshot helpers — store deltas instead of full snapshots."""

from __future__ import annotations

import copy


def compute_snapshot_delta(previous: dict | None, current: dict) -> dict:
    """Compute a delta from previous to current snapshot.

    For round 0 (no previous), returns the full snapshot with _incremental: False.
    For round N > 0, returns a delta dict with _incremental: True.
    """
    if previous is None:
        return {**current, "_incremental": False}

    delta: dict = {"_incremental": True}

    # Compare graph_snapshot
    prev_graph = previous.get("graph_snapshot") or {}
    curr_graph = current.get("graph_snapshot") or {}

    # Track changes at the node/edge level
    prev_node_ids = {n.get("id") for n in prev_graph.get("nodes", [])}
    curr_node_ids = {n.get("id") for n in curr_graph.get("nodes", [])}
    prev_edge_ids = {e.get("id") for e in prev_graph.get("edges", [])}
    curr_edge_ids = {e.get("id") for e in curr_graph.get("edges", [])}

    graph_delta = {
        "added_nodes": [n for n in curr_graph.get("nodes", []) if n.get("id") not in prev_node_ids],
        "removed_node_ids": list(prev_node_ids - curr_node_ids),
        "added_edges": [e for e in curr_graph.get("edges", []) if e.get("id") not in prev_edge_ids],
        "removed_edge_ids": list(prev_edge_ids - curr_edge_ids),
        "changed_nodes": [
            {"id": nid, "attrs": next(n for n in curr_graph.get("nodes", []) if n.get("id") == nid).get("attrs")}
            for nid in (prev_node_ids & curr_node_ids)
            if next(n for n in curr_graph.get("nodes", []) if n.get("id") == nid).get("attrs") !=
               next(n for n in prev_graph.get("nodes", []) if n.get("id") == nid).get("attrs")
        ],
        "changed_edges": [
            {"id": eid, "weight": next(e for e in curr_graph.get("edges", []) if e.get("id") == eid).get("weight")}
            for eid in (prev_edge_ids & curr_edge_ids)
            if next(e for e in curr_graph.get("edges", []) if e.get("id") == eid).get("weight") !=
               next(e for e in prev_graph.get("edges", []) if e.get("id") == eid).get("weight")
        ],
    }
    delta["graph_snapshot"] = graph_delta

    # agent_states, entity_states, relationship_deltas, etc. — always store full (they're small)
    for key in ("agent_states", "entity_states", "relationship_deltas",
                "agent_cognition_logs", "active_variables",
                "interaction_sessions", "metrics", "branch_source"):
        if key in current:
            delta[key] = current[key]

    return delta


def reconstruct_snapshot(round_0_snapshot: dict, deltas: list[dict]) -> dict:
    """Reconstruct the full snapshot for a round by applying deltas."""
    if not deltas:
        return copy.deepcopy(round_0_snapshot)

    result = copy.deepcopy(round_0_snapshot)
    for delta in deltas:
        # Apply graph delta
        gd = delta.get("graph_snapshot", {})
        graph = copy.deepcopy(result.get("graph_snapshot", {"nodes": [], "edges": [], "metadata": {}}))

        # Add new nodes (defensive dedup by node_id — guards against corrupted
        # deltas where previous values were already mutated in-place)
        existing_ids = {n.get("id") for n in graph.get("nodes", [])}
        truly_new = [n for n in gd.get("added_nodes", []) if n.get("id") not in existing_ids]
        graph["nodes"] = list(graph.get("nodes", [])) + truly_new

        # Remove nodes
        removed = set(gd.get("removed_node_ids", []))
        graph["nodes"] = [n for n in graph.get("nodes", []) if n.get("id") not in removed]

        # Add new edges (defensive dedup by edge_id)
        existing_eids = {e.get("id") for e in graph.get("edges", [])}
        truly_new_edges = [e for e in gd.get("added_edges", []) if e.get("id") not in existing_eids]
        graph["edges"] = list(graph.get("edges", [])) + truly_new_edges

        # Remove edges
        removed_edges = set(gd.get("removed_edge_ids", []))
        graph["edges"] = [e for e in graph.get("edges", []) if e.get("id") not in removed_edges]

        # Update changed nodes
        changed_nodes = {c["id"]: c["attrs"] for c in gd.get("changed_nodes", [])}
        for node in graph["nodes"]:
            if node.get("id") in changed_nodes:
                node["attrs"] = changed_nodes[node["id"]]

        # Update changed edges
        changed_edges = {c["id"]: c["weight"] for c in gd.get("changed_edges", [])}
        for edge in graph["edges"]:
            if edge.get("id") in changed_edges:
                edge["weight"] = changed_edges[edge["id"]]

        result["graph_snapshot"] = graph

        # Override small fields
        for key in ("agent_states", "entity_states", "relationship_deltas",
                    "agent_cognition_logs", "active_variables",
                    "interaction_sessions", "metrics", "branch_source"):
            if key in delta:
                result[key] = delta[key]

    return result


def ensure_snapshots_reconstructed(states: list) -> list:
    """Reconstruct all incremental snapshots in-place for a list of WorldState rows.

    Walks the state list (ordered by round_no ASC), finds the base (non-incremental)
    snapshot, and for each subsequent incremental state applies all accumulated
    deltas to produce a full reconstructed snapshot.

    States with `_incremental: True` in their snapshot_json have their snapshot
    replaced with the reconstructed full version. States without the flag or with
    `_incremental: False` are treated as basis snapshots and left unchanged.

    Returns the same list (mutated in-place).
    """
    if not states:
        return states

    # Find the first non-incremental state to use as base
    base_index: int | None = None
    base_snapshot: dict | None = None
    for i, state in enumerate(states):
        snapshot = getattr(state, "snapshot_json", None) or {}
        if not snapshot.get("_incremental"):
            base_index = i
            base_snapshot = dict(snapshot)
            break

    if base_index is None:
        # All states are incremental (corner case); leave them as-is
        return states

    # Reconstruct all subsequent states
    deltas_since_base: list[dict] = []
    for i in range(base_index + 1, len(states)):
        snapshot = getattr(states[i], "snapshot_json", None) or {}
        if snapshot.get("_incremental"):
            deltas_since_base.append(dict(snapshot))
            reconstructed = reconstruct_snapshot(dict(base_snapshot), deltas_since_base)
            states[i].snapshot_json = reconstructed
        else:
            # Found another non-incremental base (e.g., branch source)
            base_snapshot = dict(snapshot)
            deltas_since_base = []

    return states
