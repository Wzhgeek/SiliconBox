from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.agents.llm_client import get_agent_llm
from app.repositories.branch import list_branches
from app.repositories.branch import list_interventions
from app.repositories.project import get_project
from app.repositories.report import create_report
from app.repositories.report import get_report
from app.repositories.report import list_reports
from app.services.simulation_graph_service import SimulationGraphService
from app.services.simulation_service import SimulationService


class ReportService:
    def __init__(self, db: Session):
        self.db = db

    def create(self, *, project_id: uuid.UUID, payload) -> dict:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        simulation_detail = SimulationService(self.db).get_run_detail(project_id, payload.run_id)
        run = simulation_detail["run"]
        graph = SimulationGraphService(self.db).get_run_graph(project_id, payload.run_id)
        branches = list_branches(self.db, project_id, payload.run_id)
        interventions = list_interventions(self.db, project_id)
        round_summaries = list((run.summary_json or {}).get("round_summaries", []))
        report_json = self._build_report_json(
            project=project,
            run=run,
            detail=simulation_detail,
            graph=graph.model_dump(),
            round_summaries=round_summaries,
            branches=branches,
            interventions=interventions,
        )
        markdown = self._build_markdown(report_json)
        item = create_report(
            self.db,
            project_id=project_id,
            run_id=payload.run_id,
            branch_id=payload.branch_id,
            report_type=payload.report_type,
            title=payload.title or f"{project.name} - {run.run_name} 报告",
            status="ready",
            report_json=report_json,
            markdown_content=markdown,
        )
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

    def chat(self, *, project_id: uuid.UUID, report_id: uuid.UUID, message: str) -> dict:
        report = self.get(project_id=project_id, report_id=report_id)
        llm = get_agent_llm()
        if llm is not None:
            try:
                answer = llm.invoke(self._build_chat_prompt(report.report_json, report.markdown_content or "", message))
                content = answer.content if isinstance(answer.content, str) else str(answer.content)
                return {
                    "answer": content,
                    "citations": self._fallback_citations(report.report_json),
                    "source_method": "llm_report_chat",
                }
            except Exception:
                pass
        return {
            "answer": self._fallback_answer(report.report_json, message),
            "citations": self._fallback_citations(report.report_json),
            "source_method": "rule_report_chat",
        }

    def _build_report_json(self, *, project, run, detail: dict, graph: dict, round_summaries: list[dict], branches: list, interventions: list) -> dict:
        latest_round = round_summaries[-1] if round_summaries else None
        key_events = [
            {
                "event_code": event.event_code,
                "round_no": event.round_no,
                "title": event.title,
                "description": event.description,
            }
            for event in detail["events"][:12]
        ]
        agent_analysis = []
        for decision in (run.summary_json or {}).get("latest_decisions", []):
            agent_analysis.append(
                {
                    "agent_id": decision.get("agent_id"),
                    "summary": decision.get("summary"),
                    "selected_action_type": decision.get("selected_action_type"),
                    "rationale": decision.get("rationale"),
                    "priority_score": decision.get("priority_score"),
                    "risk_score": decision.get("risk_score"),
                }
            )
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
                "headline": f"{run.run_name} 共推进 {run.current_round} 轮，产生 {len(detail['events'])} 个事件。",
                "latest_round_summary": latest_round,
                "decision_source_counts": (run.summary_json or {}).get("decision_source_counts", {}),
                "llm_usage": (run.summary_json or {}).get("llm_usage", {}),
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
            "intervention_branch_analysis": {
                "branch_count": len(branches),
                "intervention_count": len(interventions),
            },
            "risks_uncertainties": {
                "latest_risks": [item.get("risk_score") for item in agent_analysis if item.get("risk_score") is not None][:5],
                "notes": ["报告基于当前模拟状态和图谱快照生成。"],
            },
            "evidence_index": key_events,
        }

    def _build_markdown(self, report_json: dict) -> str:
        lines = [
            f"# {report_json['project']['name']} 报告",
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
            lines.append(f"- {item.get('agent_id')}: {item.get('summary')} ({item.get('selected_action_type')})")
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
                    f"{item.get('agent_id')} 采取 {item.get('selected_action_type')}，原因是 {item.get('rationale')}" for item in items
                ) + "。"
        return latest.get("narrative_summary") or report_json.get("executive_summary", {}).get("headline", "当前报告已生成，但暂无更多可解释内容。")

    def _fallback_citations(self, report_json: dict) -> list[dict]:
        citations = []
        for item in report_json.get("key_turning_points", [])[:3]:
            citations.append(
                {
                    "round_no": item.get("round_no"),
                    "event_code": item.get("event_code"),
                    "title": item.get("title"),
                }
            )
        return citations
