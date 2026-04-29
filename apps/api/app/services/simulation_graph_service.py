from __future__ import annotations

import uuid
from collections import defaultdict
from collections import OrderedDict
from typing import Any

from sqlalchemy.orm import Session

from app.repositories.agent import list_agents
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.project import get_project
from app.repositories.simulation import get_simulation_run
from app.repositories.simulation import list_run_timeline_events
from app.repositories.simulation import list_world_states
from app.schemas.extraction import GraphEdge
from app.simulation.snapshot_utils import ensure_snapshots_reconstructed
from app.schemas.extraction import GraphNode
from app.schemas.extraction import GraphResponse


_GRAPH_RESPONSE_CACHE: OrderedDict[tuple[str, str, int | None, str, int, int], GraphResponse] = OrderedDict()
_GRAPH_RESPONSE_CACHE_LIMIT = 64


def _edge_semantic_key(source: str, target: str, edge_type: str) -> tuple[str, str, str]:
    return (str(source), str(target), str(edge_type))


class SimulationGraphService:
    def __init__(self, db: Session):
        self.db = db

    def get_run_graph(self, project_id: uuid.UUID, run_id: uuid.UUID) -> GraphResponse:
        return self._build_graph(project_id=project_id, run_id=run_id, round_no=None)

    def get_round_graph(self, project_id: uuid.UUID, run_id: uuid.UUID, round_no: int) -> GraphResponse:
        return self._build_graph(project_id=project_id, run_id=run_id, round_no=round_no)

    def _build_graph(
        self,
        *,
        project_id: uuid.UUID,
        run_id: uuid.UUID,
        round_no: int | None,
    ) -> GraphResponse:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        run = get_simulation_run(self.db, run_id)
        if not run or run.project_id != project_id:
            raise ValueError("simulation run not found")

        entities = list_entities(self.db, project_id)
        relationships = list_relationships(self.db, project_id)
        agents = list_agents(self.db, project_id)
        agent_entity_map = {str(agent.id): str(agent.entity_id) for agent in agents}

        all_states = list_world_states(self.db, run_id)
        ensure_snapshots_reconstructed(all_states)
        all_events = list_run_timeline_events(self.db, run_id)
        states = [item for item in all_states if round_no is None or item.round_no <= round_no]
        events = [item for item in all_events if round_no is None or (item.round_no or 0) <= round_no]

        selected_state = states[-1] if states else None
        state_snapshot = selected_state.snapshot_json if selected_state else {}
        graph_snapshot = state_snapshot.get("graph_snapshot") or {}
        snapshot_nodes = graph_snapshot.get("nodes", [])
        snapshot_edges = graph_snapshot.get("edges", [])
        cache_key = (
            str(project_id),
            str(run_id),
            round_no,
            str(getattr(selected_state, "id", "none")),
            len(events),
            len(entities),
        )
        cached = _GRAPH_RESPONSE_CACHE.get(cache_key)
        if cached is not None:
            _GRAPH_RESPONSE_CACHE.move_to_end(cache_key)
            return cached
        entity_state_map = {
            item["entity_id"]: item
            for item in state_snapshot.get("entity_states", [])
            if item.get("entity_id")
        }
        agent_state_map = {
            item["entity_id"]: item
            for item in state_snapshot.get("agent_states", [])
            if item.get("entity_id")
        }

        nodes = [
            GraphNode(
                id=str(entity.id),
                label=entity.name,
                type=entity.entity_type,
                attrs={
                    **(entity.attrs_json or {}),
                    "entity_code": entity.entity_code,
                    "summary": entity.summary,
                    "description": entity.description,
                    "dynamic_state": entity_state_map.get(str(entity.id), {}),
                    "agent_state": agent_state_map.get(str(entity.id), {}),
                },
            )
            for entity in entities
        ]

        entity_id_set = {node.id for node in nodes}
        edges = [
            GraphEdge(
                id=str(rel.id),
                source=str(rel.from_entity_id),
                target=str(rel.to_entity_id),
                type=rel.relation_type,
                weight=rel.weight,
                attrs={
                    **(rel.attrs_json or {}),
                    "relation_code": rel.relation_code,
                    "confidence_score": rel.confidence_score,
                    "source_type": "extraction",
                },
            )
            for rel in relationships
            if str(rel.from_entity_id) in entity_id_set and str(rel.to_entity_id) in entity_id_set
        ]
        edge_id_set: set[str] = set()
        edge_semantic_set: set[tuple[str, str, str]] = set()
        deduped_edges: list[GraphEdge] = []
        for edge in edges:
            semantic_key = _edge_semantic_key(edge.source, edge.target, edge.type)
            if edge.id in edge_id_set or semantic_key in edge_semantic_set:
                continue
            edge_id_set.add(edge.id)
            edge_semantic_set.add(semantic_key)
            deduped_edges.append(edge)
        edges = deduped_edges

        # Append snapshot-only nodes that aren't in the entities table
        # (e.g. judge-proposed nodes, testimony nodes, evidence nodes created during simulation)
        all_node_ids: set[str] = set(entity_id_set)
        for sn in snapshot_nodes:
            sn_id = str(sn.get("id") or "")
            sn_type = str(sn.get("type") or "")
            sn_label = str(sn.get("label") or "")
            # Skip entity-mapped nodes (already in the entities-based list) and event nodes
            # (handled separately below). Only add dynamic snapshot nodes.
            if sn_id in all_node_ids:
                continue
            if sn_type == "simulation_event" or sn_id.startswith("event:"):
                continue
            all_node_ids.add(sn_id)
            nodes.append(
                GraphNode(
                    id=sn_id,
                    label=sn_label,
                    type=sn_type,
                    attrs=dict(sn.get("attrs") or {}),
                )
            )

        # Append snapshot edges that connect to snapshot-only nodes
        for se in snapshot_edges:
            se_id = str(se.get("id") or "")
            se_source = str(se.get("source") or "")
            se_target = str(se.get("target") or "")
            se_type = str(se.get("type") or "related_to")
            semantic_key = _edge_semantic_key(se_source, se_target, se_type)
            if se_id in edge_id_set or semantic_key in edge_semantic_set:
                continue
            if se_source not in all_node_ids or se_target not in all_node_ids:
                continue
            edge_id_set.add(se_id)
            edge_semantic_set.add(semantic_key)
            edges.append(
                GraphEdge(
                    id=se_id,
                    source=se_source,
                    target=se_target,
                    type=se_type,
                    weight=float(se.get("weight") or 1.0),
                    attrs=dict(se.get("attrs") or {}),
                )
            )

        relationship_deltas: list[dict[str, Any]] = []
        for state in states:
            relationship_deltas.extend(state.snapshot_json.get("relationship_deltas", []))

        delta_counts: dict[tuple[str, str, str], int] = defaultdict(int)
        for index, delta in enumerate(relationship_deltas, start=1):
            source = agent_entity_map.get(str(delta.get("from_agent_id") or ""))
            target = str(delta.get("to_entity_id") or "")
            impact = str(delta.get("impact") or "dynamic")
            semantic_key = _edge_semantic_key(source, target, impact)
            if not source or not target or source not in all_node_ids or target not in all_node_ids:
                continue
            if semantic_key in edge_semantic_set:
                continue
            delta_counts[(source, target, impact)] += 1
            edge_id = f"delta:{index}"
            edge_id_set.add(edge_id)
            edge_semantic_set.add(semantic_key)
            edges.append(
                GraphEdge(
                    id=edge_id,
                    source=source,
                    target=target,
                    type=impact,
                    weight=float(delta_counts[(source, target, impact)]),
                    attrs={
                        "source_type": "simulation_delta",
                        "action_type": delta.get("action_type"),
                        "impact": impact,
                    },
                )
            )

        for event in events:
            event_node_id = f"event:{event.id}"
            if event_node_id in all_node_ids:
                continue
            all_node_ids.add(event_node_id)
            nodes.append(
                GraphNode(
                    id=event_node_id,
                    label=event.title,
                    type="simulation_event",
                    attrs={
                        "event_code": event.event_code,
                        "event_type": event.event_type,
                        "round_no": event.round_no,
                        "importance_score": event.importance_score,
                        "decision_source": (event.payload_json or {}).get("decision_source"),
                        "decision_summary": (event.payload_json or {}).get("decision_summary"),
                    },
                )
            )
            for related_entity_id in event.related_entity_ids or []:
                related_entity_key = str(related_entity_id)
                if related_entity_key not in all_node_ids:
                    continue
                edge_id = f"event-link:{event.id}:{related_entity_key}"
                semantic_key = _edge_semantic_key(event_node_id, related_entity_key, "involves")
                if edge_id in edge_id_set or semantic_key in edge_semantic_set:
                    continue
                edge_id_set.add(edge_id)
                edge_semantic_set.add(semantic_key)
                edges.append(
                    GraphEdge(
                        id=edge_id,
                        source=event_node_id,
                        target=related_entity_key,
                        type="involves",
                        attrs={
                            "source_type": "simulation_event",
                            "round_no": event.round_no,
                        },
                    )
                )

        effective_round = selected_state.round_no if selected_state else 0
        node_type_counts: dict[str, int] = defaultdict(int)
        for node in nodes:
            node_type_counts[node.type] += 1
        edge_type_counts: dict[str, int] = defaultdict(int)
        for edge in edges:
            edge_type_counts[edge.type] += 1
        graph_explanation = {
            "source_of_truth": "world_state_graph_snapshot" if graph_snapshot else "derived_from_events_and_extraction",
            "includes_judge_updates": any((node.get("id") or "").startswith("judge-node:") for node in snapshot_nodes),
            "includes_event_nodes": any((node.get("id") or "").startswith("event:") for node in snapshot_nodes),
            "node_type_counts": dict(node_type_counts),
            "edge_type_counts": dict(edge_type_counts),
        }
        response = GraphResponse(
            nodes=nodes,
            edges=edges,
            stats={"node_count": len(nodes), "edge_count": len(edges)},
            metadata={
                "project_id": str(project_id),
                "run_id": str(run_id),
                "round_no": effective_round,
                "requested_round_no": round_no,
                "base_node_count": len(entities),
                "base_edge_count": len(relationships),
                "event_node_count": len(events),
                "dynamic_edge_count": len(edges) - len(relationships),
                "snapshot_node_count": len(snapshot_nodes),
                "snapshot_edge_count": len(snapshot_edges),
                "judge_node_count": len([node for node in snapshot_nodes if (node.get("id") or "").startswith("judge-node:")]),
                "judge_edge_count": len([edge for edge in snapshot_edges if str(edge.get("attrs", {}).get("source_type", "")).startswith("graph_judge")]),
                "graph_mode": "simulation_round" if round_no is not None else "simulation_run",
                "graph_explanation": graph_explanation,
            },
        )
        _GRAPH_RESPONSE_CACHE[cache_key] = response
        _GRAPH_RESPONSE_CACHE.move_to_end(cache_key)
        while len(_GRAPH_RESPONSE_CACHE) > _GRAPH_RESPONSE_CACHE_LIMIT:
            _GRAPH_RESPONSE_CACHE.popitem(last=False)
        return response

    def get_graph_diff(
        self,
        project_id: uuid.UUID,
        run_id: uuid.UUID,
        from_round: int,
        to_round: int,
    ) -> dict:
        from_graph = self._build_graph(project_id=project_id, run_id=run_id, round_no=from_round)
        to_graph = self._build_graph(project_id=project_id, run_id=run_id, round_no=to_round)

        from_node_ids = {n.id for n in from_graph.nodes}
        to_node_ids = {n.id for n in to_graph.nodes}
        from_edge_ids = {e.id for e in from_graph.edges}
        to_edge_ids = {e.id for e in to_graph.edges}

        from_node_map = {n.id: n for n in from_graph.nodes}
        to_node_map = {n.id: n for n in to_graph.nodes}
        from_edge_map = {e.id: e for e in from_graph.edges}
        to_edge_map = {e.id: e for e in to_graph.edges}

        added_nodes = [n.model_dump() for n in to_graph.nodes if n.id not in from_node_ids]
        removed_nodes = [n.model_dump() for n in from_graph.nodes if n.id not in to_node_ids]
        added_edges = [e.model_dump() for e in to_graph.edges if e.id not in from_edge_ids]
        removed_edges = [e.model_dump() for e in from_graph.edges if e.id not in to_edge_ids]

        changed_nodes = []
        for nid in from_node_ids & to_node_ids:
            fn = from_node_map[nid]
            tn = to_node_map[nid]
            if fn.label != tn.label or fn.attrs != tn.attrs:
                changed_nodes.append({"id": nid, "from": fn.model_dump(), "to": tn.model_dump()})

        changed_edges = []
        for eid in from_edge_ids & to_edge_ids:
            fe = from_edge_map[eid]
            te = to_edge_map[eid]
            if fe.weight != te.weight or fe.attrs != te.attrs:
                changed_edges.append({"id": eid, "from": fe.model_dump(), "to": te.model_dump()})

        return {
            "from_round": from_round,
            "to_round": to_round,
            "added_nodes": added_nodes,
            "removed_nodes": removed_nodes,
            "added_edges": added_edges,
            "removed_edges": removed_edges,
            "changed_nodes": changed_nodes,
            "changed_edges": changed_edges,
            "metadata": {
                "from_node_count": len(from_graph.nodes),
                "from_edge_count": len(from_graph.edges),
                "to_node_count": len(to_graph.nodes),
                "to_edge_count": len(to_graph.edges),
            },
        }
