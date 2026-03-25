from __future__ import annotations

import operator
from typing import Any

from langgraph.graph import END
from langgraph.graph import START
from langgraph.graph import StateGraph
from typing_extensions import Annotated
from typing_extensions import TypedDict

from app.agents.nodes import observe
from app.agents.nodes import plan_actions
from app.agents.nodes import reflect_and_score
from app.agents.nodes import update_beliefs


class AgentGraphState(TypedDict):
    agent_context: dict[str, Any]
    use_llm: bool
    use_llm_reflection: bool
    observation_summary: dict[str, Any]
    belief_updates: dict[str, Any]
    candidate_actions: Annotated[list[dict[str, Any]], operator.add]
    reflection_notes: Annotated[list[str], operator.add]
    llm_raw_plan: dict[str, Any]
    llm_raw_reflection: dict[str, Any]
    final_decision: dict[str, Any]


def _route_after_planning(state: AgentGraphState) -> str:
    return "reflect_and_score" if state.get("candidate_actions") else END


def build_agent_graph():
    graph = StateGraph(AgentGraphState)
    graph.add_node("observe", observe)
    graph.add_node("update_beliefs", update_beliefs)
    graph.add_node("plan_actions", plan_actions)
    graph.add_node("reflect_and_score", reflect_and_score)
    graph.add_edge(START, "observe")
    graph.add_edge("observe", "update_beliefs")
    graph.add_edge("update_beliefs", "plan_actions")
    graph.add_conditional_edges("plan_actions", _route_after_planning, ["reflect_and_score", END])
    graph.add_edge("reflect_and_score", END)
    return graph.compile()
