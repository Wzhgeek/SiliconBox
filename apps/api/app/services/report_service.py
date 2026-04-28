from __future__ import annotations

import logging
from collections import OrderedDict
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from time import perf_counter
import uuid

from sqlalchemy.orm import Session

from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import get_agent_llm
from app.agents.llm_client import invoke_text_with_trace
from app.agents.llm_client import iter_text_stream_with_trace
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.contracts import ReportAgentAnalysisOutput
from app.agents.contracts import ReportBuilderOutput
from app.agents.contracts import ReportExecutiveOutput
from app.agents.contracts import ReportGraphEvolutionOutput
from app.agents.contracts import ReportInteractionAnalysisOutput
from app.agents.contracts import ReportInterventionBranchOutput
from app.agents.contracts import ReportRisksSectionOutput
from app.agents.contracts import ReportRoundOverviewOutput
from app.agents.contracts import ReportTurningPointsOutput
from app.agents.prompts import build_report_agent_analysis_prompt
from app.agents.prompts import build_report_builder_prompt
from app.agents.prompts import build_report_executive_prompt
from app.agents.prompts import build_report_graph_evolution_prompt
from app.agents.prompts import build_report_interaction_analysis_prompt
from app.agents.prompts import build_report_intervention_branch_prompt
from app.agents.prompts import build_report_risks_prompt
from app.agents.prompts import build_report_round_overview_prompt
from app.agents.prompts import build_report_turning_points_prompt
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

logger = logging.getLogger(__name__)

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    from reportlab.pdfgen import canvas

    _HAS_REPORTLAB = True
except Exception:  # pragma: no cover - runtime optional dependency
    A4 = None
    canvas = None
    pdfmetrics = None
    UnicodeCIDFont = None
    _HAS_REPORTLAB = False


