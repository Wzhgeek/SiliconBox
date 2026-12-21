"""Trust snapshot aggregation.

The module has two clearly separated parts:

* ``build_trust_snapshot`` and its helpers are pure functions.  They accept
  ORM-like objects (attribute access) or plain mappings and never touch a
  database, which keeps the evidence rules unit-testable.
* ``TrustService`` runs a fixed number of ``SELECT`` statements and feeds the
  stored rows into the pure builder.  Nothing here writes to the database.

The snapshot only reports which records are present.  It does not assign a
"trust score", a probability, or an independent-verification claim.
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections.abc import Iterable
from collections.abc import Mapping
from collections.abc import Sequence
from datetime import datetime
from datetime import timezone
from typing import Any

from sqlalchemy import func
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.branch import HypothesisBranch
from app.models.project import Document
from app.models.project import Project
from app.models.report import Report
from app.models.scenario import LLMCallTrace
from app.models.simulation import SimulationRun
from app.models.simulation import WorldState
from app.models.timeline import TimelineEvent
from app.schemas.trust import TRUST_DISCLAIMER
from app.schemas.trust import TRUST_SCHEMA_VERSION
from app.schemas.trust import TrustBranchItem
from app.schemas.trust import TrustCheckItem
from app.schemas.trust import TrustCompleteness
from app.schemas.trust import TrustGapItem
from app.schemas.trust import TrustModelCalls
from app.schemas.trust import TrustReportItem
from app.schemas.trust import TrustReproducibility
from app.schemas.trust import TrustRunInfo
from app.schemas.trust import TrustSnapshot
from app.schemas.trust import TrustWorldStateItem

MAPPABLE_CITATION_TYPES = frozenset({"timeline_event", "round_summary"})
BRANCH_EVIDENCE_KEYS = ("evidence", "evidence_refs", "citations", "source_events")

# Chinese labels kept here so the check order and wording stay in one place.
_CHECK_LABELS = {
    "config_recorded": "已登记推演配置",
    "scenario_snapshot": "场景快照已登记",
    "state_recorded": "已登记世界状态标识",
    "timeline": "时间线事件已登记",
    "report_evidence": "报告引用可回到时间线",
    "model_attribution": "模型调用可归属",
}


# ---------------------------------------------------------------------------
# Small coercion helpers (tolerate NULL / malformed JSON values)
# ---------------------------------------------------------------------------


def _read_field(obj: Any, name: str, default: Any = None) -> Any:
    if obj is None:
        return default
    if isinstance(obj, Mapping):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _as_text(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        stripped = value.strip()
        return stripped or None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return None


def _text(value: Any) -> str:
    return _as_text(value) or ""


def _is_non_empty(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (bytes, bytearray)):
        return bool(value.strip())
    try:
        return bool(value)
    except Exception:  # pragma: no cover - exotic value types
        return False


def _as_optional_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError, OverflowError):
        return None


def _as_int(value: Any, default: int = 0) -> int:
    parsed = _as_optional_int(value)
    return default if parsed is None else parsed


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return default
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "1", "yes", "y"}:
            return True
        if normalized in {"false", "0", "no", "n"}:
            return False
    return default


def _as_optional_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(parsed):
        return None
    return parsed


def _normalize_utc(value: Any) -> datetime | None:
    """Return an aware UTC datetime; naive inputs are assumed to be UTC."""

    if value is None:
        return None
    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    else:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _datetime_sort_key(obj: Any) -> tuple[int, float]:
    dt = _normalize_utc(_read_field(obj, "created_at"))
    if dt is None:
        return (1, 0.0)
    return (0, dt.timestamp())


def _created_sort_key(obj: Any) -> tuple[int, float, str]:
    return (*_datetime_sort_key(obj), str(_read_field(obj, "id") or ""))


# ---------------------------------------------------------------------------
# Pure computation helpers
# ---------------------------------------------------------------------------


def compute_config_fingerprint(config_json: Any) -> str:
    """SHA-256 of canonical JSON for ``config_json or {}``.

    Canonical form: sorted keys, compact separators, non-ASCII kept as UTF-8
    characters (``ensure_ascii=False``), non-JSON values stringified with
    ``default=str``.  The exact same canonicalisation can be recomputed by an
    auditor from the stored ``config_json``.
    """

    canonical = json.dumps(
        config_json or {},
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def scenario_snapshot_present(config_json: Any) -> bool:
    """True when ``config_json`` carries a non-empty scenario snapshot summary."""

    if not isinstance(config_json, Mapping):
        return False
    return _is_non_empty(config_json.get("scenario_snapshot_summary"))


def aggregate_model_calls(model_traces: Iterable[Any] | None) -> TrustModelCalls:
    """Aggregate ``LLMCallTrace`` rows for one run (run-level, no scoring)."""

    calls, _attributed = _summarize_model_calls(model_traces)
    return calls


def _summarize_model_calls(
    model_traces: Iterable[Any] | None,
) -> tuple[TrustModelCalls, int]:
    traces = list(model_traces or [])
    succeeded = 0
    fallback_used = 0
    attributed = 0
    total_tokens = 0
    providers: set[str] = set()
    models: set[str] = set()

    for trace in traces:
        if _as_text(_read_field(trace, "status")) == "ok":
            succeeded += 1
        if _as_bool(_read_field(trace, "fallback_used")):
            fallback_used += 1

        provider = _as_text(_read_field(trace, "provider_code"))
        model = _as_text(_read_field(trace, "model_code"))
        if provider:
            providers.add(provider)
        if model:
            models.add(model)
        if provider and model:
            attributed += 1

        tokens = _as_optional_int(_read_field(trace, "total_tokens"))
        if tokens is not None:
            total_tokens += tokens

    return (
        TrustModelCalls(
            total=len(traces),
            succeeded=succeeded,
            fallback_used=fallback_used,
            providers=sorted(providers),
            models=sorted(models),
            total_tokens=total_tokens,
        ),
        attributed,
    )


def collect_event_codes(timeline_events: Iterable[Any] | None) -> set[str]:
    """Event codes registered on this run's timeline events."""

    codes: set[str] = set()
    for event in timeline_events or []:
        code = _as_text(_read_field(event, "event_code"))
        if code:
            codes.add(code)
    return codes


