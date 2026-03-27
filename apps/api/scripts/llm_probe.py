from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.contracts import CombinedDecisionOutput
from app.agents.contracts import ReportBuilderOutput
from app.agents.llm_client import build_provider_metadata
from app.agents.llm_client import invoke_structured_json_with_raw
from app.agents.prompts import build_combined_decision_prompt
from app.agents.prompts import build_report_builder_prompt
from app.extractors.llm import LLMExtractor


def main() -> None:
    results: dict[str, object] = {
        "provider_extract": build_provider_metadata("extract"),
        "provider_simulation": build_provider_metadata("simulation_decision"),
        "provider_report": build_provider_metadata("report_builder"),
    }

    try:
        extract_result = LLMExtractor().extract(
            scenario_type="case_reasoning",
            documents=[
                {
                    "id": "doc-1",
                    "name": "sample.md",
                    "file_type": "md",
                    "content_text": (
                        "林某于22时40分失踪。周老师与李某曾因采购单据争执。"
                        "证人王某听到争吵并看到深灰色车辆。"
                    ),
                    "meta_json": {},
                }
            ],
        )
        results["extract"] = {
            "source_method": extract_result.get("meta", {}).get("source_method"),
            "counts": {
                "entities": len(extract_result.get("entities", [])),
                "relationships": len(extract_result.get("relationships", [])),
                "timeline_events": len(extract_result.get("timeline_events", [])),
            },
            "llm_meta": extract_result.get("meta", {}).get("llm"),
            "llm_error": extract_result.get("meta", {}).get("llm_error"),
        }
    except Exception as exc:
        results["extract"] = {"error": f"{type(exc).__name__}: {exc}"}

    agent_context = {
        "agent_id": "agent-1",
        "entity_id": "entity-1",
        "role_type": "investigator",
        "goals": ["identify culprit", "verify timeline"],
        "beliefs": ["someone hid evidence"],
        "traits": ["cautious"],
        "knowledge_scope": ["timeline", "evidence"],
        "relations": [{"target": "entity-2", "relation_type": "suspects"}],
        "action_space": ["collect", "verify", "question"],
        "persona": {"style": "calm", "private_truth": None},
        "memory_trace": {
            "selected_action": "verify",
            "last_actions": ["verify"],
            "recent_event_titles": ["证人补充证词"],
        },
        "observation": {
            "round_no": 1,
            "visible_events": [{"title": "证人补充证词", "description": "证人称22时45分附近听到争吵"}],
            "known_entities": [{"id": "entity-2", "name": "周老师"}],
            "known_relations": [{"source": "entity-1", "target": "entity-2", "type": "suspects"}],
            "graph_neighbors": [{"id": "entity-2", "label": "周老师", "type": "person"}],
            "local_metrics": {"investigation_progress": 0.3, "tension_level": 0.4},
            "intervention_hints": [],
        },
    }
    try:
        combined = invoke_structured_json_with_raw(
            CombinedDecisionOutput,
            build_combined_decision_prompt(agent_context),
            task="simulation_decision",
        )
        results["simulation_decision"] = {
            "provider": build_provider_metadata("simulation_decision"),
            "selected_action_type": combined.parsed.selected_action_type,
            "utterance": combined.parsed.utterance,
            "notes": combined.parsed.notes,
        }
    except Exception as exc:
        results["simulation_decision"] = {
            "provider": build_provider_metadata("simulation_decision"),
            "error": f"{type(exc).__name__}: {exc}",
        }

    try:
        report = invoke_structured_json_with_raw(
            ReportBuilderOutput,
            build_report_builder_prompt(
                project={"id": "p1", "name": "test", "scenario_type": "case_reasoning"},
                run={
                    "id": "r1",
                    "run_name": "run",
                    "current_round": 1,
                    "max_rounds": 1,
                    "summary_json": {"decision_source_counts": {"llm_deepseek": 1}},
                },
                round_summaries=[{"round_no": 1, "narrative_summary": "调查者核对了证词并扩大嫌疑范围。"}],
                key_events=[{"event_code": "e1", "round_no": 1, "title": "证人发言", "description": "证人提到争吵和车辆"}],
                agent_analysis=[
                    {
                        "agent_id": "agent-1",
                        "summary": "先核对时间线",
                        "selected_action_type": "verify",
                        "rationale": "证词矛盾",
                        "priority_score": 0.8,
                        "risk_score": 0.2,
                    }
                ],
                graph_summary={"metadata": {"graph_mode": "simulation_run"}, "stats": {"node_count": 5, "edge_count": 4}},
                branch_count=0,
                intervention_count=0,
            ),
            task="report_builder",
        )
        results["report_builder"] = {
            "provider": build_provider_metadata("report_builder"),
            "headline": report.parsed.headline,
        }
    except Exception as exc:
        results["report_builder"] = {
            "provider": build_provider_metadata("report_builder"),
            "error": f"{type(exc).__name__}: {exc}",
        }

    print(json.dumps(results, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
