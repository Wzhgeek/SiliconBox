"""Pure checks for the demo evolution history generated for showcase projects."""

from __future__ import annotations

from datetime import datetime, timezone

from app.services.showcase_catalog import SHOWCASE_CASES, build_showcase_case
from app.services.showcase_evolution import build_showcase_evolution


def test_showcase_evolution_fills_every_round_and_run() -> None:
    for case in SHOWCASE_CASES:
        rowset = build_showcase_case(case)
        rows = build_showcase_evolution(case, rowset, now=datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc))

        assert len(rows["agents"]) == 3, case.level
        assert len(rows["runs"]) == 2, case.level
        assert len(rows["states"]) == 8, case.level
        assert len(rows["events"]) == 8, case.level
        assert len({str(agent.id) for agent in rows["agents"]}) == 3, case.level
        assert all(agent.init_source == "template" for agent in rows["agents"]), case.level
        assert all(
            agent.persona_json["demo_seed"] == "showcase_evolution_demo"
            for agent in rows["agents"]
        ), case.level

        run_names = {item["run"].run_name for item in rows["runs"]}
        assert run_names == {"主推演 · 四轮协同响应", "备选路径 · 约束压力测试"}

        for item in rows["runs"]:
            run = item["run"]
            assert run.status == "success"
            assert run.current_round == run.max_rounds == 4
            assert len(item["states"]) == len(item["events"]) == 4
            assert run.summary_json["seeded_demo"] is True
            assert run.summary_json["seed_source"] == "showcase_evolution_demo"
            assert run.summary_json["total_rounds"] == 4
            assert len(run.summary_json["round_summaries"]) == 4
            assert all(summary["narrative_summary"] for summary in run.summary_json["round_summaries"])

            for round_index, state in enumerate(item["states"], start=1):
                snapshot = state.snapshot_json
                assert state.round_no == round_index
                assert state.state_hash
                assert len(snapshot["agent_states"]) == 3
                assert len(snapshot["agent_cognition_logs"]) == 3
                assert len(snapshot["relationship_deltas"]) == 1
                assert len(snapshot["interaction_sessions"]) == 1

                graph = snapshot["graph_snapshot"]
                assert len(graph["nodes"]) == case.node_count + round_index * 2
                assert len(graph["edges"]) == case.edge_count + round_index * 2
                node_ids = {node["id"] for node in graph["nodes"]}
                assert any(node["id"].endswith(f":r{round_index}:constraint") for node in graph["nodes"])
                assert any(node["id"].endswith(f":r{round_index}:action") for node in graph["nodes"])
                assert snapshot["relationship_deltas"][0]["from_agent_id"] in {str(agent.id) for agent in rows["agents"]}
                assert snapshot["relationship_deltas"][0]["to_entity_id"] in node_ids

            for round_index, event in enumerate(item["events"], start=1):
                assert event.round_no == round_index
                assert event.run_id == run.id
                assert event.event_type == "simulated"
                assert len(event.related_entity_ids) == 4
                assert all(isinstance(value, str) and value for value in event.related_entity_ids)
                assert event.happened_at_label == f"T+{((round_index - 1) * 8):02d}h"


def test_showcase_evolution_has_distinct_primary_and_alternate_stories() -> None:
    case = SHOWCASE_CASES[-1]
    rowset = build_showcase_case(case)
    rows = build_showcase_evolution(case, rowset)
    alternate, primary = rows["runs"]
    assert alternate["run"].created_at < primary["run"].created_at
    assert alternate["run"].id != primary["run"].id
    alt_summaries = [summary["narrative_summary"] for summary in alternate["run"].summary_json["round_summaries"]]
    primary_summaries = [summary["narrative_summary"] for summary in primary["run"].summary_json["round_summaries"]]
    assert alt_summaries != primary_summaries
    assert all(text.strip() for text in [*alt_summaries, *primary_summaries])