def report_citation_counts(
    report_json: Any, event_codes: Iterable[str] | None
) -> tuple[int, int]:
    """Return ``(citation_count, event_citations_mapped)`` for one report.

    ``citation_count`` is the length of ``report_json.citation_index`` (only a
    list counts; malformed values count as zero).  A citation is mapped only
    when its ``type`` is one of ``timeline_event`` / ``round_summary``, it
    actually has an ``event_code``, and that code matches an event code of
    this run.  A ``round_summary`` without ``event_code`` is never counted.
    """

    if not isinstance(report_json, Mapping):
        return 0, 0
    citation_index = report_json.get("citation_index")
    if not isinstance(citation_index, list):
        return 0, 0

    codes = {
        str(code).strip() for code in (event_codes or ()) if str(code).strip()
    }
    mapped = 0
    for citation in citation_index:
        if not isinstance(citation, Mapping):
            continue
        citation_type = citation.get("type")
        if not isinstance(citation_type, str):
            continue
        if citation_type.strip() not in MAPPABLE_CITATION_TYPES:
            continue
        event_code = citation.get("event_code")
        if not isinstance(event_code, str):
            continue
        event_code = event_code.strip()
        if event_code and event_code in codes:
            mapped += 1
    return len(citation_index), mapped


def has_generation_metrics(report_json: Any) -> bool:
    if not isinstance(report_json, Mapping):
        return False
    return _is_non_empty(report_json.get("generation_metrics"))


def has_branch_evidence(branch_summary: Any) -> bool:
    """Any non-empty evidence container in a branch summary counts as attached."""

    if not isinstance(branch_summary, Mapping):
        return False
    return any(_is_non_empty(branch_summary.get(key)) for key in BRANCH_EVIDENCE_KEYS)


def summarize_completeness(checks: Sequence[TrustCheckItem]) -> TrustCompleteness:
    total = len(checks)
    passed = sum(1 for check in checks if check.status == "pass")
    if total > 0 and passed == total:
        status = "traced"
    elif passed > 0:
        status = "partial"
    else:
        status = "insufficient"
    return TrustCompleteness(
        status=status,
        passed=passed,
        total=total,
        label=f"{passed} / {total} 项可核对",
    )


def _world_state_sort_key(state: Any) -> tuple[int, int, float, str]:
    round_no = _as_int(_read_field(state, "round_no"), 0)
    return (round_no, *_created_sort_key(state))


