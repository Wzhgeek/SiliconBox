from __future__ import annotations

from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
import uuid

from sqlalchemy.orm import Session

from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_text_with_trace
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.contracts import ReportExecutiveOutput
from app.agents.prompts import build_report_executive_prompt
from app.models.scenario import SimulationRunMetric
from app.repositories.branch import list_branches
from app.repositories.branch import list_interventions
from app.repositories.project import get_project
from app.repositories.report import create_report
from app.repositories.report import get_report
from app.repositories.report import list_reports
from app.services.simulation_graph_service import SimulationGraphService
from app.services.simulation_service import SimulationService
from app.simulation.scenario_adapters import get_scenario_adapter


_REPORT_CHAT_CACHE: OrderedDict[tuple[str, str, str], dict] = OrderedDict()
_REPORT_CHAT_CACHE_LIMIT = 128


class ReportService:
    def __init__(self, db: Session):
        self.db = db

    def create(self, *, project_id: uuid.UUID, payload) -> dict:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        simulation_detail = SimulationService(self.db).get_run_detail(project_id, payload.run_id)
        run = simulation_detail["run"]
        adapter = get_scenario_adapter(project.scenario_type)
        graph = SimulationGraphService(self.db).get_run_graph(project_id, payload.run_id)
        branches = list_branches(self.db, project_id, payload.run_id)
        interventions = list_interventions(self.db, project_id)
        round_summaries = list((run.summary_json or {}).get("round_summaries", []))
        mode = getattr(payload, "mode", None) or "fast"
        started = perf_counter()
        report_json = self._build_report_json(
            project=project,
            run=run,
            detail=simulation_detail,
            graph=graph.model_dump(),
            round_summaries=round_summaries,
            branches=branches,
            interventions=interventions,
            project_id=project_id,
            mode=mode,
        )
        markdown = self._build_markdown(report_json)
        report_json["generation_metrics"] = {
            **(report_json.get("generation_metrics") or {}),
            "report_build_ms": int((perf_counter() - started) * 1000),
            "cache_hit": False,
        }
        item = create_report(
            self.db,
            project_id=project_id,
            run_id=payload.run_id,
            branch_id=payload.branch_id,
            report_type=payload.report_type,
            title=payload.title or adapter.report_title(project.name, run.run_name),
            status="ready",
            report_json=report_json,
            markdown_content=markdown,
        )
        metric = self.db.query(SimulationRunMetric).filter(SimulationRunMetric.run_id == payload.run_id).order_by(SimulationRunMetric.created_at.desc()).first()
        if metric:
            metric.report_build_ms = int(report_json["generation_metrics"]["report_build_ms"])
            self.db.add(metric)
            self.db.commit()
        return {"report_id": item.id, "status": item.status}

    def list(self, *, project_id: uuid.UUID) -> list:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        return list_reports(self.db, project_id)

    def get(self, *, project_id: uuid.UUID, report_id: uuid.UUID):
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        item = get_report(self.db, project_id, report_id)
        if not item:
            raise ValueError("report not found")
        return item

    def chat(self, *, project_id: uuid.UUID, report_id: uuid.UUID, message: str, mode: str | None = None) -> dict:
        report = self.get(project_id=project_id, report_id=report_id)
        cache_key = (str(project_id), str(report_id), message.strip())
        cached = _REPORT_CHAT_CACHE.get(cache_key)
        if cached is not None:
            _REPORT_CHAT_CACHE.move_to_end(cache_key)
            return cached
        llm = get_agent_llm("report_chat", project_id=project_id, mode=mode)
        if llm is not None:
            try:
                content = invoke_text_with_trace(
                    self._build_chat_prompt(report.report_json, report.markdown_content or "", message),
                    task="report_chat",
                    project_id=project_id,
                    mode=mode,
                )
                result = {
                    "answer": content,
                    "citations": self._fallback_citations(report.report_json),
                    "source_method": "llm_report_chat",
                    "llm": build_provider_metadata("report_chat", project_id=project_id, mode=mode),
                }
                self._remember_chat(cache_key, result)
                return result
            except Exception:
                pass
        result = {
            "answer": self._fallback_answer(report.report_json, message),
            "citations": self._fallback_citations(report.report_json),
            "source_method": "rule_report_chat",
        }
        self._remember_chat(cache_key, result)
        return result

    def render_pdf(self, report_json: dict, markdown_content: str) -> bytes:
        lines = []
        heading = report_json.get("presentation", {}).get("report_heading") or "Report"
        lines.append(str(heading).replace("#", "").strip())
        lines.append("")
        lines.extend((markdown_content or "").splitlines())
        return _build_simple_pdf("\n".join(lines))

    def _build_report_json(
        self,
        *,
        project,
        run,
        detail: dict,
        graph: dict,
        round_summaries: list[dict],
        branches: list,
        interventions: list,
        project_id: uuid.UUID,
        mode: str | None,
    ) -> dict:
        adapter = get_scenario_adapter(project.scenario_type)
        latest_round = round_summaries[-1] if round_summaries else None
        with ThreadPoolExecutor(max_workers=3) as executor:
            key_events_future = executor.submit(self._build_key_events, detail["events"])
            agent_analysis_future = executor.submit(self._build_agent_analysis, run.summary_json or {})
            citation_index_future = executor.submit(
                self._build_citation_index,
                detail=detail,
                round_summaries=round_summaries,
                graph=graph,
            )
            key_events = key_events_future.result()
            agent_analysis = agent_analysis_future.result()
            citation_index = citation_index_future.result()
        llm = get_agent_llm("report_builder", project_id=project_id, mode=mode)
        if llm is not None:
            try:
                compact_rounds = self._compact_round_summaries(round_summaries)
                compact_key_events = key_events[:3]
                compact_graph_summary = {
                    "metadata": {
                        "graph_mode": graph.get("metadata", {}).get("graph_mode"),
                        "requested_round_no": graph.get("metadata", {}).get("requested_round_no"),
                        "graph_explanation": (graph.get("metadata", {}).get("graph_explanation") or {}).get("summary"),
                    },
                    "stats": graph.get("stats", {}),
                }
                executive_result = invoke_structured_json_with_raw(
                    ReportExecutiveOutput,
                    build_report_executive_prompt(
                        project={
                            "id": str(project.id),
                            "name": project.name,
                            "scenario_type": project.scenario_type,
                        },
                        run={
                            "id": str(run.id),
                            "run_name": run.run_name,
                            "current_round": run.current_round,
                            "max_rounds": run.max_rounds,
                        },
                        round_summaries=compact_rounds,
                        key_events=compact_key_events,
                        graph_summary=compact_graph_summary,
                    ),
                    task="report_builder",
                    project_id=project_id,
                    mode=mode,
                )
                parsed = executive_result.parsed
                llm_raw = {
                    **build_provider_metadata("report_builder", project_id=project_id, mode=mode),
                    "raw_content": executive_result.raw_content,
                    "raw_json_text": executive_result.raw_json_text,
                }
                return {
                    "project": {
                        "id": str(project.id),
                        "name": project.name,
                        "scenario_type": project.scenario_type,
                    },
                    "run": {
                        "id": str(run.id),
                        "run_name": run.run_name,
                        "current_round": run.current_round,
                        "max_rounds": run.max_rounds,
                    },
                    "executive_summary": {
                        "headline": parsed.headline,
                        "summary": parsed.summary,
                        "latest_round_summary": latest_round,
                        "decision_source_counts": (run.summary_json or {}).get("decision_source_counts", {}),
                        "llm_usage": (run.summary_json or {}).get("llm_usage", {}),
                    },
                    "presentation": {
                        "adapter_code": adapter.code,
                        "report_heading": adapter.report_markdown_heading(project.name),
                    },
                    "scenario": {
                        "scenario_id": str(run.scenario_id) if getattr(run, "scenario_id", None) else None,
                        "scenario_type": run.scenario_type,
                        "scenario_version_no": getattr(run, "scenario_version_no", None),
                        "scenario_snapshot_summary": (run.config_json or {}).get("scenario_snapshot_summary", {}),
                    },
                    "report_source_method": "real_llm_report_builder",
                    "round_overview": round_summaries,
                    "key_turning_points": key_events[:5],
                    "agent_analysis": agent_analysis,
                    "graph_evolution_analysis": {
                        "graph_mode": graph.get("metadata", {}).get("graph_mode"),
                        "node_count": graph.get("stats", {}).get("node_count", 0),
                        "edge_count": graph.get("stats", {}).get("edge_count", 0),
                        "graph_explanation": graph.get("metadata", {}).get("graph_explanation", {}),
                    },
                    "interaction_analysis": {
                        "latest_round_interactions": latest_round.get("interaction_summary") if latest_round else {},
                        "interaction_session_count": sum(int((item.get("interaction_summary") or {}).get("session_count", 0)) for item in round_summaries),
                    },
                    "intervention_branch_analysis": {
                        "branch_count": len(branches),
                        "intervention_count": len(interventions),
                    },
                    "risks_uncertainties": {
                        "latest_risks": [item.get("risk_score") for item in agent_analysis if item.get("risk_score") is not None][:5],
                        "notes": parsed.risk_notes,
                    },
                    "evidence_index": key_events,
                    "citation_index": citation_index,
                    "generation_metrics": {
                        "cache_hit": False,
                        "provider": build_provider_metadata("report_builder", project_id=project_id, mode=mode).get("provider"),
                        "model": build_provider_metadata("report_builder", project_id=project_id, mode=mode).get("model"),
                    },
                    "llm_raw_report": llm_raw,
                }
            except Exception as exc:
                llm_error = f"{type(exc).__name__}: {exc}"
            else:
                llm_error = None
        else:
            llm_error = "llm_not_configured"
        return {
            "project": {
                "id": str(project.id),
                "name": project.name,
                "scenario_type": project.scenario_type,
            },
            "run": {
                "id": str(run.id),
                "run_name": run.run_name,
                "current_round": run.current_round,
                "max_rounds": run.max_rounds,
            },
            "scenario": {
                "scenario_id": str(run.scenario_id) if getattr(run, "scenario_id", None) else None,
                "scenario_type": run.scenario_type,
                "scenario_version_no": getattr(run, "scenario_version_no", None),
                "scenario_snapshot_summary": (run.config_json or {}).get("scenario_snapshot_summary", {}),
            },
            "executive_summary": {
                "headline": adapter.report_headline(
                    run_name=run.run_name,
                    current_round=run.current_round,
                    event_count=len(detail["events"]),
                ),
                "latest_round_summary": latest_round,
                "decision_source_counts": (run.summary_json or {}).get("decision_source_counts", {}),
                "llm_usage": (run.summary_json or {}).get("llm_usage", {}),
            },
            "presentation": {
                "adapter_code": adapter.code,
                "report_heading": adapter.report_markdown_heading(project.name),
            },
            "report_source_method": "template_report_builder",
            "round_overview": round_summaries,
            "key_turning_points": key_events[:5],
            "agent_analysis": agent_analysis,
            "graph_evolution_analysis": {
                "graph_mode": graph.get("metadata", {}).get("graph_mode"),
                "node_count": graph.get("stats", {}).get("node_count", 0),
                "edge_count": graph.get("stats", {}).get("edge_count", 0),
                "graph_explanation": graph.get("metadata", {}).get("graph_explanation", {}),
            },
            "interaction_analysis": {
                "latest_round_interactions": latest_round.get("interaction_summary") if latest_round else {},
                "interaction_session_count": sum(int((item.get("interaction_summary") or {}).get("session_count", 0)) for item in round_summaries),
            },
            "intervention_branch_analysis": {
                "branch_count": len(branches),
                "intervention_count": len(interventions),
            },
            "risks_uncertainties": {
                "latest_risks": [item.get("risk_score") for item in agent_analysis if item.get("risk_score") is not None][:5],
                "notes": ["报告基于当前模拟状态和图谱快照生成。", f"llm_error={llm_error}"],
            },
            "evidence_index": key_events,
            "citation_index": citation_index,
            "generation_metrics": {
                "cache_hit": False,
                "provider": "fallback",
                "model": None,
            },
            "llm_raw_report": {"provider": "fallback", "error": llm_error},
        }

    def _build_markdown(self, report_json: dict) -> str:
        lines = [
            report_json.get("presentation", {}).get("report_heading") or f"# {report_json['project']['name']} 报告",
            "",
            "## 执行摘要",
            report_json["executive_summary"]["headline"],
            "",
            "## 轮次概览",
        ]
        for item in report_json.get("round_overview", [])[:6]:
            lines.append(f"- 第{item.get('round_no')}轮：{item.get('narrative_summary')}")
        lines.extend(["", "## 关键转折点"])
        for item in report_json.get("key_turning_points", [])[:5]:
            lines.append(f"- 第{item.get('round_no')}轮 `{item.get('event_code')}`: {item.get('title')}")
        lines.extend(["", "## Agent 分析"])
        for item in report_json.get("agent_analysis", [])[:8]:
            lines.append(f"- {item.get('display_name') or item.get('agent_label') or item.get('agent_id')}: {item.get('summary')} ({item.get('selected_action_type')})")
        return "\n".join(lines)

    def _build_chat_prompt(self, report_json: dict, markdown_content: str, message: str) -> str:
        return (
            "你是 Silicon Sandbox 的报告解释助手。"
            "请只基于给定报告和演化摘要回答，不要编造。"
            "如果引用，请尽量提到 round_no 或 event_code。\n\n"
            f"报告JSON:\n{report_json}\n\n"
            f"报告Markdown:\n{markdown_content}\n\n"
            f"用户问题:\n{message}"
        )

    def _build_key_events(self, events: list) -> list[dict]:
        return [
            {
                "event_code": event.event_code,
                "round_no": event.round_no,
                "title": event.title,
                "description": event.description,
            }
            for event in events[:12]
        ]

    def _compact_round_summaries(self, round_summaries: list[dict]) -> list[dict]:
        compact: list[dict] = []
        for item in round_summaries[:4]:
            compact.append(
                {
                    "round_no": item.get("round_no"),
                    "narrative_summary": item.get("narrative_summary"),
                    "graph_judge_source_method": item.get("graph_judge_source_method"),
                    "information_gain": {
                        "new_information_count": ((item.get("information_gain") or {}).get("new_information_count")),
                        "new_entities_detected": ((item.get("information_gain") or {}).get("new_entities_detected")),
                        "new_relations_detected": ((item.get("information_gain") or {}).get("new_relations_detected")),
                    },
                    "interaction_summary": {
                        "session_count": ((item.get("interaction_summary") or {}).get("session_count")),
                        "session_briefs": list(((item.get("interaction_summary") or {}).get("session_briefs") or [])[:3]),
                    },
                }
            )
        return compact

    def _build_agent_analysis(self, summary_json: dict) -> list[dict]:
        agent_analysis = []
        for decision in (summary_json or {}).get("latest_decisions", []):
            agent_analysis.append(
                {
                    "agent_id": decision.get("agent_id"),
                    "display_name": decision.get("display_name"),
                    "agent_label": decision.get("agent_label"),
                    "role_type": decision.get("role_type"),
                    "summary": decision.get("summary"),
                    "selected_action_type": decision.get("selected_action_type"),
                    "rationale": decision.get("rationale"),
                    "priority_score": decision.get("priority_score"),
                    "risk_score": decision.get("risk_score"),
                }
            )
        return agent_analysis

    def _fallback_answer(self, report_json: dict, message: str) -> str:
        latest = report_json.get("executive_summary", {}).get("latest_round_summary") or {}
        if "哪一轮" in message or "转折" in message:
            turning = report_json.get("key_turning_points", [])[:2]
            if turning:
                return "关键转折主要集中在 " + "，".join(
                    f"第{item.get('round_no')}轮的 {item.get('event_code')}" for item in turning
                ) + "。"
        if "agent" in message.lower() or "角色" in message:
            items = report_json.get("agent_analysis", [])[:3]
            if items:
                return "当前最值得关注的角色包括：" + "；".join(
                    f"{item.get('display_name') or item.get('agent_label') or item.get('agent_id')} 采取 {item.get('selected_action_type')}，原因是 {item.get('rationale')}" for item in items
                ) + "。"
        return latest.get("narrative_summary") or report_json.get("executive_summary", {}).get("headline", "当前报告已生成，但暂无更多可解释内容。")

    def _fallback_citations(self, report_json: dict) -> list[dict]:
        citations = list(report_json.get("citation_index", [])[:4])
        if citations:
            return citations
        return [
            {
                "round_no": item.get("round_no"),
                "event_code": item.get("event_code"),
                "title": item.get("title"),
            }
            for item in report_json.get("key_turning_points", [])[:3]
        ]

    def _build_citation_index(self, *, detail: dict, round_summaries: list[dict], graph: dict) -> list[dict]:
        citations: list[dict] = []
        for event in detail.get("events", [])[:10]:
            citations.append(
                {
                    "type": "timeline_event",
                    "round_no": event.round_no,
                    "event_code": event.event_code,
                    "title": event.title,
                }
            )
        for summary in round_summaries[:6]:
            citations.append(
                {
                    "type": "round_summary",
                    "round_no": summary.get("round_no"),
                    "title": summary.get("narrative_summary"),
                    "graph_judge_source_method": summary.get("graph_judge_source_method"),
                }
            )
        graph_explanation = (graph.get("metadata") or {}).get("graph_explanation") or {}
        if graph_explanation:
            citations.append(
                {
                    "type": "graph_explanation",
                    "title": graph_explanation.get("summary"),
                    "details": graph_explanation.get("recent_notes", []),
                }
            )
        return citations

    def _remember_chat(self, cache_key: tuple[str, str, str], value: dict) -> None:
        _REPORT_CHAT_CACHE[cache_key] = value
        _REPORT_CHAT_CACHE.move_to_end(cache_key)
        while len(_REPORT_CHAT_CACHE) > _REPORT_CHAT_CACHE_LIMIT:
            _REPORT_CHAT_CACHE.popitem(last=False)


def _build_simple_pdf(text: str) -> bytes:
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    lines = [line[:100] for line in safe_text.splitlines()[:80]]
    stream_parts = ["BT /F1 12 Tf 40 800 Td"]
    for index, line in enumerate(lines):
        if index:
            stream_parts.append("0 -14 Td")
        stream_parts.append(f"({line or ' '}) Tj")
    stream_parts.append("ET")
    stream = "\n".join(stream_parts).encode("latin-1", errors="replace")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >> endobj\n",
        b"4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
        f"5 0 obj << /Length {len(stream)} >> stream\n".encode("latin-1") + stream + b"\nendstream endobj\n",
    ]
    header = b"%PDF-1.4\n"
    offsets = []
    body = b""
    position = len(header)
    for obj in objects:
        offsets.append(position)
        body += obj
        position += len(obj)
    xref_offset = len(header) + len(body)
    xref = [b"xref\n", f"0 {len(objects) + 1}\n".encode("latin-1"), b"0000000000 65535 f \n"]
    for offset in offsets:
        xref.append(f"{offset:010d} 00000 n \n".encode("latin-1"))
    trailer = f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF".encode("latin-1")
    return header + body + b"".join(xref) + trailer
