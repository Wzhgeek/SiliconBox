"""Pure unit tests for the Trust snapshot builder and helpers (no database)."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import datetime
from datetime import timedelta
from datetime import timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from app.schemas.trust import TRUST_DISCLAIMER
from app.services.trust_service import TrustNotFoundError
from app.services.trust_service import TrustService
from app.services.trust_service import aggregate_model_calls
from app.services.trust_service import build_trust_snapshot
from app.services.trust_service import collect_event_codes
from app.services.trust_service import compute_config_fingerprint
from app.services.trust_service import has_branch_evidence
from app.services.trust_service import has_generation_metrics
from app.services.trust_service import report_citation_counts
from app.services.trust_service import scenario_snapshot_present

NOW = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
PROJECT_ID = uuid.UUID("00000000-0000-4000-8000-000000000001")
RUN_ID = uuid.UUID("00000000-0000-4000-8000-000000000002")

CHECK_CODES = [
    "config_recorded",
    "scenario_snapshot",
    "state_recorded",
    "timeline",
    "report_evidence",
    "model_attribution",
]


def uid(n: int) -> uuid.UUID:
    return uuid.UUID(int=n)


def make_run(**overrides):
    values = {
        "id": RUN_ID,
        "project_id": PROJECT_ID,
        "parent_run_id": None,
        "based_on_branch_id": None,
        "run_name": "主世界线_v1",
        "scenario_type": "case_reasoning",
        "status": "success",
        "max_rounds": 2,
        "current_round": 2,
        "stop_reason": "completed",
        "scenario_id": None,
        "scenario_version_no": 1,
        "config_json": {
            "scenario_snapshot_summary": {"scenario_type": "case_reasoning"},
            "max_rounds": 2,
        },
        "summary_json": {},
        "created_at": NOW,
        "started_at": NOW,
        "finished_at": NOW,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def make_state(
    state_id,
    round_no=1,
    state_hash="hash-1",
    created_at=NOW,
    is_checkpoint=True,
):
    return SimpleNamespace(
        id=state_id,
        round_no=round_no,
        state_hash=state_hash,
        created_at=created_at,
        is_checkpoint=is_checkpoint,
    )


def make_event(event_id, event_code, created_at=NOW):
    return SimpleNamespace(
        id=event_id,
        event_code=event_code,
        created_at=created_at,
    )


def make_report(
    report_id,
    citation_index=None,
    *,
    title="报告",
    status="complete",
    report_type="simple",
    with_generation_metrics=True,
    created_at=NOW,
):
    report_json: dict = {
        "citation_index": list(citation_index) if citation_index is not None else []
    }
    if with_generation_metrics:
        report_json["generation_metrics"] = {"report_build_ms": 12}
    return SimpleNamespace(
        id=report_id,
        title=title,
        status=status,
        report_type=report_type,
        report_json=report_json,
        created_at=created_at,
    )


def make_trace(
    *,
    status="ok",
    provider="openai",
    model="gpt-4.1",
    tokens=40,
    fallback_used=False,
    created_at=NOW,
):
    return SimpleNamespace(
        status=status,
        provider_code=provider,
        model_code=model,
        total_tokens=tokens,
        fallback_used=fallback_used,
        created_at=created_at,
    )


def make_branch(
    branch_id,
    *,
    evidence=None,
    probability_score=0.55,
    risk_score=0.6,
    created_at=NOW,
    branch_summary=None,
):
    if branch_summary is None:
        branch_summary = {"evidence": evidence} if evidence is not None else {}
    return SimpleNamespace(
        id=branch_id,
        branch_name="分支",
        probability_score=probability_score,
        risk_score=risk_score,
        branch_summary=branch_summary,
        created_at=created_at,
    )


def complete_kwargs() -> dict:
    return {
        "project_id": PROJECT_ID,
        "run_id": RUN_ID,
        "run": make_run(),
        "world_states": [
            make_state(uid(11), round_no=1, state_hash="hash-1", created_at=NOW),
            make_state(
                uid(12),
                round_no=2,
                state_hash="hash-2",
                created_at=NOW + timedelta(minutes=5),
            ),
        ],
        "timeline_events": [
            make_event(uid(21), "E-1", created_at=NOW),
            make_event(uid(22), "E-2", created_at=NOW + timedelta(minutes=1)),
        ],
        "reports": [
            make_report(
                uid(31),
                [
                    {"type": "timeline_event", "event_code": "E-1"},
                    {"type": "round_summary", "event_code": "E-2"},
                    {"type": "graph_explanation", "event_code": "E-1"},
                ],
                created_at=NOW,
            ),
            make_report(uid(32), [], created_at=NOW + timedelta(minutes=1)),
        ],
        "branches": [
            make_branch(uid(41), evidence=["E-1"], created_at=NOW),
            make_branch(
                uid(42),
                probability_score=None,
                risk_score=None,
                created_at=NOW + timedelta(minutes=1),
            ),
        ],
        "model_traces": [
            make_trace(created_at=NOW),
            make_trace(
                status="error",
                provider="anthropic",
                model="claude",
                tokens=60,
                fallback_used=True,
                created_at=NOW + timedelta(seconds=1),
            ),
        ],
        "input_document_count": 2,
    }


def snapshot_with(**changes):
    kwargs = complete_kwargs()
    kwargs.update(changes)
    kwargs.setdefault("generated_at", NOW)
    return build_trust_snapshot(**kwargs)


# ---------------------------------------------------------------------------
# Config fingerprint
# ---------------------------------------------------------------------------


def test_fingerprint_of_empty_or_missing_config_is_sha256_of_empty_object():
    expected = hashlib.sha256(b"{}").hexdigest()
    assert compute_config_fingerprint(None) == expected
    assert compute_config_fingerprint({}) == expected
    assert compute_config_fingerprint("") == expected
    assert len(expected) == 64


def test_fingerprint_is_key_order_independent_but_value_sensitive():
    first = {"b": [2, {"z": 1, "a": 2}], "a": 1}
    reordered = {"a": 1, "b": [2, {"a": 2, "z": 1}]}
    assert compute_config_fingerprint(first) == compute_config_fingerprint(reordered)
    assert compute_config_fingerprint({"a": 1}) != compute_config_fingerprint({"a": 2})
    assert compute_config_fingerprint({"a": 1}) != compute_config_fingerprint({"a": "1"})


def test_fingerprint_uses_canonical_non_ascii_utf8_json():
    config = {"city": "北京", "label": "café", "nested": {"键": "值"}}
    canonical = json.dumps(
        config, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )
    assert "北京" in canonical
    assert "\\u" not in canonical
    digest = compute_config_fingerprint(config)
    assert digest == hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    ascii_canonical = json.dumps(
        config, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=str
    )
    assert digest != hashlib.sha256(ascii_canonical.encode("utf-8")).hexdigest()


def test_fingerprint_uses_default_str_for_non_json_values():
    when = datetime(2026, 1, 2, 3, 4, 5, tzinfo=timezone.utc)
    config = {"at": when, "amount": Decimal("1.50")}
    canonical = '{"amount":"1.50","at":"2026-01-02 03:04:05+00:00"}'
    assert compute_config_fingerprint(config) == hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()


def test_fingerprint_separators_are_compact_and_unicode_preserved():
    assert compute_config_fingerprint({"名": "值"}) == hashlib.sha256(
        '{"名":"值"}'.encode("utf-8")
    ).hexdigest()


# ---------------------------------------------------------------------------
# Scenario snapshot presence
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        (None, False),
        ({}, False),
        ([], False),
        ("text", False),
        ({"scenario_snapshot_summary": None}, False),
        ({"scenario_snapshot_summary": {}}, False),
        ({"scenario_snapshot_summary": []}, False),
        ({"scenario_snapshot_summary": "   "}, False),
        ({"other": "value"}, False),
        ({"scenario_snapshot_summary": {"scenario_type": "x"}}, True),
        ({"scenario_snapshot_summary": "summary"}, True),
        ({"scenario_snapshot_summary": [1]}, True),
    ],
)
def test_scenario_snapshot_presence(config, expected):
    assert scenario_snapshot_present(config) is expected


# ---------------------------------------------------------------------------
# Empty / complete / partial
# ---------------------------------------------------------------------------


def test_empty_run_is_insufficient_with_all_gaps_and_no_fake_scores():
    snapshot = build_trust_snapshot(
        project_id=PROJECT_ID,
        run_id=RUN_ID,
        run=make_run(config_json=None),
        generated_at=NOW,
    )

    assert snapshot.schema_version == "1.0"
    assert snapshot.disclaimer == TRUST_DISCLAIMER
    assert snapshot.disclaimer == "基于已登记记录，可回到证据、版本与运行记录逐项核对。"
    assert snapshot.generated_at == NOW
    assert snapshot.generated_at.utcoffset() == timedelta(0)

    assert [check.code for check in snapshot.checks] == CHECK_CODES
    assert all(check.status == "fail" for check in snapshot.checks)
    assert [gap.code for gap in snapshot.gaps] == [
        "missing_config",
        "missing_scenario_snapshot",
        "missing_state_records",
        "missing_timeline",
        "missing_report",
        "missing_model_attribution",
    ]
    assert all(gap.title and gap.detail for gap in snapshot.gaps)
    assert all(gap.severity in {"error", "warning", "info"} for gap in snapshot.gaps)

    assert snapshot.completeness.status == "insufficient"
    assert snapshot.completeness.passed == 0
    assert snapshot.completeness.total == 6
    assert snapshot.completeness.label == "0 / 6 项可核对"

    reproducibility = snapshot.reproducibility
    assert reproducibility.config_fingerprint == hashlib.sha256(b"{}").hexdigest()
    assert reproducibility.scenario_snapshot_present is False
    assert reproducibility.world_states == []
    assert reproducibility.model_calls.total == 0
    assert reproducibility.model_calls.succeeded == 0
    assert reproducibility.model_calls.fallback_used == 0
    assert reproducibility.model_calls.providers == []
    assert reproducibility.model_calls.models == []
    assert reproducibility.model_calls.total_tokens == 0
    assert reproducibility.input_document_count == 0
    assert reproducibility.input_document_scope == "project"

    assert snapshot.reports == []
    assert snapshot.branches == []
    assert snapshot.event_count == 0
    assert snapshot.timeline_event_ids == []
    assert snapshot.run.run_name == "主世界线_v1"
    assert snapshot.project_id == PROJECT_ID
    assert snapshot.run_id == RUN_ID


def test_complete_run_is_traced_without_gaps():
    kwargs = complete_kwargs()
    snapshot = build_trust_snapshot(**kwargs, generated_at=NOW)

    assert [check.code for check in snapshot.checks] == CHECK_CODES
    assert all(check.status == "pass" for check in snapshot.checks)
    assert snapshot.gaps == []
    assert snapshot.completeness.status == "traced"
    assert snapshot.completeness.passed == 6
    assert snapshot.completeness.total == 6
    assert snapshot.completeness.label == "6 / 6 项可核对"

    reproducibility = snapshot.reproducibility
    assert reproducibility.config_fingerprint == compute_config_fingerprint(
        kwargs["run"].config_json
    )
    assert reproducibility.scenario_snapshot_present is True
    assert [state.id for state in reproducibility.world_states] == [uid(11), uid(12)]
    assert [state.round_no for state in reproducibility.world_states] == [1, 2]
    assert all(state.state_hash for state in reproducibility.world_states)
    assert all(state.is_checkpoint is True for state in reproducibility.world_states)

    calls = reproducibility.model_calls
    assert calls.total == 2
    assert calls.succeeded == 1
    assert calls.fallback_used == 1
    assert calls.providers == ["anthropic", "openai"]
    assert calls.models == ["claude", "gpt-4.1"]
    assert calls.total_tokens == 100

    # Project-level input context is explicit and not claimed as a frozen run input.
    assert reproducibility.input_document_count == 2
    assert reproducibility.input_document_scope == "project"
    assert "项目" in type(reproducibility).model_fields["input_document_scope"].description

    assert [report.id for report in snapshot.reports] == [uid(31), uid(32)]
    first_report, second_report = snapshot.reports
    assert first_report.citation_count == 3
    assert first_report.event_citations_mapped == 2
    assert first_report.has_generation_metrics is True
    assert first_report.title == "报告"
    assert first_report.status == "complete"
    assert first_report.report_type == "simple"
    assert second_report.citation_count == 0
    assert second_report.event_citations_mapped == 0

    assert [branch.id for branch in snapshot.branches] == [uid(41), uid(42)]
    assert snapshot.branches[0].has_evidence_reference is True
    assert snapshot.branches[0].probability_score == 0.55
    assert snapshot.branches[0].risk_score == 0.6
    assert snapshot.branches[1].has_evidence_reference is False
    assert snapshot.branches[1].probability_score is None
    assert snapshot.branches[1].risk_score is None

    assert snapshot.event_count == 2
    assert snapshot.timeline_event_ids == [uid(21), uid(22)]

    run = snapshot.run
    assert run.run_name == "主世界线_v1"
    assert run.status == "success"
    assert run.scenario_type == "case_reasoning"
    assert run.current_round == 2
    assert run.max_rounds == 2
    assert run.stop_reason == "completed"
    assert run.scenario_version_no == 1
    assert run.scenario_id is None
    assert run.parent_run_id is None
    assert run.based_on_branch_id is None


def test_partial_snapshot_reports_only_the_missing_pieces():
    snapshot = snapshot_with(
        world_states=[],
        timeline_events=[],
        reports=[],
        model_traces=[],
    )
    assert snapshot.completeness.status == "partial"
    assert snapshot.completeness.passed == 2
    assert snapshot.completeness.label == "2 / 6 项可核对"
    statuses = {check.code: check.status for check in snapshot.checks}
    assert statuses["config_recorded"] == "pass"
    assert statuses["scenario_snapshot"] == "pass"
    assert statuses["state_recorded"] == "fail"
    assert statuses["timeline"] == "fail"
    assert statuses["report_evidence"] == "fail"
    assert statuses["model_attribution"] == "fail"
    assert [gap.code for gap in snapshot.gaps] == [
        "missing_state_records",
        "missing_timeline",
        "missing_report",
        "missing_model_attribution",
    ]


def test_config_check_does_not_fail_when_scenario_snapshot_is_missing():
    config = {"max_rounds": 2}
    snapshot = snapshot_with(run=make_run(config_json=config))
    statuses = {check.code: check.status for check in snapshot.checks}
    assert statuses["config_recorded"] == "pass"
    assert statuses["scenario_snapshot"] == "fail"
    assert snapshot.reproducibility.scenario_snapshot_present is False
    assert "missing_scenario_snapshot" in {gap.code for gap in snapshot.gaps}
    assert snapshot.completeness.passed == 5
    assert snapshot.completeness.status == "partial"


# ---------------------------------------------------------------------------
# World-state sorting and hash anchoring
# ---------------------------------------------------------------------------


def test_world_states_sorted_by_round_then_created_at_with_mixed_timezones():
    earlier = datetime(2025, 12, 31, 23, 0, tzinfo=timezone.utc)
    instant_b = datetime(2026, 1, 1, 0, 0)  # naive => UTC
    instant_b_aware = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
    same_instant_as_earlier = datetime(2026, 1, 1, 7, 0, tzinfo=timezone(timedelta(hours=8)))
    round_two_created = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)

    state_a = make_state(uid(11), round_no=2, state_hash="a", created_at=round_two_created)
    state_b = make_state(uid(12), round_no=1, state_hash="b", created_at=instant_b)
    state_c = make_state(uid(10), round_no=1, state_hash="c", created_at=earlier)
    state_d = make_state(
        uid(13), round_no=1, state_hash="d", created_at=same_instant_as_earlier
    )
    state_e = make_state(uid(14), round_no=1, state_hash=None, created_at=None)

    snapshot = snapshot_with(
        world_states=[state_a, state_e, state_b, state_d, state_c]
    )

    # round 1: C and D are the same UTC instant, so id breaks the tie.
    assert [state.id for state in snapshot.reproducibility.world_states] == [
        uid(10),
        uid(13),
        uid(12),
        uid(14),
        uid(11),
    ]
    assert snapshot.reproducibility.world_states[3].state_hash is None
    # state_e has a round of 1 even though it lacks created_at / hash.
    assert [state.round_no for state in snapshot.reproducibility.world_states] == [
        1,
        1,
        1,
        1,
        2,
    ]
    # B (naive) and its aware counterpart represent the same instant; no TypeError.
    assert instant_b.replace(tzinfo=timezone.utc) == instant_b_aware


def test_world_state_hashes_are_normalized_and_unanchored_states_warn_only():
    states = [
        make_state(uid(11), 1, "  hash-1  "),
        make_state(uid(12), 2, "   "),
        make_state(uid(13), 3, None),
    ]
    snapshot = snapshot_with(world_states=states)
    items = snapshot.reproducibility.world_states
    assert items[0].state_hash == "hash-1"
    assert items[1].state_hash is None
    assert items[2].state_hash is None

    check = {c.code: c for c in snapshot.checks}["state_recorded"]
    assert check.status == "warn"
    assert "1 个带 state_hash" in check.detail
    assert snapshot.completeness.status == "partial"
    assert snapshot.completeness.passed == 5
    gap = [g for g in snapshot.gaps if g.code == "state_hash_missing"]
    assert len(gap) == 1
    assert gap[0].severity == "warning"
    assert "2 / 3" in gap[0].detail


def test_state_recorded_passes_only_when_at_least_one_state_and_all_hashed():
    recorded = {c.code: c for c in snapshot_with().checks}["state_recorded"]
    assert recorded.status == "pass"
    assert "未重算内容哈希" in recorded.detail
    assert "未验证前后链接" in recorded.detail
    no_states = snapshot_with(world_states=[])
    assert {c.code: c for c in no_states.checks}["state_recorded"].status == "fail"
    assert "missing_state_records" in {g.code for g in no_states.gaps}
    unhashed = snapshot_with(world_states=[make_state(uid(11), 1, None)])
    assert {c.code: c for c in unhashed.checks}["state_recorded"].status == "warn"
    assert "missing_state_records" not in {g.code for g in unhashed.gaps}


# ---------------------------------------------------------------------------
# Model call aggregation
# ---------------------------------------------------------------------------


def test_model_calls_are_aggregated_by_run_rows_without_double_counting():
    traces = [
        make_trace(status="ok", provider="openai", model="gpt-4.1", tokens=10),
        make_trace(
            status="ok",
            provider=" openai ",
            model="gpt-4.1",
            tokens=None,
            fallback_used=True,
        ),
        make_trace(
            status="error",
            provider="anthropic",
            model="claude",
            tokens=30,
            fallback_used=True,
        ),
        make_trace(status="timeout", provider="", model=None, tokens="20"),
        make_trace(status="ok", provider=None, model="gemini", tokens="not-a-number"),
    ]
    calls = aggregate_model_calls(traces)

    assert calls.total == 5
    assert calls.succeeded == 3
    assert calls.fallback_used == 2
    assert calls.providers == ["anthropic", "openai"]
    assert calls.models == ["claude", "gemini", "gpt-4.1"]
    assert calls.total_tokens == 60


def test_aggregate_model_calls_handles_empty_and_none():
    empty = aggregate_model_calls([])
    assert empty.total == 0
    assert empty.succeeded == 0
    assert empty.fallback_used == 0
    assert empty.providers == []
    assert empty.models == []
    assert empty.total_tokens == 0
    assert aggregate_model_calls(None).total == 0


def test_model_attribution_warns_when_provider_or_model_is_missing():
    traces = [
        make_trace(provider="openai", model=None),
        make_trace(provider=None, model="gpt-4.1", created_at=NOW + timedelta(seconds=1)),
    ]
    snapshot = snapshot_with(model_traces=traces)
    check = {c.code: c for c in snapshot.checks}["model_attribution"]
    assert check.status == "warn"
    assert snapshot.reproducibility.model_calls.providers == ["openai"]
    assert snapshot.reproducibility.model_calls.models == ["gpt-4.1"]
    assert snapshot.reproducibility.model_calls.total == 2
    assert "incomplete_model_attribution" in {g.code for g in snapshot.gaps}
    assert snapshot.completeness.passed == 5


def test_model_attribution_fails_without_any_trace():
    snapshot = snapshot_with(model_traces=[])
    check = {c.code: c for c in snapshot.checks}["model_attribution"]
    assert check.status == "fail"
    gap = [g for g in snapshot.gaps if g.code == "missing_model_attribution"]
    assert len(gap) == 1
    assert gap[0].severity == "error"
    assert snapshot.reproducibility.model_calls.total == 0


# ---------------------------------------------------------------------------
# Report citation honesty
# ---------------------------------------------------------------------------


def test_report_citation_counts_only_counts_real_event_code_matches():
    event_codes = {"E-1", "E-2"}
    citation_index = [
        {"type": "timeline_event", "event_code": "E-1"},  # mapped
        {"type": "round_summary", "event_code": "E-2"},  # mapped (field really exists)
        {"type": "round_summary", "round_no": 1},  # no event_code => not mapped
        {"type": "timeline_event", "event_code": "E-999"},  # unknown event code
        {"type": "timeline_event"},  # missing event_code
        {"type": "graph_explanation", "event_code": "E-1"},  # wrong type
        {"type": "timeline_event", "event_code": 1},  # non-string code
        "not-a-dict",  # malformed entry still counts toward citation_count
    ]
    assert report_citation_counts({"citation_index": citation_index}, event_codes) == (
        8,
        2,
    )


def test_report_citation_counts_tolerates_missing_and_malformed_json():
    assert report_citation_counts(None, {"E-1"}) == (0, 0)
    assert report_citation_counts({}, {"E-1"}) == (0, 0)
    assert report_citation_counts("oops", {"E-1"}) == (0, 0)
    assert report_citation_counts({"citation_index": None}, {"E-1"}) == (0, 0)
    assert report_citation_counts({"citation_index": {"a": 1}}, {"E-1"}) == (0, 0)
    assert report_citation_counts({"citation_index": "oops"}, {"E-1"}) == (0, 0)
    assert report_citation_counts(
        {"citation_index": [{"type": "timeline_event", "event_code": "E-1"}]}, set()
    ) == (1, 0)
    assert report_citation_counts(
        {"citation_index": [{"type": "timeline_event", "event_code": "E-1"}]}, None
    ) == (1, 0)


def test_report_citations_only_map_to_this_runs_event_codes():
    codes = collect_event_codes(
        [make_event(uid(21), "E-1"), make_event(uid(22), " E-2 "), make_event(uid(23), "")]
    )
    assert codes == {"E-1", "E-2"}
    assert collect_event_codes(None) == set()

    report_json = {
        "citation_index": [
            {"type": "timeline_event", "event_code": "E-2"},
            {"type": "round_summary", "event_code": "OTHER-RUN"},
            {"type": "timeline_event", "event_code": "E-1", "title": "duplicate count"},
        ]
    }
    assert report_citation_counts(report_json, codes) == (3, 2)


def test_report_evidence_requires_a_mapped_citation_not_just_a_report():
    reports = [
        make_report(
            uid(31),
            [
                {"type": "graph_explanation", "event_code": "E-1"},
                {"type": "round_summary", "round_no": 1},
            ],
        )
    ]
    snapshot = snapshot_with(reports=reports)
    check = {c.code: c for c in snapshot.checks}["report_evidence"]
    assert check.status == "warn"
    assert snapshot.reports[0].citation_count == 2
    assert snapshot.reports[0].event_citations_mapped == 0
    gap = [g for g in snapshot.gaps if g.code == "report_citations_unmapped"]
    assert len(gap) == 1
    assert gap[0].severity == "warning"
    assert snapshot.completeness.passed == 5


def test_report_evidence_passes_when_any_report_has_a_mapped_citation():
    reports = [
        make_report(uid(31), [{"type": "timeline_event", "event_code": "NOPE"}]),
        make_report(
            uid(32),
            [
                {"type": "timeline_event", "event_code": "E-1"},
                {"type": "timeline_event", "event_code": "E-2"},
            ],
            created_at=NOW + timedelta(minutes=1),
        ),
        make_report(uid(33), [], created_at=NOW + timedelta(minutes=2)),
    ]
    snapshot = snapshot_with(reports=reports)
    assert {c.code: c for c in snapshot.checks}["report_evidence"].status == "pass"
    assert [report.event_citations_mapped for report in snapshot.reports] == [0, 2, 0]
    assert [report.citation_count for report in snapshot.reports] == [1, 2, 0]


def test_report_evidence_fails_without_reports():
    snapshot = snapshot_with(reports=[])
    check = {c.code: c for c in snapshot.checks}["report_evidence"]
    assert check.status == "fail"
    gap = [g for g in snapshot.gaps if g.code == "missing_report"]
    assert len(gap) == 1
    assert gap[0].severity == "warning"
    assert gap[0].title == "尚未生成报告"
    assert snapshot.completeness.passed == 5


def test_generation_metrics_flag_reflects_non_empty_report_json_value():
    assert has_generation_metrics(None) is False
    assert has_generation_metrics({}) is False
    assert has_generation_metrics({"generation_metrics": {}}) is False
    assert has_generation_metrics({"generation_metrics": None}) is False
    assert has_generation_metrics({"generation_metrics": "  "}) is False
    assert has_generation_metrics({"generation_metrics": {"report_build_ms": 5}}) is True
    assert has_generation_metrics({"citation_index": []}) is False

    snapshot = snapshot_with(
        reports=[make_report(uid(31), [], with_generation_metrics=False)]
    )
    assert snapshot.reports[0].has_generation_metrics is False


def test_timeline_check_requires_at_least_one_event():
    snapshot = snapshot_with(timeline_events=[])
    statuses = {c.code: c for c in snapshot.checks}
    assert statuses["timeline"].status == "fail"
    assert "missing_timeline" in {g.code for g in snapshot.gaps}
    # Removing the timeline also means the report citations can no longer map.
    assert statuses["report_evidence"].status == "warn"
    assert snapshot.event_count == 0
    assert snapshot.timeline_event_ids == []


# ---------------------------------------------------------------------------
# Branch evidence detection
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("summary", "expected"),
    [
        (None, False),
        ({}, False),
        ("text", False),
        ({"evidence": []}, False),
        ({"evidence": {}}, False),
        ({"evidence": None}, False),
        ({"evidence": "   "}, False),
        ({"evidence": [{"event_code": "E-1"}]}, True),
        ({"evidence": "E-1"}, True),
        ({"evidence_refs": ["E-1"]}, True),
        ({"citations": [{"type": "timeline_event"}]}, True),
        ({"source_events": ["E-1"]}, True),
        ({"evidence": None, "citations": [1]}, True),
        ({"unrelated": ["x"]}, False),
        ({"evidence": False}, False),
    ],
)
def test_has_branch_evidence(summary, expected):
    assert has_branch_evidence(summary) is expected


def test_branch_items_preserve_scores_or_none_and_evidence_flag():
    branches = [
        make_branch(
            uid(42),
            probability_score=None,
            risk_score=Decimal("0.60"),
            branch_summary={"source_events": ["E-1"]},
            created_at=NOW + timedelta(minutes=1),
        ),
        make_branch(
            uid(41),
            probability_score=float("nan"),
            risk_score="not-a-number",
            branch_summary={"evidence": []},
            created_at=NOW,
        ),
        make_branch(
            uid(43),
            probability_score=0,
            risk_score=0.0,
            branch_summary=None,
            created_at=NOW + timedelta(minutes=2),
        ),
    ]
    snapshot = snapshot_with(branches=branches)
    items = snapshot.branches
    assert [item.id for item in items] == [uid(41), uid(42), uid(43)]
    assert items[0].probability_score is None  # NaN is not a usable probability
    assert items[0].risk_score is None
    assert items[0].has_evidence_reference is False
    assert items[1].probability_score is None
    assert items[1].risk_score == 0.6
    assert items[1].has_evidence_reference is True
    assert items[2].probability_score == 0.0
    assert items[2].risk_score == 0.0
    assert items[2].has_evidence_reference is False


# ---------------------------------------------------------------------------
# Determinism, time, robustness
# ---------------------------------------------------------------------------


def test_output_is_deterministic_when_input_lists_are_reordered():
    first = complete_kwargs()
    second = complete_kwargs()
    for key in ("world_states", "timeline_events", "model_traces", "reports", "branches"):
        second[key] = list(reversed(second[key]))
    assert [item.id for item in second["world_states"]] != [
        item.id for item in first["world_states"]
    ]

    left = build_trust_snapshot(**first, generated_at=NOW)
    right = build_trust_snapshot(**second, generated_at=NOW)
    assert left.model_dump(mode="json") == right.model_dump(mode="json")
    assert left.reproducibility == right.reproducibility


def test_generated_at_is_normalized_to_utc_and_serializes_with_z():
    naive = datetime(2026, 12, 21, 12, 0, 0)
    snapshot = snapshot_with(generated_at=naive)
    assert snapshot.generated_at == datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    assert snapshot.generated_at.utcoffset() == timedelta(0)
    assert snapshot.model_dump(mode="json")["generated_at"] == "2026-12-21T12:00:00Z"

    plus_eight = datetime(2026, 12, 21, 20, 0, 0, tzinfo=timezone(timedelta(hours=8)))
    converted = snapshot_with(generated_at=plus_eight)
    assert converted.generated_at == datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
    assert converted.model_dump(mode="json")["generated_at"] == "2026-12-21T12:00:00Z"


def test_default_generated_at_is_current_utc():
    kwargs = complete_kwargs()
    before = datetime.now(timezone.utc)
    snapshot = build_trust_snapshot(**kwargs)
    after = datetime.now(timezone.utc)
    assert snapshot.generated_at.tzinfo is not None
    assert snapshot.generated_at.utcoffset() == timedelta(0)
    assert before <= snapshot.generated_at <= after


def test_builder_tolerates_missing_attributes_null_and_malformed_values():
    minimal_run = SimpleNamespace(
        id=RUN_ID,
        project_id=PROJECT_ID,
        run_name=None,
        status=None,
        scenario_type=None,
        current_round=None,
        max_rounds="bad",
        config_json=None,
    )
    malformed_states = [
        SimpleNamespace(
            id=uid(11),
            round_no=None,
            state_hash="   ",
            is_checkpoint=None,
            created_at=None,
        )
    ]
    malformed_report = SimpleNamespace(
        id=uid(31),
        title=None,
        status=None,
        report_type=None,
        report_json=None,
        created_at=None,
    )
    malformed_branch = SimpleNamespace(
        id=uid(41),
        branch_name=None,
        probability_score="nan",
        risk_score="bad",
        branch_summary=None,
        created_at=None,
    )
    malformed_trace = SimpleNamespace(
        status=None,
        provider_code=None,
        model_code=None,
        total_tokens=None,
        fallback_used=None,
        created_at=None,
    )

    snapshot = build_trust_snapshot(
        project_id=PROJECT_ID,
        run_id=RUN_ID,
        run=minimal_run,
        world_states=malformed_states,
        reports=[malformed_report],
        branches=[malformed_branch],
        model_traces=[malformed_trace],
        generated_at=NOW,
    )

    assert snapshot.run.run_name == ""
    assert snapshot.run.status == ""
    assert snapshot.run.current_round == 0
    assert snapshot.run.max_rounds == 0
    assert snapshot.run.stop_reason is None
    assert snapshot.run.scenario_id is None
    assert snapshot.run.scenario_version_no is None
    assert snapshot.reproducibility.config_fingerprint == hashlib.sha256(b"{}").hexdigest()
    assert snapshot.reproducibility.world_states[0].round_no == 0
    assert snapshot.reproducibility.world_states[0].state_hash is None
    assert snapshot.reproducibility.world_states[0].is_checkpoint is True
    assert snapshot.reports[0].title == ""
    assert snapshot.reports[0].citation_count == 0
    assert snapshot.reports[0].has_generation_metrics is False
    assert snapshot.branches[0].branch_name == ""
    assert snapshot.branches[0].probability_score is None
    assert snapshot.branches[0].risk_score is None
    assert snapshot.branches[0].has_evidence_reference is False
    assert snapshot.reproducibility.model_calls.total == 1
    assert snapshot.reproducibility.model_calls.succeeded == 0
    assert snapshot.reproducibility.model_calls.fallback_used == 0
    assert snapshot.reproducibility.model_calls.total_tokens == 0
    # No check passes, even though several checks are "warn" rather than "fail".
    assert snapshot.completeness.status == "insufficient"
    assert snapshot.completeness.passed == 0
    assert len(snapshot.gaps) == 6


def test_builder_rejects_missing_run():
    with pytest.raises(ValueError):
        build_trust_snapshot(project_id=PROJECT_ID, run_id=RUN_ID, run=None)


def test_input_document_count_is_clamped_and_labelled():
    assert snapshot_with(input_document_count=4).reproducibility.input_document_count == 4
    assert snapshot_with(input_document_count="3").reproducibility.input_document_count == 3
    assert snapshot_with(input_document_count=-2).reproducibility.input_document_count == 0
    assert snapshot_with().reproducibility.input_document_scope == "project"


# ---------------------------------------------------------------------------
# Loader scoping (pure stub session; no real database)
# ---------------------------------------------------------------------------


class _Result:
    def __init__(self, items):
        self._items = list(items)

    def all(self):
        return list(self._items)


class _LoaderStub:
    """Mimics the two Session methods TrustService uses, and records statements."""

    def __init__(self, scalar_values, scalar_lists):
        self.scalar_values = list(scalar_values)
        self.scalar_lists = list(scalar_lists)
        self.statements = []

    def scalar(self, statement):
        self.statements.append(statement)
        return self.scalar_values.pop(0)

    def scalars(self, statement):
        self.statements.append(statement)
        return _Result(self.scalar_lists.pop(0))


def test_service_returns_404_when_project_does_not_exist():
    db = _LoaderStub([None], [])
    with pytest.raises(TrustNotFoundError) as excinfo:
        TrustService(db).get_trust_snapshot(project_id=PROJECT_ID, run_id=RUN_ID)
    assert "project" in str(excinfo.value)
    assert len(db.statements) == 1
    assert "projects.id" in str(db.statements[0])


def test_service_returns_404_for_missing_run_or_foreign_project_run():
    db = _LoaderStub([PROJECT_ID, None], [])
    with pytest.raises(TrustNotFoundError) as excinfo:
        TrustService(db).get_trust_snapshot(project_id=PROJECT_ID, run_id=RUN_ID)
    assert "simulation run" in str(excinfo.value)
    run_statement = str(db.statements[1])
    assert "simulation_runs.id" in run_statement
    assert "simulation_runs.project_id" in run_statement


def test_service_loads_all_rows_in_a_fixed_number_of_queries_and_builds_snapshot():
    kwargs = complete_kwargs()
    db = _LoaderStub(
        scalar_values=[PROJECT_ID, kwargs["run"], 2],
        scalar_lists=[
            kwargs["world_states"],
            kwargs["timeline_events"],
            kwargs["reports"],
            kwargs["branches"],
            kwargs["model_traces"],
        ],
    )

    snapshot = TrustService(db).get_trust_snapshot(
        project_id=PROJECT_ID, run_id=RUN_ID
    )

    assert snapshot.project_id == PROJECT_ID
    assert snapshot.run_id == RUN_ID
    assert snapshot.completeness.status == "traced"
    assert snapshot.reproducibility.input_document_count == 2
    assert snapshot.reproducibility.model_calls.total == 2
    assert snapshot.event_count == 2
    # 2 existence/row scalar queries + 4 child queries + 1 trace query + 1 count query
    assert len(db.statements) == 8
    assert not db.scalar_values
    assert not db.scalar_lists
    trace_sql = str(db.statements[6])
    assert "llm_call_traces.run_id" in trace_sql
    count_sql = str(db.statements[7])
    assert "documents.project_id" in count_sql
    report_sql = str(db.statements[4])
    assert "reports.project_id" in report_sql
    assert "reports.run_id" in report_sql