def _build_checks_and_gaps(
    *,
    config_present: bool,
    snapshot_present: bool,
    state_total: int,
    state_hashed: int,
    event_total: int,
    report_total: int,
    citation_total: int,
    mapped_total: int,
    model_total: int,
    model_attributed: int,
) -> tuple[list[TrustCheckItem], list[TrustGapItem]]:
    checks: list[TrustCheckItem] = []
    gaps: list[TrustGapItem] = []

    def add_check(code: str, status: str, detail: str) -> None:
        checks.append(
            TrustCheckItem(
                code=code,
                label=_CHECK_LABELS[code],
                status=status,  # type: ignore[arg-type]
                detail=detail,
            )
        )

    def add_gap(code: str, severity: str, title: str, detail: str) -> None:
        gaps.append(
            TrustGapItem(
                code=code,
                severity=severity,  # type: ignore[arg-type]
                title=title,
                detail=detail,
            )
        )

    # 1. config_recorded — only checks that stored config exists, not that a
    # complete execution manifest was frozen.
    if config_present:
        add_check(
            "config_recorded",
            "pass",
            "config_json 已登记，可由其规范化 JSON 重算配置指纹。",
        )
    else:
        add_check(
            "config_recorded",
            "fail",
            "config_json 为空，未登记本次运行的配置。",
        )
        add_gap(
            "missing_config",
            "error",
            "未登记推演配置",
            "config_json 为空，无法从当前记录核对本次运行的配置。",
        )

    # 2. scenario_snapshot
    if snapshot_present:
        add_check(
            "scenario_snapshot",
            "pass",
            "config_json 中包含非空 scenario_snapshot_summary。",
        )
    else:
        add_check(
            "scenario_snapshot",
            "fail",
            "config_json 中没有非空 scenario_snapshot_summary，场景快照未登记。",
        )
        add_gap(
            "missing_scenario_snapshot",
            "warning",
            "未登记场景快照",
            "config_json 中缺少非空 scenario_snapshot_summary，无法确认本运行的场景快照。",
        )

    # 3. state_recorded — only checks that state_hash strings exist. It does
    # not recompute a digest or verify a previous-hash link.
    if state_total == 0:
        add_check("state_recorded", "fail", "未登记世界状态记录。")
        add_gap(
            "missing_state_records",
            "error",
            "未登记世界状态",
            "本运行没有 world_states 记录，无法查看状态标识。",
        )
    elif state_hashed == state_total:
        add_check(
            "state_recorded",
            "pass",
            f"共 {state_total} 个世界状态，全部登记了 state_hash；"
            "只确认字段存在，未重算内容哈希，也未验证前后链接。",
        )
    else:
        missing = state_total - state_hashed
        add_check(
            "state_recorded",
            "warn",
            f"共 {state_total} 个世界状态，仅 {state_hashed} 个带 state_hash；"
            f"{missing} 个缺少 state_hash 标识。",
        )
        add_gap(
            "state_hash_missing",
            "warning",
            "部分世界状态缺少哈希",
            f"{missing} / {state_total} 个世界状态缺少 state_hash 标识。",
        )

    # 4. timeline
    if event_total > 0:
        add_check("timeline", "pass", f"本运行登记 {event_total} 条时间线事件。")
    else:
        add_check("timeline", "fail", "未登记本运行的时间线事件。")
        add_gap(
            "missing_timeline",
            "error",
            "未登记时间线事件",
            "本运行没有时间线事件，报告引用无法回到时间线。",
        )

    # 5. report_evidence
    if report_total == 0:
        add_check("report_evidence", "fail", "未登记本运行关联的报告。")
        add_gap(
            "missing_report",
            "warning",
            "尚未生成报告",
            "本运行尚未生成关联报告，无法核对报告引用。",
        )
    elif mapped_total > 0:
        add_check(
            "report_evidence",
            "pass",
            f"共 {report_total} 份报告、{citation_total} 条引用，"
            f"其中 {mapped_total} 条可映射到本运行事件。",
        )
    else:
        add_check(
            "report_evidence",
            "warn",
            f"共 {report_total} 份报告、{citation_total} 条引用，"
            "但没有引用能映射到本运行事件代码。",
        )
        add_gap(
            "report_citations_unmapped",
            "warning",
            "报告引用未映射到时间线",
            f"共 {report_total} 份报告、{citation_total} 条引用，但没有一条 "
            "type 为 timeline_event/round_summary 且 event_code 命中本运行事件的引用。",
        )

    # 6. model_attribution
    if model_total == 0:
        add_check("model_attribution", "fail", "未登记本运行的模型调用记录。")
        add_gap(
            "missing_model_attribution",
            "error",
            "未登记模型调用",
            "本运行没有 LLM 调用记录，无法追溯模型来源。",
        )
    elif model_attributed > 0:
        add_check(
            "model_attribution",
            "pass",
            f"共 {model_total} 条模型调用记录，其中 {model_attributed} 条"
            "同时登记了 provider 与 model。",
        )
    else:
        add_check(
            "model_attribution",
            "warn",
            f"共 {model_total} 条模型调用记录，但没有任何一条"
            "同时登记 provider 与 model。",
        )
        add_gap(
            "incomplete_model_attribution",
            "warning",
            "模型调用缺少归属信息",
            f"共 {model_total} 条模型调用记录，但没有一条同时登记 "
            "provider_code 与 model_code。",
        )

    return checks, gaps


