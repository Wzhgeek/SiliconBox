from __future__ import annotations

import uuid

from app.agents.contracts import GraphJudgeOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_graph_judge_prompt
from app.simulation.schemas import GraphNodeProposal
from app.simulation.schemas import GraphEdgeProposal
from app.simulation.schemas import GraphJudgeResult


class GraphJudgeEngine:
    """Objective graph judge that decides whether interactions should enrich the graph."""

    def evaluate(
        self,
        *,
        graph_snapshot: dict,
        accepted_actions: list,
        events: list[dict],
        agents_by_id: dict[str, object],
        use_llm: bool = False,
        project_id=None,
        mode: str | None = None,
    ) -> GraphJudgeResult:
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
            except Exception:
                pass

        existing_edges = {
            (edge.get("source"), edge.get("target"), edge.get("type")): edge
            for edge in graph_snapshot.get("edges", [])
        }
        node_ids = {node.get("id") for node in graph_snapshot.get("nodes", []) if node.get("id")}
        result = GraphJudgeResult(source_method="rule_graph_judge")

        for action in accepted_actions:
            new_node = None
            target_entity_id = action.target_entity_id
            if action.action_type in {"collect", "verify"} and not target_entity_id:
                new_node = self._build_inferred_node(action)
                result.new_nodes.append(new_node)
                node_ids.add(new_node.node_id)
                target_entity_id = new_node.node_id
                result.notes.append("created_node:inferred_clue")

            if not target_entity_id:
                result.rejected_updates.append(
                    {"action_type": action.action_type, "reason": "no_target_entity_for_graph_update"}
                )
                continue

            relation_type = self._infer_relation_type(
                role_type=getattr(agents_by_id.get(action.actor_agent_id), "role_type", ""),
                action_type=action.action_type,
            )
            if relation_type is None:
                result.rejected_updates.append(
                    {"action_type": action.action_type, "reason": "action_not_graph_material"}
                )
                continue

            key = (action.actor_entity_id, target_entity_id, relation_type)
            weight_delta = self._weight_delta(action.action_type)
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
        existing_node_ids = {node.get("id") for node in graph_snapshot.get("nodes", []) if node.get("id")}
        for node in parsed.new_nodes:
            node_id = f"judge-node:{uuid.uuid4().hex[:12]}"
            proposal = GraphNodeProposal(
                node_id=node_id,
                label=node.label,
                node_type=node.node_type,
                attrs={**(node.attrs or {}), "source_type": "graph_judge_llm"},
            )
            result.new_nodes.append(proposal)
            node_id_by_label[node.label] = node_id
            existing_node_ids.add(node_id)

        def resolve_node_id(raw_id: str) -> str:
            if raw_id in existing_node_ids:
                return raw_id
            return node_id_by_label.get(raw_id, raw_id)

        for edge in parsed.new_edges:
            result.new_edges.append(
                GraphEdgeProposal(
                    edge_id=f"judge:{uuid.uuid4().hex[:12]}",
                    source=resolve_node_id(edge.source),
                    target=resolve_node_id(edge.target),
                    edge_type=edge.edge_type,
                    weight=edge.weight,
                    attrs={**(edge.attrs or {}), "source_type": "graph_judge_llm"},
                )
            )
        for edge in parsed.updated_edges:
            result.updated_edges.append(
                GraphEdgeProposal(
                    edge_id=f"judge-update:{uuid.uuid4().hex[:12]}",
                    source=resolve_node_id(edge.source),
                    target=resolve_node_id(edge.target),
                    edge_type=edge.edge_type,
                    weight=edge.weight,
                    attrs={**(edge.attrs or {}), "source_type": "graph_judge_llm"},
                )
            )
        if not result.notes:
            result.notes.append("llm_graph_judge_applied")
        return result

    def _build_inferred_node(self, action) -> GraphNodeProposal:
        node_type = "clue" if action.action_type == "collect" else "inference"
        label = f"{action.action_type}_round_{action.parameters.get('round_no', 'x')}_{action.actor_entity_id[:6]}"
        return GraphNodeProposal(
            node_id=f"judge-node:{uuid.uuid4().hex[:12]}",
            label=label,
            node_type=node_type,
            attrs={
                "source_type": "graph_judge_rule",
                "created_from_action": action.action_type,
                "reason": action.reason,
            },
        )

    def _infer_relation_type(self, *, role_type: str, action_type: str) -> str | None:
        if action_type in {"speak", "clarify", "respond"}:
            return "informs"
        if action_type in {"collect", "verify", "question"}:
            return "investigates"
        if action_type in {"hide", "deny", "withhold"}:
            return "withholds_from" if role_type in {"suspect", "witness"} else "pressure_up"
        if action_type in {"contact", "coordinate"}:
            return "contacts"
        if action_type in {"amplify", "spread"}:
            return "amplifies"
        return None

    def _weight_delta(self, action_type: str) -> float:
        if action_type in {"collect", "verify", "question"}:
            return 0.2
        if action_type in {"speak", "clarify", "respond"}:
            return 0.18
        if action_type in {"hide", "deny", "withhold"}:
            return 0.14
        return 0.12
