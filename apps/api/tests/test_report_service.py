from __future__ import annotations

import unittest
import uuid
from types import SimpleNamespace
from unittest.mock import patch

from app.agents.contracts import ReportAgentAnalysisOutput
from app.agents.contracts import ReportAgentAnalysisSectionItem
from app.agents.contracts import ReportExecutiveOutput
from app.agents.contracts import ReportGraphEvolutionOutput
from app.agents.contracts import ReportInteractionAnalysisOutput
from app.agents.contracts import ReportInteractionSessionItem
from app.agents.contracts import ReportInterventionBranchOutput
from app.agents.contracts import ReportRisksSectionOutput
from app.agents.contracts import ReportRoundOverviewItem
from app.agents.contracts import ReportRoundOverviewOutput
from app.agents.contracts import ReportTurningPointItem
from app.agents.contracts import ReportTurningPointsOutput
from app.services.report_service import ReportService


class ReportServiceSectionedLLMTest(unittest.TestCase):
    def _fake_llm_result(self, *, task: str):
        mapping = {
            "report_builder_executive": ReportExecutiveOutput(
                headline="案件演化已形成主要判断",
                summary="多轮交互后，关键嫌疑链已初步成形。",
                risk_notes=["仍存在关键证词缺口"],
            ),
            "report_builder_rounds": ReportRoundOverviewOutput(
                overall_pattern="调查从线索收集进入关系收敛阶段。",
                rounds=[
                    ReportRoundOverviewItem(
                        round_no=1,
                        summary="各角色开始交换初始信息。",
                        information_gain_summary="出现第一批关系线索。",
                        notable_interactions=["调查者向证人发起试探"],
                    )
                ],
            ),
            "report_builder_turning_points": ReportTurningPointsOutput(
                turning_points=[
                    ReportTurningPointItem(
                        round_no=1,
                        event_code="sim_01",
                        title="证人首次指认关键人物",
                        description="证词使嫌疑范围明显收缩。",
                        significance="改变了后续调查优先级。",
                    )
                ],
            ),
            "report_builder_agents": ReportAgentAnalysisOutput(
                agents=[
                    ReportAgentAnalysisSectionItem(
                        agent_id="agent-1",
                        display_name="调查者甲",
                        role_type="investigator",
                        summary="持续围绕关键证词推进调查。",
                        motivation="希望快速锁定核心嫌疑人。",
                        influence="推动了关系图谱收敛。",
                        selected_action_type="collect",
                        risk_note="过度聚焦单一嫌疑人。",
                    )
                ],
            ),
            "report_builder_graph": ReportGraphEvolutionOutput(
                summary="图谱从松散关系逐步收束到核心嫌疑链。",
                node_change_summary="新增线索节点较少，但关键人物关系被强化。",
                edge_change_summary="嫌疑与接触关系更集中。",
                key_patterns=["调查者与嫌疑人的路径明显缩短"],
            ),
            "report_builder_interactions": ReportInteractionAnalysisOutput(
                summary="多方交流集中围绕证词真实性展开。",
                notable_sessions=[
                    ReportInteractionSessionItem(
                        round_no=1,
                        session_type="group_discussion",
                        summary="多名角色围绕同一证词展开质疑。",
                        implications="触发后续的核验行为。",
                    )
                ],
            ),
            "report_builder_branches": ReportInterventionBranchOutput(
                summary="当前 run 无明显分支分化，干预较少。",
                implications=["后续可通过定向干预观察叙事偏移"],
            ),
            "report_builder_risks": ReportRisksSectionOutput(
                top_risks=["证词链仍可能被误导信息污染"],
                uncertainties=["关键时间点仍缺乏外部验证"],
                next_questions=["谁最早接触到核心线索？"],
            ),
        }
        parsed = mapping[task]
        return SimpleNamespace(parsed=parsed, raw_content="{}", raw_json_text="{}")

    def test_build_report_json_uses_sectioned_llm_outputs(self) -> None:
        service = ReportService(SimpleNamespace())
        project = SimpleNamespace(
            id=uuid.uuid4(),
            name="Demo Project",
            scenario_type="case_reasoning",
        )
        run = SimpleNamespace(
            id=uuid.uuid4(),
            run_name="Run 1",
            current_round=2,
            max_rounds=2,
            scenario_type="case_reasoning",
            scenario_id=uuid.uuid4(),
            scenario_version_no=3,
            config_json={"scenario_snapshot_summary": {"display_name": "Case"}},
            summary_json={
                "decision_source_counts": {"real_llm": 2},
                "llm_usage": {"plan": "real_llm"},
                "latest_decisions": [
                    {
                        "agent_id": "agent-1",
                        "display_name": "调查者甲",
                        "agent_label": "调查者甲（investigator）",
                        "role_type": "investigator",
                        "summary": "推进调查。",
                        "selected_action_type": "collect",
                        "rationale": "因为证据不足。",
                        "priority_score": 0.8,
                        "risk_score": 0.2,
                    }
                ],
            },
        )
        detail = {
            "events": [
                SimpleNamespace(
                    event_code="sim_01",
                    round_no=1,
                    title="发现线索",
                    description="发现了关键证词。",
                )
            ]
        }
        graph = {
            "metadata": {"graph_mode": "dynamic", "graph_explanation": {"summary": "图谱关系趋于收敛。"}},
            "stats": {"node_count": 5, "edge_count": 4},
        }
        round_summaries = [
            {
                "round_no": 1,
                "narrative_summary": "第1轮完成信息交换。",
                "graph_judge_source_method": "real_llm_graph_judge",
                "information_gain": {
                    "new_information_count": 2,
                    "new_entities_detected": 0,
                    "new_relations_detected": 1,
                },
                "interaction_summary": {
                    "session_count": 1,
                    "session_briefs": [{"session_type": "group_discussion", "summary": "围绕证词争论"}],
                },
            }
        ]

        with (
            patch("app.services.report_service.invoke_structured_json_with_raw", side_effect=lambda model_cls, prompt, **kwargs: self._fake_llm_result(task=kwargs["task"])),
            patch("app.services.report_service.build_provider_metadata", side_effect=lambda task, **kwargs: {"provider": "volcengine", "model": f"{task}-model", "policy_code": f"{task}-policy"}),
        ):
            report_json = service._build_report_json(
                project=project,
                run=run,
                detail=detail,
                graph=graph,
                round_summaries=round_summaries,
                branches=[],
                interventions=[],
                project_id=project.id,
                mode="fast",
            )

        self.assertEqual(report_json["report_source_method"], "real_llm_sectioned_report_builder")
        self.assertEqual(report_json["executive_summary"]["headline"], "案件演化已形成主要判断")
        self.assertEqual(report_json["round_overview"][0]["summary"], "各角色开始交换初始信息。")
        self.assertEqual(report_json["key_turning_points"][0]["event_code"], "sim_01")
        self.assertEqual(report_json["agent_analysis"][0]["display_name"], "调查者甲")
        self.assertEqual(report_json["graph_evolution_analysis"]["summary"], "图谱从松散关系逐步收束到核心嫌疑链。")
        self.assertEqual(report_json["interaction_analysis"]["summary"], "多方交流集中围绕证词真实性展开。")
        self.assertEqual(report_json["intervention_branch_analysis"]["summary"], "当前 run 无明显分支分化，干预较少。")
        self.assertEqual(report_json["risks_uncertainties"]["top_risks"][0], "证词链仍可能被误导信息污染")
        self.assertEqual(len(report_json["generation_metrics"]["sections"]), 8)