# ---------------------------------------------------------------------------
# Pure snapshot builder
# ---------------------------------------------------------------------------


def build_trust_snapshot(
    *,
    project_id: uuid.UUID | str,
    run_id: uuid.UUID | str,
    run: Any,
    world_states: Sequence[Any] | None = None,
    model_traces: Sequence[Any] | None = None,
    reports: Sequence[Any] | None = None,
    branches: Sequence[Any] | None = None,
    timeline_events: Sequence[Any] | None = None,
    input_document_count: int = 0,
    generated_at: datetime | None = None,
) -> TrustSnapshot:
    """Build a :class:`TrustSnapshot` purely from in-memory records.

    ``run`` and every list item may be an ORM object or a mapping with the
    corresponding attribute names.  Ordering is deterministic and independent
    of the input order of the sequences.
    """

    if run is None:
        raise ValueError("run is required to build a trust snapshot")

    config_json = _read_field(run, "config_json", None)
    fingerprint = compute_config_fingerprint(config_json)
    snapshot_present = scenario_snapshot_present(config_json)

    raw_states = list(world_states or [])
    ordered_states = sorted(raw_states, key=_world_state_sort_key)
    state_items = [
        TrustWorldStateItem(
            id=_read_field(state, "id"),
            round_no=_as_int(_read_field(state, "round_no"), 0),
            state_hash=_as_text(_read_field(state, "state_hash")),
            is_checkpoint=_as_bool(_read_field(state, "is_checkpoint"), default=True),
        )
        for state in ordered_states
    ]
    state_total = len(state_items)
    state_hashed = sum(1 for item in state_items if item.state_hash)

    raw_events = list(timeline_events or [])
    ordered_events = sorted(raw_events, key=_created_sort_key)
    event_codes = collect_event_codes(raw_events)
    timeline_event_ids = [_read_field(event, "id") for event in ordered_events]

    ordered_reports = sorted(list(reports or []), key=_created_sort_key)
    report_items: list[TrustReportItem] = []
    citation_total = 0
    mapped_total = 0
    for report in ordered_reports:
        report_json = _read_field(report, "report_json", None)
        citation_count, mapped_count = report_citation_counts(report_json, event_codes)
        citation_total += citation_count
        mapped_total += mapped_count
        report_items.append(
            TrustReportItem(
                id=_read_field(report, "id"),
                title=_text(_read_field(report, "title")),
                status=_text(_read_field(report, "status")),
                report_type=_text(_read_field(report, "report_type")),
                citation_count=citation_count,
                event_citations_mapped=mapped_count,
                has_generation_metrics=has_generation_metrics(report_json),
            )
        )

    ordered_branches = sorted(list(branches or []), key=_created_sort_key)
    branch_items = [
        TrustBranchItem(
            id=_read_field(branch, "id"),
            branch_name=_text(_read_field(branch, "branch_name")),
            probability_score=_as_optional_float(
                _read_field(branch, "probability_score")
            ),
            risk_score=_as_optional_float(_read_field(branch, "risk_score")),
            has_evidence_reference=has_branch_evidence(
                _read_field(branch, "branch_summary", None)
            ),
        )
        for branch in ordered_branches
    ]

    model_calls, model_attributed = _summarize_model_calls(model_traces)

    checks, gaps = _build_checks_and_gaps(
        config_present=_is_non_empty(config_json),
        snapshot_present=snapshot_present,
        state_total=state_total,
        state_hashed=state_hashed,
        event_total=len(ordered_events),
        report_total=len(report_items),
        citation_total=citation_total,
        mapped_total=mapped_total,
        model_total=model_calls.total,
        model_attributed=model_attributed,
    )
    completeness = summarize_completeness(checks)

    run_info = TrustRunInfo(
        run_name=_text(_read_field(run, "run_name")),
        status=_text(_read_field(run, "status")),
        scenario_type=_text(_read_field(run, "scenario_type")),
        current_round=_as_int(_read_field(run, "current_round"), 0),
        max_rounds=_as_int(_read_field(run, "max_rounds"), 0),
        stop_reason=_as_text(_read_field(run, "stop_reason")),
        scenario_id=_read_field(run, "scenario_id"),
        scenario_version_no=_as_optional_int(_read_field(run, "scenario_version_no")),
        parent_run_id=_read_field(run, "parent_run_id"),
        based_on_branch_id=_read_field(run, "based_on_branch_id"),
    )

    reproducibility = TrustReproducibility(
        config_fingerprint=fingerprint,
        scenario_snapshot_present=snapshot_present,
        world_states=state_items,
        model_calls=model_calls,
        input_document_count=max(0, _as_int(input_document_count, 0)),
        input_document_scope="project",
    )

    effective_generated_at = _normalize_utc(generated_at)
    if effective_generated_at is None:
        effective_generated_at = datetime.now(timezone.utc)

    return TrustSnapshot(
        schema_version=TRUST_SCHEMA_VERSION,
        generated_at=effective_generated_at,
        project_id=project_id,
        run_id=run_id,
        run=run_info,
        reproducibility=reproducibility,
        reports=report_items,
        branches=branch_items,
        event_count=len(ordered_events),
        timeline_event_ids=timeline_event_ids,
        checks=checks,
        gaps=gaps,
        completeness=completeness,
        disclaimer=TRUST_DISCLAIMER,
    )


