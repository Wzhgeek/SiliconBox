from __future__ import annotations

import logging
import uuid

from app.agents.contracts import GraphJudgeOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_graph_judge_prompt
from app.simulation.scenario_adapters import get_scenario_adapter
from app.simulation.schemas import GraphNodeProposal
from app.simulation.schemas import GraphEdgeProposal
from app.simulation.schemas import GraphJudgeResult
from app.services.graph_dedup import graph_edge_fingerprint
from app.services.graph_dedup import graph_node_fingerprint

logger = logging.getLogger(__name__)


class GraphJudgeEngine:
    """Objective graph judge that decides whether interactions should enrich the graph."""

    def evaluate(
        self,
        *,
        scenario_type: str = "case_reasoning",
        graph_snapshot: dict,
        accepted_actions: list,
        events: list[dict],
        agents_by_id: dict[str, object],
        use_llm: bool = False,
        project_id=None,
        mode: str | None = None,
    ) -> GraphJudgeResult:
        adapter = get_scenario_adapter(scenario_type)
        llm = get_agent_llm("graph_judge", project_id=project_id, mode=mode) if use_llm else None
        if llm is not None:
            try:
                llm_result = invoke_structured_json_with_raw(
                    GraphJudgeOutput,
                    build_graph_judge_prompt(
                        graph_snapshot,
                        [item.to_dict() for item in accepted_actions],
                        events,
                    ),
                    task="graph_judge",
                    project_id=project_id,
                    mode=mode,
                )
                parsed = llm_result.parsed
                return self._normalize_llm_result(
                    graph_snapshot=graph_snapshot,
                    parsed=parsed,
                    provider_meta=build_provider_metadata("graph_judge", project_id=project_id, mode=mode),
                )
            except Exception as exc:
                logger.warning(
                    "LLM judgment failed for project_id=%s, falling back to existing graph edges: %s: %s",
                    project_id,
                    type(exc).__name__,
                    exc,
                )

        # ---- Rule-based path: single pass over nodes, single pass over edges ----
        existing_edges = {}
        existing_node_ids: set[str] = set()
        existing_node_fp_to_id: dict[str, str] = {}
        existing_edge_fp_to_id: dict[str, str] = {}
        for node in graph_snapshot.get("nodes", []):
            node_id = node.get("id")
            if not node_id:
                continue
            existing_node_ids.add(node_id)
            node_fp = graph_node_fingerprint(
                node_type=node.get("type"),
                label=node.get("label"),
                attrs=node.get("attrs"),
            )
            node["_fp"] = node_fp  # cache for state_updater reuse
            if node_fp:
                existing_node_fp_to_id[node_fp] = node_id
        # Combined edge pass
        for edge in graph_snapshot.get("edges", []):
            key = (edge.get("source"), edge.get("target"), edge.get("type"))
            existing_edges[key] = edge
            edge_id = edge.get("id")
            if not edge_id:
                continue
            edge_fp = graph_edge_fingerprint(
                source=edge.get("source"),
                target=edge.get("target"),
                edge_type=edge.get("type"),
            )
            edge["_fp"] = edge_fp  # cache for state_updater reuse
            if edge_fp:
                existing_edge_fp_to_id[edge_fp] = edge_id

        result = GraphJudgeResult(source_method="rule_graph_judge")

        for action in accepted_actions:
            new_node = None
            target_entity_id = action.target_entity_id
            if not target_entity_id:
                inferred = adapter.inferred_graph_node(action)
                if inferred is not None:
                    label, node_type, attrs = inferred
                    node_fp = graph_node_fingerprint(node_type=node_type, label=label, attrs=attrs)
                    existing_node_id = existing_node_fp_to_id.get(node_fp)
                    if existing_node_id:
                        target_entity_id = existing_node_id
                    else:
                        node_id = f"judge-node:{uuid.uuid4().hex[:12]}"
                        new_node = GraphNodeProposal(
                            node_id=node_id,
                            label=label,
                            node_type=node_type,
                            attrs=attrs,
                        )
                        if node_fp:
                            existing_node_fp_to_id[node_fp] = node_id
            if new_node is not None:
                result.new_nodes.append(new_node)
                existing_node_ids.add(new_node.node_id)
                target_entity_id = new_node.node_id
                result.notes.append("created_node:inferred_clue")

            if not target_entity_id:
                result.rejected_updates.append(
                    {"action_type": action.action_type, "reason": "no_target_entity_for_graph_update"}
                )
                continue

            relation_type = adapter.graph_relation_type(
                role_type=getattr(agents_by_id.get(action.actor_agent_id), "role_type", ""),
                action_type=action.action_type,
            )
            if relation_type is None:
                result.rejected_updates.append(
                    {"action_type": action.action_type, "reason": "action_not_graph_material"}
                )
                continue

            key = (action.actor_entity_id, target_entity_id, relation_type)
            weight_delta = adapter.graph_weight_delta(action.action_type)
            edge_id = f"judge:{action.actor_entity_id}:{target_entity_id}:{relation_type}"
            attrs = {
                "source_type": "graph_judge",
                "based_on_action": action.action_type,
                "decision_source": action.decision_source,
            }

            if key in existing_edges:
                existing = existing_edges[key]
                result.updated_edges.append(
                    GraphEdgeProposal(
                        edge_id=existing.get("id") or edge_id,
                        source=action.actor_entity_id,
                        target=target_entity_id,
                        edge_type=relation_type,
                        weight=round(float(existing.get("weight") or 0) + weight_delta, 2),
                        attrs={**(existing.get("attrs") or {}), **attrs, "judge_status": "strengthened"},
                    )
                )
                result.notes.append(f"updated_edge:{relation_type}")
            else:
                edge_fp = graph_edge_fingerprint(
                    source=action.actor_entity_id,
                    target=target_entity_id,
                    edge_type=relation_type,
                )
                edge_id = existing_edge_fp_to_id.get(edge_fp) or edge_id
                result.new_edges.append(
                    GraphEdgeProposal(
                        edge_id=edge_id,
                        source=action.actor_entity_id,
                        target=target_entity_id,
                        edge_type=relation_type,
                        weight=weight_delta,
                        attrs={**attrs, "judge_status": "created"},
                    )
                )
                existing_edges[key] = {
                    "id": edge_id,
                    "source": action.actor_entity_id,
                    "target": target_entity_id,
                    "type": relation_type,
                    "weight": weight_delta,
                    "attrs": {**attrs, "judge_status": "created"},
                }
                if edge_fp:
                    existing_edge_fp_to_id[edge_fp] = edge_id
                result.notes.append(f"created_edge:{relation_type}")

        if not result.new_edges and not result.updated_edges:
            result.notes.append("no_graph_updates_approved")
        return result

    def _normalize_llm_result(self, *, graph_snapshot: dict, parsed: GraphJudgeOutput, provider_meta: dict) -> GraphJudgeResult:
        result = GraphJudgeResult(
            source_method="real_llm_graph_judge",
            rejected_updates=list(parsed.rejected_updates or []),
            notes=[*(parsed.notes or []), f"provider={provider_meta.get('provider')}", f"model={provider_meta.get('model')}"],
        )
        node_id_by_label: dict[str, str] = {}
        node_id_by_fp: dict[str, str] = {}
        existing_node_ids: set[str] = set()
        existing_node_fp_to_id: dict[str, str] = {}
        for node in graph_snapshot.get("nodes", []):
            node_id = node.get("id")
            if not node_id:
                continue
            existing_node_ids.add(node_id)
            node_fp = node.get("_fp") or graph_node_fingerprint(
                node_type=node.get("type"),
                label=node.get("label"),
                attrs=node.get("attrs"),
            )
            node["_fp"] = node_fp
            if node_fp:
                existing_node_fp_to_id[node_fp] = node_id
        existing_edges_by_key = {
            (edge.get("source"), edge.get("target"), edge.get("type")): edge
            for edge in graph_snapshot.get("edges", [])
        }
        pending_edges_by_key: dict[tuple[str, str, str], GraphEdgeProposal] = {}
        for node in parsed.new_nodes:
            node_fp = graph_node_fingerprint(node_type=node.node_type, label=node.label, attrs=node.attrs or {})
            existing_node_id = existing_node_fp_to_id.get(node_fp) or node_id_by_fp.get(node_fp)
            if existing_node_id:
                node_id_by_label[node.label] = existing_node_id
                if node_fp:
                    node_id_by_fp[node_fp] = existing_node_id
                continue
            node_id = f"judge-node:{uuid.uuid4().hex[:12]}"
            proposal = GraphNodeProposal(
                node_id=node_id,
                label=node.label,
                node_type=node.node_type,
                attrs={**(node.attrs or {}), "source_type": "graph_judge_llm"},
            )
            result.new_nodes.append(proposal)
            node_id_by_label[node.label] = node_id
            if node_fp:
                node_id_by_fp[node_fp] = node_id
            existing_node_ids.add(node_id)

        def resolve_node_id(raw_id: str) -> str | None:
            """Resolve a raw node ID from LLM output to an actual node ID.
            Returns None if the ID cannot be resolved to any known node,
            preventing phantom edge references."""
            if raw_id in existing_node_ids:
                return raw_id
            resolved = node_id_by_label.get(raw_id)
            if resolved:
                return resolved
            # Log and skip unrecognized node references
            _phantom_ids.add(raw_id)
            return None

        _phantom_ids: set[str] = set()
        for edge in parsed.new_edges:
            source_id = resolve_node_id(edge.source)
            target_id = resolve_node_id(edge.target)
            if source_id is None or target_id is None:
                result.notes.append(f"skipped_edge_phantom_node:{edge.edge_type}")
                continue
            key = (source_id, target_id, edge.edge_type)
            if key in pending_edges_by_key:
                continue
            existing = existing_edges_by_key.get(key)
            result.new_edges.append(
                GraphEdgeProposal(
                    edge_id=(existing.get("id") if existing else None) or f"judge:{uuid.uuid4().hex[:12]}",
                    source=source_id,
                    target=target_id,
                    edge_type=edge.edge_type,
                    weight=edge.weight,
                    attrs={**(edge.attrs or {}), "source_type": "graph_judge_llm"},
                )
            )
            pending_edges_by_key[key] = result.new_edges[-1]
        for edge in parsed.updated_edges:
            source_id = resolve_node_id(edge.source)
            target_id = resolve_node_id(edge.target)
            if source_id is None or target_id is None:
                result.notes.append(f"skipped_updated_edge_phantom_node:{edge.edge_type}")
                continue
            key = (source_id, target_id, edge.edge_type)
            if key in pending_edges_by_key:
                pending_edges_by_key[key].weight = edge.weight
                pending_edges_by_key[key].attrs = {
                    **(pending_edges_by_key[key].attrs or {}),
                    **(edge.attrs or {}),
                    "source_type": "graph_judge_llm",
                }
                continue
            existing = existing_edges_by_key.get(key)
            result.updated_edges.append(
                GraphEdgeProposal(
                    edge_id=(existing.get("id") if existing else None) or f"judge-update:{uuid.uuid4().hex[:12]}",
                    source=source_id,
                    target=target_id,
                    edge_type=edge.edge_type,
                    weight=edge.weight,
                    attrs={**(edge.attrs or {}), "source_type": "graph_judge_llm"},
                )
            )
        if _phantom_ids:
            result.notes.append(f"unresolvable_phantom_ids:{','.join(sorted(_phantom_ids))}")
        if not result.notes:
            result.notes.append("llm_graph_judge_applied")
        return result