_REPORT_CHAT_CACHE: OrderedDict[tuple[str, str, str], dict] = OrderedDict()
_REPORT_CHAT_CACHE_LIMIT = 128
_REPORT_TYPE_TO_STORAGE = {
    "simple": "simple",
    "detailed": "detailed",
}
_REPORT_TYPE_ALIASES = {
    "simple": "simple",
    "summary": "simple",
    "detailed": "detailed",
    "causal": "detailed",
    "branch_compare": "detailed",
    "intervention": "detailed",
}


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
        report_type = self._normalize_report_type(getattr(payload, "report_type", None))
        if report_type == "detailed":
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
                report_type=report_type,
            )
        else:
            report_json = self._build_simple_report_json(
                project=project,
                run=run,
                detail=simulation_detail,
                graph=graph.model_dump(),
                round_summaries=round_summaries,
                branches=branches,
                interventions=interventions,
                project_id=project_id,
                mode=mode,
                report_type=report_type,
            )
        report_json.setdefault("presentation", {})
        report_json["presentation"]["report_type"] = report_type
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
            report_type=self._to_storage_report_type(report_type),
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

    @staticmethod
    def _normalize_report_type(value: str | None) -> str:
        normalized = str(value or "simple").strip().lower()
        return _REPORT_TYPE_ALIASES.get(normalized, "simple")

    @staticmethod
    def _to_storage_report_type(report_type: str) -> str:
        return _REPORT_TYPE_TO_STORAGE.get(report_type, "simple")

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
                logger.warning(
                    "LLM report chat failed for report_id=%s, falling back to rule-based chat",
                    report.id,
                )
        result = {
            "answer": self._fallback_answer(report.report_json, message),
            "citations": self._fallback_citations(report.report_json),
            "source_method": "rule_report_chat",
        }
        self._remember_chat(cache_key, result)
        return result

    def iter_chat_stream(
        self, *, project_id: uuid.UUID, report_id: uuid.UUID, message: str, mode: str | None = None
    ) -> Iterator[dict]:
        """SSE 用：先按 token 增量输出 answer，最后一条 type=done 含 citations。"""
        report = self.get(project_id=project_id, report_id=report_id)
        llm = get_agent_llm("report_chat", project_id=project_id, mode=mode)
        prompt = self._build_chat_prompt(report.report_json, report.markdown_content or "", message)
        if llm is not None:
            try:
                for piece in iter_text_stream_with_trace(
                    prompt, task="report_chat", project_id=project_id, mode=mode
                ):
                    yield {"type": "token", "text": piece}
                yield {
                    "type": "done",
                    "citations": self._fallback_citations(report.report_json),
                    "source_method": "llm_report_chat",
                }
                return
            except Exception:
                logger.warning(
                    "LLM report chat stream failed for report_id=%s, falling back to rule-based stream",
                    report.id,
                )
        text = self._fallback_answer(report.report_json, message)
        for ch in text:
            yield {"type": "token", "text": ch}
        yield {
            "type": "done",
            "citations": self._fallback_citations(report.report_json),
            "source_method": "rule_report_chat",
        }

    def render_pdf(self, report_json: dict, markdown_content: str) -> bytes:
        lines = []
        heading = report_json.get("presentation", {}).get("report_heading") or "Report"
        lines.append(str(heading).replace("#", "").strip())
        lines.append("")
        lines.extend((markdown_content or "").splitlines())
        text = "\n".join(lines)
        if _HAS_REPORTLAB:
            return _build_reportlab_pdf(text)
        return _build_simple_pdf(text)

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
        report_type: str = "detailed",
    ) -> dict:
        adapter = get_scenario_adapter(project.scenario_type)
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
        compact_rounds = self._compact_round_summaries(round_summaries)
        compact_agents = self._compact_agent_analysis_inputs(agent_analysis)
        compact_key_events = self._compact_key_events_for_report(key_events)
        compact_graph_summary = self._compact_graph_summary(graph)
        llm_sections, llm_raw_sections, section_metrics = self._build_llm_report_sections(
            project=project,
            run=run,
            compact_round_summaries=compact_rounds,
            key_events=compact_key_events,
            agent_analysis=compact_agents,
            graph_summary=compact_graph_summary,
            branches=branches,
            interventions=interventions,
            project_id=project_id,
            mode=mode,
        )
        latest_round = round_summaries[-1] if round_summaries else None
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
                "headline": llm_sections["executive"]["headline"],
                "summary": llm_sections["executive"]["summary"],
                "latest_round_summary": latest_round,
                "decision_source_counts": (run.summary_json or {}).get("decision_source_counts", {}),
                "llm_usage": (run.summary_json or {}).get("llm_usage", {}),
                "risk_notes": llm_sections["executive"]["risk_notes"],
            },
            "presentation": {
                "adapter_code": adapter.code,
                "report_heading": adapter.report_markdown_heading(project.name),
                "template_version": "llm_sectioned_report_v1",
                "report_type": report_type,
            },
            "report_source_method": "real_llm_sectioned_report_builder",
            "round_overview": llm_sections["round_overview"]["rounds"],
            "key_turning_points": llm_sections["turning_points"]["turning_points"],
            "agent_analysis": self._merge_agent_analysis_with_source(
                llm_sections["agent_analysis"]["agents"],
                agent_analysis,
            ),
            "graph_evolution_analysis": {
                **llm_sections["graph_evolution"],
                "graph_mode": graph.get("metadata", {}).get("graph_mode"),
                "node_count": graph.get("stats", {}).get("node_count", 0),
                "edge_count": graph.get("stats", {}).get("edge_count", 0),
                "graph_explanation": graph.get("metadata", {}).get("graph_explanation", {}),
            },
            "interaction_analysis": {
                **llm_sections["interaction_analysis"],
                "latest_round_interactions": latest_round.get("interaction_summary") if latest_round else {},
                "interaction_session_count": sum(int((item.get("interaction_summary") or {}).get("session_count", 0)) for item in round_summaries),
            },
            "intervention_branch_analysis": {
                **llm_sections["intervention_branch"],
                "branch_count": len(branches),
                "intervention_count": len(interventions),
            },
            "risks_uncertainties": {
                **llm_sections["risks"],
                "latest_risks": [item.get("risk_score") for item in agent_analysis if item.get("risk_score") is not None][:5],
            },
            "evidence_index": key_events,
            "citation_index": citation_index,
            "generation_metrics": {
                "cache_hit": False,
                "provider": "multi_route",
                "model": "sectioned",
                "requested_mode": (mode or "fast"),
                "sections": section_metrics,
            },
            "llm_raw_report": {"sections": llm_raw_sections},
        }

    def _build_simple_report_json(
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
        report_type: str = "simple",
    ) -> dict:
        adapter = get_scenario_adapter(project.scenario_type)
        key_events = self._build_key_events(detail["events"])
        agent_analysis = self._build_agent_analysis(run.summary_json or {})
        citation_index = self._build_citation_index(
            detail=detail,
            round_summaries=round_summaries,
            graph=graph,
        )
        compact_rounds = self._compact_round_summaries(round_summaries)
        compact_key_events = self._compact_key_events_for_report(key_events)
        compact_agents = self._compact_agent_analysis_inputs(agent_analysis)
        compact_graph_summary = self._compact_graph_summary(graph)
        project_payload = {
            "id": str(project.id),
            "name": project.name,
            "scenario_type": project.scenario_type,
        }
        run_payload = {
            "id": str(run.id),
            "run_name": run.run_name,
            "current_round": run.current_round,
            "max_rounds": run.max_rounds,
        }
        latest_round = round_summaries[-1] if round_summaries else None

        try:
            llm_result = invoke_structured_json_with_raw(
                ReportBuilderOutput,
                build_report_builder_prompt(
                    project=project_payload,
                    run=run_payload,
                    round_summaries=compact_rounds,
                    key_events=compact_key_events,
                    agent_analysis=compact_agents,
                    graph_summary=compact_graph_summary,
                    branch_count=len(branches),
                    intervention_count=len(interventions),
                ),
                task="report_builder",
                project_id=project_id,
                mode=mode,
            )
            parsed = llm_result.parsed.model_dump()
            provider_meta = build_provider_metadata("report_builder", project_id=project_id, mode=mode)
            source_method = "real_llm_single_pass_report_builder"
            raw_report = {
                **provider_meta,
                "raw_content": llm_result.raw_content,
                "raw_json_text": llm_result.raw_json_text,
            }
        except Exception:
            parsed = self._build_simple_report_fallback(
                round_summaries=compact_rounds,
                key_events=compact_key_events,
                agent_analysis=compact_agents,
            )
            provider_meta = {"provider": "fallback", "model": "template", "mode": mode or "fast"}
            source_method = "template_single_pass_report_builder"
            raw_report = {"fallback": True}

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
                "headline": parsed.get("headline") or "推演已完成",
                "summary": latest_round.get("narrative_summary") if latest_round and not parsed.get("headline") else "",
                "latest_round_summary": parsed.get("latest_round_summary") or latest_round or {},
            },
            "presentation": {
                "adapter_code": adapter.code,
                "report_heading": adapter.report_markdown_heading(project.name),
                "template_version": "llm_single_pass_report_v1",
                "report_type": report_type,
            },
            "report_source_method": source_method,
            "key_turning_points": [
                {
                    "round_no": item.get("round_no"),
                    "event_code": item.get("event_code"),
                    "title": item.get("title"),
                    "description": item.get("description"),
                }
                for item in parsed.get("key_turning_points", [])
            ],
            "agent_analysis": [
                {
                    "agent_id": item.get("agent_id"),
                    "summary": item.get("summary"),
                    "selected_action_type": item.get("selected_action_type"),
                    "rationale": item.get("rationale"),
                    "priority_score": item.get("priority_score"),
                    "risk_score": item.get("risk_score"),
                }
                for item in parsed.get("agent_analysis", [])
            ],
            "risks_uncertainties": parsed.get("risks_uncertainties", {}),
            "evidence_index": key_events,
            "citation_index": citation_index,
            "generation_metrics": {
                "cache_hit": False,
                "provider": provider_meta.get("provider"),
                "model": provider_meta.get("model"),
                "requested_mode": (mode or "fast"),
                "report_type": report_type,
                "strategy": "single_pass",
            },
            "llm_raw_report": raw_report,
        }

    def _build_simple_report_fallback(
        self,
        *,
        round_summaries: list[dict],
        key_events: list[dict],
        agent_analysis: list[dict],
    ) -> dict:
        latest_round = round_summaries[-1] if round_summaries else {}
        return {
            "headline": latest_round.get("narrative_summary") or "推演已完成",
            "latest_round_summary": latest_round,
            "key_turning_points": [
                {
                    "round_no": item.get("round_no"),
                    "event_code": item.get("event_code"),
                    "title": item.get("title"),
                    "description": item.get("description"),
                }
                for item in key_events[:3]
            ],
            "agent_analysis": [
                {
                    "agent_id": item.get("agent_id"),
                    "summary": item.get("summary") or item.get("selected_action_summary") or "",
                    "selected_action_type": item.get("selected_action_type"),
                    "rationale": item.get("rationale"),
                    "priority_score": item.get("priority_score"),
                    "risk_score": item.get("risk_score"),
                }
                for item in agent_analysis[:3]
            ],
            "risks_uncertainties": {
                "latest_risks": [item.get("risk_score") for item in agent_analysis if item.get("risk_score") is not None][:5],
                "notes": [item.get("summary") for item in agent_analysis[:3] if item.get("summary")],
            },
        }

    def _build_markdown(self, report_json: dict) -> str:
        template_version = str((report_json.get("presentation") or {}).get("template_version") or "")
        if template_version == "llm_single_pass_report_v1":
            lines = [
                report_json.get("presentation", {}).get("report_heading") or f"# {report_json.get('project', {}).get('name', '项目')} 报告",
                "",
                "## 摘要",
                report_json.get("executive_summary", {}).get("headline") or "",
                "",
            ]
            summary = (
                report_json.get("executive_summary", {}).get("summary")
                or (report_json.get("executive_summary", {}).get("latest_round_summary") or {}).get("narrative_summary")
                or ""
            )
            if summary:
                lines.extend([summary, ""])
            lines.extend(["## 关键变化"])
            for item in report_json.get("key_turning_points", [])[:3]:
                lines.append(f"- 第{item.get('round_no') or '-'}轮：{item.get('title')}")
                if item.get("description"):
                    lines.append(f"  {item.get('description')}")
            lines.extend(["", "## 关键角色"])
            for item in report_json.get("agent_analysis", [])[:4]:
                lines.append(f"- {item.get('agent_id')}: {item.get('summary')}")
            notes = (report_json.get("risks_uncertainties") or {}).get("notes") or []
            if notes:
                lines.extend(["", "## 风险提示"])
                for note in notes[:4]:
                    lines.append(f"- {note}")
            return "\n".join(lines)

        lines = [
            report_json.get("presentation", {}).get("report_heading") or f"# {report_json.get('project', {}).get('name', '项目')} 报告",
            "",
            "## 执行摘要",
            report_json.get("executive_summary", {}).get("headline") or "",
            "",
            report_json["executive_summary"].get("summary") or "",
            "",
            "## 轮次概览",
        ]
        for item in report_json.get("round_overview", [])[:6]:
            lines.append(f"- 第{item.get('round_no')}轮：{item.get('summary')}")
            if item.get("information_gain_summary"):
                lines.append(f"  信息增益：{item.get('information_gain_summary')}")
            for note in item.get("notable_interactions", [])[:3]:
                lines.append(f"  互动：{note}")
        lines.extend(["", "## 关键转折点"])
        for item in report_json.get("key_turning_points", [])[:5]:
            lines.append(f"- 第{item.get('round_no')}轮 `{item.get('event_code')}`: {item.get('title')} - {item.get('significance')}")
        lines.extend(["", "## Agent 分析"])
        for item in report_json.get("agent_analysis", [])[:8]:
            lines.append(f"- {item.get('display_name') or item.get('agent_label') or item.get('agent_id')}: {item.get('summary')} ({item.get('selected_action_type')})")
            if item.get("motivation"):
                lines.append(f"  动机：{item.get('motivation')}")
            if item.get("influence"):
                lines.append(f"  影响：{item.get('influence')}")
        lines.extend(
            [
                "",
                "## 图谱演化",
                report_json.get("graph_evolution_analysis", {}).get("summary") or "",
                "",
                "## 交互分析",
                report_json.get("interaction_analysis", {}).get("summary") or "",
                "",
                "## 干预与分支",
                report_json.get("intervention_branch_analysis", {}).get("summary") or "",
                "",
                "## 风险与不确定性",
            ]
        )
        for risk in report_json.get("risks_uncertainties", {}).get("top_risks", [])[:6]:
            lines.append(f"- 风险：{risk}")
        for item in report_json.get("risks_uncertainties", {}).get("uncertainties", [])[:6]:
            lines.append(f"- 不确定性：{item}")
        for item in report_json.get("risks_uncertainties", {}).get("next_questions", [])[:6]:
            lines.append(f"- 后续问题：{item}")
        return "\n".join(lines)

    def _build_llm_report_sections(
        self,
        *,
        project,
        run,
        compact_round_summaries: list[dict],
        key_events: list[dict],
        agent_analysis: list[dict],
        graph_summary: dict,
        branches: list,
        interventions: list,
        project_id: uuid.UUID,
        mode: str | None,
    ) -> tuple[dict[str, dict], dict[str, dict], list[dict]]:
        project_payload = {
            "id": str(project.id),
            "name": project.name,
            "scenario_type": project.scenario_type,
        }
        run_payload = {
            "id": str(run.id),
            "run_name": run.run_name,
            "current_round": run.current_round,
            "max_rounds": run.max_rounds,
        }
        section_specs = [
            (
                "executive",
                "report_builder_executive",
                ReportExecutiveOutput,
                build_report_executive_prompt(
                    project=project_payload,
                    run=run_payload,
                    round_summaries=compact_round_summaries,
                    key_events=key_events[:3],
                    graph_summary=graph_summary,
                ),
            ),
            (
                "round_overview",
                "report_builder_rounds",
                ReportRoundOverviewOutput,
                build_report_round_overview_prompt(
                    project=project_payload,
                    run=run_payload,
                    round_summaries=compact_round_summaries,
                ),
            ),
            (
                "turning_points",
                "report_builder_turning_points",
                ReportTurningPointsOutput,
                build_report_turning_points_prompt(
                    project=project_payload,
                    run=run_payload,
                    round_summaries=compact_round_summaries,
                    key_events=key_events[:6],
                ),
            ),
            (
                "agent_analysis",
                "report_builder_agents",
                ReportAgentAnalysisOutput,
                build_report_agent_analysis_prompt(
                    project=project_payload,
                    run=run_payload,
                    agent_analysis=agent_analysis[:8],
                ),
            ),
            (
                "graph_evolution",
                "report_builder_graph",
                ReportGraphEvolutionOutput,
                build_report_graph_evolution_prompt(
                    project=project_payload,
                    run=run_payload,
                    graph_summary=graph_summary,
                    round_summaries=compact_round_summaries,
                ),
            ),
            (
                "interaction_analysis",
                "report_builder_interactions",
                ReportInteractionAnalysisOutput,
                build_report_interaction_analysis_prompt(
                    project=project_payload,
                    run=run_payload,
                    round_summaries=compact_round_summaries,
                ),
            ),
            (
                "intervention_branch",
                "report_builder_branches",
                ReportInterventionBranchOutput,
                build_report_intervention_branch_prompt(
                    project=project_payload,
                    run=run_payload,
                    branches=self._serialize_branch_like(branches),
                    interventions=self._serialize_branch_like(interventions),
                ),
            ),
            (
                "risks",
                "report_builder_risks",
                ReportRisksSectionOutput,
                build_report_risks_prompt(
                    project=project_payload,
                    run=run_payload,
                    round_summaries=compact_round_summaries,
                    agent_analysis=agent_analysis[:6],
                    graph_summary=graph_summary,
                ),
            ),
        ]

        sections: dict[str, dict] = {}
        raw_sections: dict[str, dict] = {}
        metrics: list[dict] = []
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {
                executor.submit(
                    self._generate_report_section,
                    section_name=section_name,
                    task=task,
                    model_cls=model_cls,
                    prompt=prompt,
                    project_id=project_id,
                    requested_mode=mode,
                ): section_name
                for section_name, task, model_cls, prompt in section_specs
            }
            for future, section_name in ((future, futures[future]) for future in futures):
                parsed, raw, metric = future.result()
                sections[section_name] = parsed
                raw_sections[section_name] = raw
                metrics.append(metric)
        return sections, raw_sections, metrics

    def _generate_report_section(
        self,
        *,
        section_name: str,
        task: str,
        model_cls,
        prompt: str,
        project_id: uuid.UUID,
        requested_mode: str | None,
    ) -> tuple[dict, dict, dict]:
        last_error: Exception | None = None
        for candidate_mode in self._report_section_modes(requested_mode):
            try:
                result = invoke_structured_json_with_raw(
                    model_cls,
                    prompt,
                    task=task,
                    project_id=project_id,
                    mode=candidate_mode,
                )
                metadata = build_provider_metadata(task, project_id=project_id, mode=candidate_mode)
                return (
                    result.parsed.model_dump(),
                    {
                        **metadata,
                        "raw_content": result.raw_content,
                        "raw_json_text": result.raw_json_text,
                    },
                    {
                        "section": section_name,
                        "task": task,
                        "mode": candidate_mode,
                        "provider": metadata.get("provider"),
                        "model": metadata.get("model"),
                        "policy_code": metadata.get("policy_code"),
                    },
                )
            except Exception as exc:  # noqa: PERF203
                last_error = exc
        logger.warning(
            "Report section %s failed after all retry modes: %s",
            section_name, last_error,
        )
        fallback = _section_fallback(section_name)
        return (
            fallback,
            {"provider": "fallback", "model": "template", "mode": "fallback", "error": str(last_error or "")},
            {"section": section_name, "task": task, "mode": "fallback", "error": type(last_error).__name__ if last_error else "unknown"},
        )

    def _report_section_modes(self, requested_mode: str | None) -> list[str]:
        normalized_requested = (requested_mode or "fast").strip() or "fast"
        modes = [normalized_requested]
        if normalized_requested == "fast":
            modes.append("balanced")
        elif normalized_requested == "balanced":
            modes.append("deep")
        deduped: list[str] = []
        for item in modes:
            normalized = (item or "").strip() or normalized_requested
            if normalized not in deduped:
                deduped.append(normalized)
        return deduped

    def _compact_graph_summary(self, graph: dict) -> dict:
        return {
            "metadata": {
                "graph_mode": graph.get("metadata", {}).get("graph_mode"),
                "requested_round_no": graph.get("metadata", {}).get("requested_round_no"),
                "graph_explanation": (graph.get("metadata", {}).get("graph_explanation") or {}).get("summary"),
            },
            "stats": graph.get("stats", {}),
        }

    def _merge_agent_analysis_with_source(self, llm_agents: list[dict], source_agents: list[dict]) -> list[dict]:
        source_by_id = {str(item.get("agent_id")): item for item in source_agents}
        merged: list[dict] = []
        for item in llm_agents:
            source = source_by_id.get(str(item.get("agent_id"))) or {}
            merged.append(
                {
                    **source,
                    **item,
                    "display_name": item.get("display_name") or source.get("display_name"),
                    "agent_label": source.get("agent_label"),
                    "selected_action_type": item.get("selected_action_type") or source.get("selected_action_type"),
                    "rationale": source.get("rationale"),
                    "priority_score": source.get("priority_score"),
                    "risk_score": source.get("risk_score"),
                }
            )
        return merged

    def _serialize_branch_like(self, items: list) -> list[dict]:
        serialized: list[dict] = []
        for item in items[:8]:
            serialized.append(
                {
                    "id": str(getattr(item, "id", "")) or None,
                    "name": getattr(item, "name", None),
                    "title": getattr(item, "title", None),
                    "branch_name": getattr(item, "branch_name", None),
                    "status": getattr(item, "status", None),
                    "summary_json": getattr(item, "summary_json", None),
                }
            )
        return serialized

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

    def _compact_key_events_for_report(self, key_events: list[dict]) -> list[dict]:
        compact: list[dict] = []
        for item in key_events[:4]:
            compact.append(
                {
                    "event_code": item.get("event_code"),
                    "round_no": item.get("round_no"),
                    "title": str(item.get("title") or "")[:100],
                    "description": str(item.get("description") or "")[:120],
                }
            )
        return compact

    def _compact_round_summaries(self, round_summaries: list[dict]) -> list[dict]:
        compact: list[dict] = []
        for item in round_summaries[:3]:
            interaction_summary = item.get("interaction_summary") or {}
            information_gain = item.get("information_gain") or {}
            compact.append(
                {
                    "round_no": item.get("round_no"),
                    "narrative_summary": str(item.get("narrative_summary") or "")[:180],
                    "graph_judge_source_method": item.get("graph_judge_source_method"),
                    "information_gain": {
                        "new_information_count": information_gain.get("new_information_count"),
                        "new_entities_detected": information_gain.get("new_entities_detected"),
                        "new_relations_detected": information_gain.get("new_relations_detected"),
                    },
                    "interaction_summary": {
                        "session_count": interaction_summary.get("session_count"),
                        "session_types": list((interaction_summary.get("session_types") or [])[:2]),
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

    def _compact_agent_analysis_inputs(self, agent_analysis: list[dict]) -> list[dict]:
        compact: list[dict] = []
        for item in agent_analysis[:4]:
            compact.append(
                {
                    "agent_id": item.get("agent_id"),
                    "display_name": item.get("display_name"),
                    "role_type": item.get("role_type"),
                    "summary": str(item.get("summary") or "")[:160],
                    "selected_action_type": item.get("selected_action_type"),
                    "risk_score": item.get("risk_score"),
                }
            )
        return compact

    def _fallback_answer(self, report_json: dict, message: str) -> str:
        latest = report_json.get("executive_summary", {}).get("latest_round_summary") or {}
        if "哪一轮" in message or "转折" in message:
            turning = report_json.get("key_turning_points", [])[:2]
            if turning:
                return "关键转折主要集中在 " + "，".join(
                    f"第{item.get('round_no') or '—'}轮的 {item.get('event_code') or '—'}" for item in turning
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


def _build_reportlab_pdf(text: str) -> bytes:
    assert _HAS_REPORTLAB and canvas is not None and A4 is not None and pdfmetrics is not None and UnicodeCIDFont is not None

    buffer = BytesIO()
    page_width, page_height = A4
    left_margin = 48
    right_margin = 48
    top_margin = 54
    bottom_margin = 42
    line_height = 16
    content_width = page_width - left_margin - right_margin
    font_name = "STSong-Light"

    try:
        pdfmetrics.getFont(font_name)
    except KeyError:
        pdfmetrics.registerFont(UnicodeCIDFont(font_name))

    pdf = canvas.Canvas(buffer, pagesize=A4)
    pdf.setTitle("Silicon Sandbox Report")
    pdf.setAuthor("Silicon Sandbox")
    pdf.setSubject("Simulation Report")

    y = page_height - top_margin
    for raw_line in _normalize_pdf_lines(text):
        wrapped_lines = _wrap_pdf_line(raw_line, content_width, font_name, 11)
        if not wrapped_lines:
            wrapped_lines = [""]
        for line in wrapped_lines:
            if y <= bottom_margin:
                pdf.showPage()
                y = page_height - top_margin
            pdf.setFont(font_name, 11)
            pdf.drawString(left_margin, y, line)
            y -= line_height

    pdf.save()
    return buffer.getvalue()


def _normalize_pdf_lines(text: str) -> list[str]:
    lines: list[str] = []
    for line in (text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        cleaned = line.expandtabs(2).strip("\u0000")
        lines.append(cleaned)
    return lines


def _wrap_pdf_line(line: str, max_width: float, font_name: str, font_size: int) -> list[str]:
    if not line:
        return [""]
    words = line.split(" ")
    if len(words) == 1:
        return _wrap_by_characters(line, max_width, font_name, font_size)

    out: list[str] = []
    current = words[0]
    for word in words[1:]:
        candidate = f"{current} {word}"
        if pdfmetrics.stringWidth(candidate, font_name, font_size) <= max_width:
            current = candidate
            continue
        out.extend(_wrap_by_characters(current, max_width, font_name, font_size))
        current = word
    out.extend(_wrap_by_characters(current, max_width, font_name, font_size))
    return out


def _wrap_by_characters(text: str, max_width: float, font_name: str, font_size: int) -> list[str]:
    out: list[str] = []
    current = ""
    for ch in text:
        candidate = f"{current}{ch}"
        if current and pdfmetrics.stringWidth(candidate, font_name, font_size) > max_width:
            out.append(current)
            current = ch
        else:
            current = candidate
    if current or not out:
        out.append(current)
    return out


def _section_fallback(section_name: str) -> dict:
    """Return an empty-but-shaped fallback dict when an LLM section fails."""
    fallbacks: dict[str, dict] = {
        "executive": {"headline": "报告生成中部分章节未完成", "summary": "", "risk_notes": []},
        "round_overview": {"rounds": []},
        "turning_points": {"turning_points": []},
        "agent_analysis": {"agents": []},
        "graph_evolution": {"summary": "", "details": []},
        "interaction_analysis": {"summary": "", "details": []},
        "intervention_branch": {"summary": "", "branch_count": 0, "interventions": []},
        "risks": {"top_risks": [], "uncertainties": [], "next_questions": []},
    }
    return fallbacks.get(section_name, {"summary": "", "details": []})