# ---------------------------------------------------------------------------
# Database loader
# ---------------------------------------------------------------------------


class TrustNotFoundError(LookupError):
    """Project/run is missing, or the run belongs to another project."""


class TrustService:
    """Read-only loader that turns existing rows into a trust snapshot."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_trust_snapshot(
        self, *, project_id: uuid.UUID, run_id: uuid.UUID
    ) -> TrustSnapshot:
        # Both queries scope by project_id so a cross-project run id is a 404.
        project_exists = self.db.scalar(
            select(Project.id).where(Project.id == project_id)
        )
        if project_exists is None:
            raise TrustNotFoundError("project not found")

        run = self.db.scalar(
            select(SimulationRun).where(
                SimulationRun.id == run_id,
                SimulationRun.project_id == project_id,
            )
        )
        if run is None:
            raise TrustNotFoundError("simulation run not found")

        world_states = list(
            self.db.scalars(
                select(WorldState)
                .where(
                    WorldState.run_id == run_id,
                    WorldState.project_id == project_id,
                )
                .order_by(
                    WorldState.round_no.asc(),
                    WorldState.created_at.asc(),
                    WorldState.id.asc(),
                )
            ).all()
        )
        timeline_events = list(
            self.db.scalars(
                select(TimelineEvent)
                .where(
                    TimelineEvent.run_id == run_id,
                    TimelineEvent.project_id == project_id,
                )
                .order_by(TimelineEvent.created_at.asc(), TimelineEvent.id.asc())
            ).all()
        )
        reports = list(
            self.db.scalars(
                select(Report)
                .where(
                    Report.run_id == run_id,
                    Report.project_id == project_id,
                )
                .order_by(Report.created_at.asc(), Report.id.asc())
            ).all()
        )
        branches = list(
            self.db.scalars(
                select(HypothesisBranch)
                .where(
                    HypothesisBranch.run_id == run_id,
                    HypothesisBranch.project_id == project_id,
                )
                .order_by(
                    HypothesisBranch.created_at.asc(), HypothesisBranch.id.asc()
                )
            ).all()
        )
        model_traces = list(
            self.db.scalars(
                select(LLMCallTrace)
                .where(LLMCallTrace.run_id == run_id)
                .order_by(LLMCallTrace.created_at.asc(), LLMCallTrace.id.asc())
            ).all()
        )
        input_document_count = int(
            self.db.scalar(
                select(func.count())
                .select_from(Document)
                .where(Document.project_id == project_id)
            )
            or 0
        )

        return build_trust_snapshot(
            project_id=project_id,
            run_id=run_id,
            run=run,
            world_states=world_states,
            model_traces=model_traces,
            reports=reports,
            branches=branches,
            timeline_events=timeline_events,
            input_document_count=input_document_count,
        )
