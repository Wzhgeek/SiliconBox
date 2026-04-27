from __future__ import annotations

import json
import logging
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import Any
from uuid import UUID

import sqlalchemy as sa

from app.db.graph_query import graph_neighbors
from app.db.graph_query import graph_path_between
from app.db.graph_query import graph_traverse_nodes
from app.db.session import SessionLocal
from app.models.extraction import Entity
from app.models.timeline import TimelineEvent

logger = logging.getLogger(__name__)

_TOOL_TIMEOUT_SECONDS = 10
_EXECUTOR_POOL = ThreadPoolExecutor(max_workers=4)


# ── Tool definitions (JSON schemas for the LLM prompt) ──────────────────────

TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "graph_traverse",
        "description": "从指定实体出发在图谱中遍历，查找关联的实体和关系。适用于探索某个实体的社交网络和关联线索。",
        "parameters": {
            "type": "object",
            "properties": {
                "entity_id": {
                    "type": "string",
                    "description": "起始实体ID（必填）",
                },
                "hops": {
                    "type": "integer",
                    "description": "遍历跳数（1-3，默认2）",
                    "default": 2,
                    "minimum": 1,
                    "maximum": 3,
                },
                "max_results": {
                    "type": "integer",
                    "description": "最多返回结果数（默认15）",
                    "default": 15,
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": ["entity_id"],
        },
    },
    {
        "name": "search_entities",
        "description": "按条件搜索实体（人物、物证、地点等）。可用于查找特定类型的实体或按名称模糊搜索。当前项目的范围。",
        "parameters": {
            "type": "object",
            "properties": {
                "entity_type": {
                    "type": "string",
                    "description": "实体类型（如 suspect、witness、evidence、person、org、place 等），不传则搜索所有类型",
                },
                "name_contains": {
                    "type": "string",
                    "description": "名称模糊匹配（不传则不按名过滤）",
                },
                "entity_code": {
                    "type": "string",
                    "description": "精确匹配实体编码",
                },
                "max_results": {
                    "type": "integer",
                    "description": "最多返回（默认10）",
                    "default": 10,
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": [],
        },
    },
    {
        "name": "search_events",
        "description": "搜索历史事件。可用于按关键词、轮次或关联实体查找过往事件。当前项目的范围。",
        "parameters": {
            "type": "object",
            "properties": {
                "keywords": {
                    "type": "string",
                    "description": "关键词（描述中包含任一关键词，多个用逗号分隔）",
                },
                "round_no": {
                    "type": "integer",
                    "description": "指定轮次",
                },
                "entity_id": {
                    "type": "string",
                    "description": "关联实体ID",
                },
                "max_results": {
                    "type": "integer",
                    "description": "最多返回（默认5）",
                    "default": 5,
                    "minimum": 1,
                    "maximum": 20,
                },
            },
            "required": [],
        },
    },
    {
        "name": "path_find",
        "description": "查找两个实体之间的最短路径，用于发现间接关系或隐藏关联。",
        "parameters": {
            "type": "object",
            "properties": {
                "source_id": {
                    "type": "string",
                    "description": "起始实体ID（必填）",
                },
                "target_id": {
                    "type": "string",
                    "description": "目标实体ID（必填）",
                },
                "max_depth": {
                    "type": "integer",
                    "description": "最大深度（默认6）",
                    "default": 6,
                    "minimum": 1,
                    "maximum": 10,
                },
            },
            "required": ["source_id", "target_id"],
        },
    },
    {
        "name": "check_status",
        "description": "查询当前 agent 自身的状态信息，包括压力水平、知识分数、上一轮选择的行动等。",
        "parameters": {
            "type": "object",
            "properties": {
                "agent_id": {
                    "type": "string",
                    "description": "Agent ID（留空则返回所有 agent 的状态）",
                },
            },
            "required": [],
        },
    },
    {
        "name": "search_interactions",
        "description": "搜索最近的交互会话记录，了解 agent 之间的对话内容和信息交换。",
        "parameters": {
            "type": "object",
            "properties": {
                "round_no": {
                    "type": "integer",
                    "description": "指定轮次（留空则搜索最近 3 轮）",
                },
                "participant_agent_id": {
                    "type": "string",
                    "description": "按参与 agent ID 过滤",
                },
                "session_type": {
                    "type": "string",
                    "description": "会话类型（如 dialog、group_discussion、public_discussion、private_chat 等）",
                },
                "max_results": {
                    "type": "integer",
                    "description": "最多返回会话数（默认5）",
                    "default": 5,
                    "minimum": 1,
                    "maximum": 10,
                },
            },
            "required": [],
        },
    },
]


# ── Tool definitions for prompt ────────────────────────────────────────────


def definitions_for_prompt() -> str:
    """Generate a compact tool description for LLM prompt (~70% shorter than verbose format)."""
    lines: list[str] = ["可用工具："]
    for tool in TOOL_DEFINITIONS:
        name = tool["name"]
        desc = tool["description"]
        params = tool["parameters"]
        props = params.get("properties", {})
        required = params.get("required", [])
        # Build compact signature: name(req_param, opt_param=default, ...)
        sig_parts: list[str] = []
        for pname, pinfo in props.items():
            if pname in required:
                sig_parts.append(pname)
            else:
                default = pinfo.get("default")
                if default is not None:
                    sig_parts.append(f"{pname}?={default}")
                else:
                    sig_parts.append(f"{pname}?")
        signature = f"{name}({', '.join(sig_parts)})"
        lines.append(f"- {signature}  ← {desc}")

    lines.append("")
    lines.append('调用: {"_tool":"名称","args":{...}}')
    lines.append('  例: {"_tool":"graph_traverse","args":{"entity_id":"xxx","hops":1}}')
    lines.append("信息足够后直接输出最终决策 JSON 即可结束。")
    return "\n".join(lines)


# ── Tool Executor ──────────────────────────────────────────────────────────


class ToolExecutor:
    """Executes tool calls against Neo4j and PostgreSQL.

    Args:
        project_id: Scopes all DB queries to this project (prevents cross-project leak).
        agent_states: Optional in-memory agent state list (populated by decision engine).
        interaction_sessions: Optional in-memory interaction session list.
    """

    def __init__(
        self,
        project_id: str | UUID,
        *,
        agent_states: list[dict] | None = None,
        interaction_sessions: list[dict] | None = None,
    ):
        self.project_id = str(project_id)
        self._agent_states = agent_states or []
        self._interaction_sessions = interaction_sessions or []

    def execute(self, tool_name: str, args: dict[str, Any]) -> dict[str, Any]:
        """Execute a tool call and return structured results.

        Each tool execution is subject to _TOOL_TIMEOUT_SECONDS timeout.

        Returns:
            {"success": bool, "result": str|dict, "error": str|None}
        """
        normalized = tool_name.strip().lower()

        # Dispatch to handler (runs in thread pool for timeout)
        try:
            if normalized == "graph_traverse":
                fn = lambda: self._exec_graph_traverse(args)
            elif normalized == "search_entities":
                fn = lambda: self._exec_search_entities(args)
            elif normalized == "search_events":
                fn = lambda: self._exec_search_events(args)
            elif normalized == "path_find":
                fn = lambda: self._exec_path_find(args)
            elif normalized in ("check_status", "check_agent_state"):
                fn = lambda: self._exec_check_status(args)
            elif normalized in ("search_interactions", "search_sessions"):
                fn = lambda: self._exec_search_interactions(args)
            else:
                return {"success": False, "result": "", "error": f"Unknown tool: {tool_name}"}

            future = _EXECUTOR_POOL.submit(fn)
            return future.result(timeout=_TOOL_TIMEOUT_SECONDS)
        except FuturesTimeout:
            logger.warning("Tool %s timed out after %ds", tool_name, _TOOL_TIMEOUT_SECONDS)
            return {"success": False, "result": "", "error": f"Tool execution timed out ({_TOOL_TIMEOUT_SECONDS}s)"}
        except ValueError as ve:
            return {"success": False, "result": "", "error": str(ve)}
        except Exception as exc:
            logger.warning("Tool %s failed: %s", tool_name, exc)
            return {"success": False, "result": "", "error": f"{type(exc).__name__}: {exc}"}

    def _exec_graph_traverse(self, args: dict) -> dict[str, Any]:
        entity_id = str(args.get("entity_id", "")).strip()
        if not entity_id:
            return {"success": False, "result": "", "error": "entity_id is required"}
        hops = int(args.get("hops", 2))
        max_results = int(args.get("max_results", 15))
        result = graph_traverse_nodes(
            project_id=self.project_id,
            node_id=entity_id,
            hops=hops,
            max_results=max_results,
        )
        return {"success": True, "result": _format_graph_result(result), "error": None}

    def _exec_search_entities(self, args: dict) -> dict[str, Any]:
        entity_type = (args.get("entity_type") or "").strip() or None
        name_contains = (args.get("name_contains") or "").strip() or None
        entity_code = (args.get("entity_code") or "").strip() or None
        max_results = int(args.get("max_results", 10))

        db = SessionLocal()
        try:
            query = db.query(Entity).filter(Entity.project_id == self.project_id)
            if entity_type:
                query = query.filter(Entity.entity_type == entity_type)
            if name_contains:
                query = query.filter(Entity.name.ilike(f"%{name_contains}%"))
            if entity_code:
                query = query.filter(Entity.entity_code == entity_code)
            rows = query.limit(max_results).all()

            entities = [
                {
                    "id": str(row.id),
                    "entity_code": row.entity_code,
                    "name": row.name,
                    "entity_type": row.entity_type,
                    "summary": row.summary,
                }
                for row in rows
            ]
            return {"success": True, "result": _format_entities_result(entities), "error": None}
        finally:
            db.close()

    def _exec_search_events(self, args: dict) -> dict[str, Any]:
        keywords = (args.get("keywords") or "").strip() or None
        round_no = args.get("round_no")
        entity_id = (args.get("entity_id") or "").strip() or None
        max_results = int(args.get("max_results", 5))

        db = SessionLocal()
        try:
            query = db.query(TimelineEvent).filter(TimelineEvent.project_id == self.project_id)
            if round_no is not None:
                query = query.filter(TimelineEvent.round_no == int(round_no))
            if entity_id:
                query = query.filter(TimelineEvent.related_entity_ids.any(entity_id))
            if keywords:
                kw_list = [kw.strip() for kw in keywords.split(",") if kw.strip()]
                if kw_list:
                    filters = [
                        TimelineEvent.title.ilike(f"%{kw}%")
                        for kw in kw_list
                    ] + [
                        TimelineEvent.description.ilike(f"%{kw}%")
                        for kw in kw_list
                    ]
                    query = query.filter(sa.or_(*filters))
            rows = query.order_by(TimelineEvent.round_no.desc()).limit(max_results).all()

            events = [
                {
                    "event_code": row.event_code,
                    "title": row.title,
                    "description": (row.description or "")[:200],
                    "event_type": row.event_type,
                    "round_no": row.round_no,
                    "related_entity_ids": list(row.related_entity_ids or []),
                    "importance_score": row.importance_score,
                }
                for row in rows
            ]
            return {"success": True, "result": _format_events_result(events), "error": None}
        finally:
            db.close()

    def _exec_path_find(self, args: dict) -> dict[str, Any]:
        source_id = str(args.get("source_id", "")).strip()
        target_id = str(args.get("target_id", "")).strip()
        if not source_id or not target_id:
            return {"success": False, "result": "", "error": "source_id and target_id are required"}
        max_depth = int(args.get("max_depth", 6))

        result = graph_path_between(
            project_id=self.project_id,
            source_id=source_id,
            target_id=target_id,
            max_depth=max_depth,
        )
        return {"success": True, "result": _format_path_result(result), "error": None}

    def _exec_check_status(self, args: dict) -> dict[str, Any]:
        """Query agent(s) current status from in-memory state."""
        agent_id = (args.get("agent_id") or "").strip() or None
        if not self._agent_states:
            return {"success": True, "result": "当前无 agent 状态数据（模拟尚未开始）", "error": None}

        matched = []
        for state in self._agent_states:
            if not isinstance(state, dict):
                continue
            if agent_id and state.get("agent_id") != agent_id:
                continue
            matched.append({
                "agent_id": state.get("agent_id", ""),
                "role_type": state.get("role_type", ""),
                "pressure_level": state.get("pressure_level", 0.0),
                "knowledge_score": state.get("knowledge_score", 0.0),
                "last_actions": (state.get("last_actions") or [])[-3:],
                "selected_action": state.get("selected_action"),
            })

        if not matched:
            return {"success": True, "result": f"未找到 agent_id={agent_id} 的状态信息", "error": None}
        return {"success": True, "result": _format_status_result(matched), "error": None}

    def _exec_search_interactions(self, args: dict) -> dict[str, Any]:
        """Search interaction sessions from in-memory data."""
        round_no = args.get("round_no")
        participant_agent_id = (args.get("participant_agent_id") or "").strip() or None
        session_type = (args.get("session_type") or "").strip() or None
        max_results = int(args.get("max_results", 5))

        if not self._interaction_sessions:
            return {"success": True, "result": "当前无交互记录", "error": None}

        matched = list(self._interaction_sessions)
        if round_no is not None:
            matched = [s for s in matched if s.get("round_no") == int(round_no)]
        if participant_agent_id:
            matched = [
                s for s in matched
                if participant_agent_id in (s.get("participant_agent_ids") or [])
            ]
        if session_type:
            matched = [s for s in matched if s.get("session_type") == session_type]

        matched = matched[:max_results]
        return {"success": True, "result": _format_interactions_result(matched), "error": None}


# ── Adaptive format helpers ──────────────────────────────────────────────
# Formatters auto-detect result size and switch to compact mode when
# the verbose output would exceed _COMPACT_CHAR_LIMIT.  This keeps single
# tool results manageable even for large graphs (50+ nodes).

_COMPACT_CHAR_LIMIT = 1200
_COMPACT_LIST_PREVIEW = 5


def _cap_list(items: list, *, label: str) -> tuple[list, str]:
    """Return (display_items, truncation_note) — shows first N, notes remainder."""
    limit = _COMPACT_LIST_PREVIEW if len(items) > _COMPACT_LIST_PREVIEW else len(items)
    note = ""
    if len(items) > limit:
        note = f"...共 {len(items)} 条{label}，此处仅显示前 {limit} 条"
    return items[:limit], note


def _compact_if_needed(parts: list[str], compact_fn) -> str:
    """If joined parts exceed limit, rebuild using compact_fn and retry."""
    text = "\n".join(parts)
    if len(text) <= _COMPACT_CHAR_LIMIT:
        return text
    compact = compact_fn()
    if len(compact) <= _COMPACT_CHAR_LIMIT:
        return compact
    # Ultra-compact fallback: keep only totals
    return compact[:600] + f"\n...（结果较大，已精简）"


def _format_graph_result(data: dict) -> str:
    nodes = data.get("nodes", [])
    edges = data.get("edges", [])
    start = data.get("start_node", {})
    parts: list[str] = []
    if start:
        parts.append(f"起始实体: {start.get('label', '')} ({start.get('id', '')})")
    parts.append(f"找到 {len(nodes)} 个关联节点, {len(edges)} 条关系")
    if nodes:
        parts.append("节点列表:")
        for n in _cap_list(nodes, label="节点")[0]:
            label = n.get("label", "")
            ntype = n.get("type", "")
            nid = n.get("id", "")
            parts.append(f"  - {label} ({ntype}) [{nid}]")
        _node_note = _cap_list(nodes, label="节点")[1]
        if _node_note:
            parts.append(f"  {_node_note}")
    if edges:
        parts.append("关系列表:")
        for e in _cap_list(edges, label="关系")[0]:
            parts.append(f"  - {e.get('source', '')} --[{e.get('type', '')}]--> {e.get('target', '')} (权重:{e.get('weight', 'N/A')})")
        _edge_note = _cap_list(edges, label="关系")[1]
        if _edge_note:
            parts.append(f"  {_edge_note}")

    # Adaptively compact if too long
    return _compact_if_needed(parts, lambda: (
        f"找到 {len(nodes)} 个节点（{_summarize_types(nodes)}），{len(edges)} 条关系"
    ))


def _format_entities_result(entities: list[dict]) -> str:
    if not entities:
        return "未找到匹配的实体"
    parts: list[str] = [f"找到 {len(entities)} 个实体:"]
    for e in _cap_list(entities, label="实体")[0]:
        parts.append(f"  - {e.get('name', '')} (类型:{e.get('entity_type', '')}, 编码:{e.get('entity_code', '')}) [{e.get('id', '')}]")
        summary = e.get("summary", "")
        if summary:
            parts.append(f"    摘要: {summary[:100]}")
    note = _cap_list(entities, label="实体")[1]
    if note:
        parts.append(f"  {note}")
    return _compact_if_needed(parts, lambda: (
        f"找到 {len(entities)} 个实体: {', '.join(e.get('name', '?') for e in entities[:3])}..."
    ))


def _format_events_result(events: list[dict]) -> str:
    if not events:
        return "未找到匹配的事件"
    parts: list[str] = [f"找到 {len(events)} 个事件:"]
    for ev in _cap_list(events, label="事件")[0]:
        parts.append(f"  - [第{ev.get('round_no', '?')}轮] {ev.get('title', '')} ({ev.get('event_code', '')})")
        desc = ev.get("description", "")
        if desc:
            parts.append(f"    描述: {desc[:80]}")
        imp = ev.get("importance_score")
        if imp is not None:
            parts.append(f"    重要性: {imp}")
    note = _cap_list(events, label="事件")[1]
    if note:
        parts.append(f"  {note}")
    return _compact_if_needed(parts, lambda: (
        f"找到 {len(events)} 个事件: {', '.join(e.get('title', '?')[:30] for e in events[:3])}..."
    ))


def _format_path_result(data: dict) -> str:
    if not data.get("found", False):
        return "未找到连接路径"
    nodes = data.get("nodes", [])
    edges = data.get("edges", [])
    parts: list[str] = [f"找到路径: {len(nodes)} 个节点, {len(edges)} 条关系"]
    node_labels = {n.get("id", ""): n.get("label", "") for n in nodes}
    if edges:
        path_parts: list[str] = []
        for e in edges:
            src_label = node_labels.get(e.get("source", ""), e.get("source", ""))
            tgt_label = node_labels.get(e.get("target", ""), e.get("target", ""))
            path_parts.append(f"{src_label} --[{e.get('type', '')}]--> {tgt_label}")
        parts.append("路径: " + " -> ".join(path_parts))
    return _compact_if_needed(parts, lambda: (
        f"路径: {len(nodes)} 节点, {len(edges)} 关系"
    ))


def _format_status_result(states: list[dict]) -> str:
    parts: list[str] = [f"Agent 状态信息（共 {len(states)} 条）:"]
    for s in states:
        aid = s.get("agent_id", "")
        role = s.get("role_type", "")
        pressure = s.get("pressure_level", 0.0)
        knowledge = s.get("knowledge_score", 0.0)
        last_actions = s.get("last_actions", [])
        selected = s.get("selected_action")
        parts.append(f"  - {aid} ({role})")
        parts.append(f"    压力水平: {pressure:.2f}, 知识分数: {knowledge:.2f}")
        if selected:
            parts.append(f"    上一轮选中行动: {selected}")
        if last_actions:
            action_strs = [a.get("action_type", str(a))[:40] for a in last_actions[-3:]]
            parts.append(f"    最近行动: {', '.join(action_strs)}")
    def _compact_status() -> str:
        items = [f"{s.get('agent_id','')}({float(s.get('pressure_level',0)):.1f})" for s in states]
        return "Agent 状态: " + ", ".join(items)
    return _compact_if_needed(parts, _compact_status)


def _format_interactions_result(sessions: list[dict]) -> str:
    if not sessions:
        return "未找到匹配的交互记录"
    parts: list[str] = [f"交互会话（共 {len(sessions)} 条）:"]
    for s in _cap_list(sessions, label="会话")[0]:
        stype = s.get("session_type", "")
        topic = s.get("topic", "")
        participants = s.get("participant_agent_ids", [])
        turns = s.get("turns", [])
        round_n = s.get("round_no", "?")
        parts.append(f"  - [第{round_n}轮] {stype}: {topic}")
        parts.append(f"    参与者: {', '.join(participants)}")
        if turns:
            previews = []
            for t in turns[:3]:
                actor = t.get("actor_agent_id", t.get("speaker_agent_id", ""))
                text = (t.get("utterance", t.get("text", "")) or "")[:60]
                previews.append(f"{actor}: {text}")
            parts.append(f"    对话片段: {' | '.join(previews)}")
            if len(turns) > 3:
                parts.append(f"    ...共 {len(turns)} 轮对话")
    note = _cap_list(sessions, label="会话")[1]
    if note:
        parts.append(f"  {note}")
    return _compact_if_needed(parts, lambda: (
        f"交互会话: {', '.join(s.get('session_type','?') for s in sessions[:3])}（{len(sessions)}条）"
    ))


def _summarize_types(nodes: list[dict]) -> str:
    """Return a type distribution summary like 'person×5, evidence×3'."""
    counts: dict[str, int] = {}
    for n in nodes:
        t = n.get("type", n.get("node_type", "unknown"))
        counts[t] = counts.get(t, 0) + 1
    return ", ".join(f"{t}×{c}" for t, c in sorted(counts.items(), key=lambda x: -x[1])[:5])
