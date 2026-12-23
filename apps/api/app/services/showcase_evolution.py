"""Deterministic, multi-round evolution demo data for showcase projects.

The rows produced here are real ORM rows for ``SimulationRun``, ``WorldState``,
``TimelineEvent`` and ``Agent``.  They deliberately use the same shapes as a
live simulation run so the existing evolution, replay, history and report views
render them without any special-casing in the API layer.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Sequence

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models.agent import Agent
from app.models.extraction import Entity, Relationship
from app.models.project import Project
from app.models.simulation import SimulationRun, WorldState
from app.models.timeline import TimelineEvent
from app.services.showcase_catalog import ShowcaseCase

EVOLUTION_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "siliconbox:showcase-evolution-demo")
DEMO_INIT_SOURCE = "showcase_evolution_demo"
# Preview/existing databases only allow template/llm/manual in
# ``agents_init_source_check``. "template" is the closest supported value for
# these deterministic demo agents; the demo marker lives in persona_json.
DEMO_AGENT_INIT_SOURCE = "template"
ROUND_COUNT = 4

AGENT_ROLES = ("统筹协调", "资源调度", "风险复核")
ACTION_TYPES = ("diagnose", "deploy", "coordinate", "confirm")
IMPACTS = ("风险识别", "资源调配", "协同处置", "闭环确认")
PRESSURE_BY_ROUND = ((0.78, 0.82, 0.74), (0.64, 0.70, 0.58), (0.45, 0.50, 0.44), (0.26, 0.30, 0.24))
KNOWLEDGE_BY_ROUND = ((0.44, 0.48, 0.50), (0.64, 0.62, 0.66), (0.80, 0.78, 0.82), (0.92, 0.90, 0.92))


@dataclass(frozen=True)
class EvolutionStory:
    summaries: tuple[str, str, str, str]
    event_titles: tuple[str, str, str, str]
    event_descriptions: tuple[str, str, str, str]
    actions: tuple[tuple[str, str, str], ...]
    metrics: tuple[dict[str, float], ...]
    notes: tuple[str, ...] = (
        "本轮动作已进入项目协同台账。",
        "下一轮继续跟踪交付缺口与资源可用量。",
    )


def _names(entities: Sequence[Entity], entity_type: str) -> list[str]:
    return [entity.name for entity in entities if entity.entity_type == entity_type]


def _pick(items: Sequence[str], index: int, fallback: str) -> str:
    return items[index % len(items)] if items else fallback


def _entity_id(entity: Entity) -> str:
    return str(entity.id)


def _safe_timestamp(value: datetime | None) -> datetime:
    if value is None:
        return datetime.now(timezone.utc)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def _generic_story(
    *,
    case: ShowcaseCase | None,
    entities: Sequence[Entity],
    project: Project,
    variant: str,
) -> EvolutionStory:
    domain = case.domain if case is not None else "项目情境"
    events = _names(entities, "event") or [f"{domain}扰动"]
    offers = _names(entities, "offer") or ["协同处置"]
    constraints = _names(entities, "constraint") or ["关键边界"]
    orders = _names(entities, "order") or [f"{domain}需求"]
    resources = _names(entities, "resource") or ["关键资源"]
    orgs = _names(entities, "org") or [project.name]
    places = _names(entities, "place") or [domain]
    shift = 0 if variant == "primary" else 1
    event_cycle = [events[(shift + i) % len(events)] for i in range(ROUND_COUNT)]
    offer_cycle = [offers[(shift + i) % len(offers)] for i in range(ROUND_COUNT)]
    constraint_a = _pick(constraints, shift, "关键边界")
    constraint_b = _pick(constraints, shift + 1, "资源边界")
    order_a = _pick(orders, shift, "当前需求")
    order_b = _pick(orders, shift + 1, "后续需求")
    resource_a = _pick(resources, shift, "关键资源")
    resource_b = _pick(resources, shift + 1, "补充资源")
    org_a = _pick(orgs, shift, "协同团队")
    place_a = _pick(places, shift, "执行现场")

    summaries = (
        f"首轮感知到「{event_cycle[0]}」：{order_a}的交付窗口收窄，{resource_a}与{constraint_a}成为首要观察项。{org_a}牵头把影响清单拆到各责任节点。",
        f"第二轮将「{offer_cycle[1]}」投入执行：{place_a}与{org_a}同步联动，{resource_b}开始回流，并对{constraint_a}做边界校验。",
        f"第三轮形成组合措施：「{offer_cycle[2]}」与「{resource_a}」协同推进，{order_b}的保障水平继续回升，{constraint_b}持续跟踪。",
        f"收官轮确认「{offer_cycle[3]}」的落地路径：{order_a}交付计划收敛，团队把验证过的动作固化为下一轮监测清单。",
    )
    event_titles = (
        f"第1轮 · {event_cycle[0]}进入协同清单",
        f"第2轮 · {offer_cycle[1]}启动资源重配",
        "第3轮 · 跨节点协同继续推进",
        f"第4轮 · {order_a}路径收敛",
    )
    event_descriptions = (
        f"{event_cycle[0]}波及{order_a}，确认{constraint_a}，各责任节点完成首轮盘点。",
        f"{org_a}围绕{offer_cycle[1]}重排{resource_b}，并向{order_a}释放可用保障。",
        f"调度与复核联合跟踪{constraint_b}，{offer_cycle[2]}在{resource_a}上完成新一轮投放。",
        f"{order_a}的保障方案定稿，{place_a}与{org_a}确认交付窗口并归档复盘要点。",
    )
    actions = (
        (
            f"建立「{event_cycle[0]}」影响清单并对齐{order_a}优先级",
            f"盘点{resource_a}并核对{constraint_a}",
            f"复核{order_a}的履约链路与关键暴露",
        ),
        (
            f"批准「{offer_cycle[1]}」进入本轮执行",
            f"执行「{offer_cycle[1]}」，重排{resource_b}与责任节点",
            f"校验「{offer_cycle[1]}」的{constraint_a}与资源边界",
        ),
        (
            f"协调{org_a}联动，扩大「{offer_cycle[2]}」覆盖",
            f"围绕{order_b}调整资源优先级，跟踪{offer_cycle[2]}",
            f"复核组合措施的{constraint_b}与替代路径",
        ),
        (
            f"确认{order_a}的交付路径并定稿复盘",
            f"锁定剩余缺口与交付批次，更新{resource_a}观察项",
            f"确认指标改善并归档验证依据",
        ),
    )
    metrics = (
        {"deliverability": 0.68, "exposure": 0.74, "closed_actions": 0},
        {"deliverability": 0.79, "exposure": 0.58, "closed_actions": 2},
        {"deliverability": 0.89, "exposure": 0.42, "closed_actions": 5},
        {"deliverability": 0.95, "exposure": 0.24, "closed_actions": 9},
    )
    return EvolutionStory(
        summaries=summaries,
        event_titles=event_titles,
        event_descriptions=event_descriptions,
        actions=actions,
        metrics=metrics,
        notes=(
            f"本轮重点：核对{constraint_a}与{resource_a}的边界。",
            f"下一轮观察：{order_a}交付缺口与{resource_b}可用量。",
        ),
    )


def _hb01_story(variant: str) -> EvolutionStory:
    primary = variant == "primary"
    if primary:
        summaries = (
            "首轮处置：黄石供方延期48小时且E05加急车次减半，按原案可交付960套、缺口240套；交付与采购团队建立联合台账。",
            "第二轮：方案B跨仓加急先行240片，可交付1080套、缺口120套、追加费用9600元；订单优先级与整包互斥约束同步校验。",
            "第三轮：方案C本地调拨180片进入执行，可交付1140套、缺口60套、追加费用9000元；按订单优先级完成新一轮分配。",
            "第四轮：确认方案B整包跨仓加急，可交付1200套、缺口清零、追加费用19200元；规则复核与行动清单同步归档。",
        )
        metrics = (
            {"deliverable_units": 960, "gap_units": 240, "added_cost_yuan": 0},
            {"deliverable_units": 1080, "gap_units": 120, "added_cost_yuan": 9600},
            {"deliverable_units": 1140, "gap_units": 60, "added_cost_yuan": 9000},
            {"deliverable_units": 1200, "gap_units": 0, "added_cost_yuan": 19200},
        )
        actions = (
            (
                "建立黄石延期与E05减半的影响清单，锁定240套交付缺口",
                "盘点可用600片、冻结120片与D3前新增上限840套",
                "复核A/B/C三案约束：整包互斥、订单优先级与20000元预算",
            ),
            (
                "批准方案B跨仓加急240片先行，核对整包承诺",
                "按跨仓行程、D3到货与订单优先级执行首批分配",
                "校验19200元增量费用与20000元预算上限",
            ),
            (
                "切换到方案C本地调拨180片，压降预算占用",
                "将本地增量按订单优先级分配，确认缺口收窄至60套",
                "复核方案C的9000元费用、本地可用量与交付节奏",
            ),
            (
                "确认方案B整包跨仓加急，按规则推荐B落地",
                "核对1200套交付与O-101、O-102的分配记录",
                "完成规则复核、结果记录与复盘归档",
            ),
        )
        notes = (
            "本轮重点：核对冻结120片不进入可用量，并保持方案B与方案C互斥。",
            "下一轮观察：交付缺口、增量费用与在途资源到达时间。",
        )
    else:
        summaries = (
            "首轮压力测试：固定黄石供方延期48小时与E05车次减半两项前提，原案缺口240套，团队记录三套候选路径。",
            "第二轮评估方案B跨仓加急：240片增量可将缺口清零，追加费用19200元，预算占用接近上限。",
            "第三轮切换到方案C本地调拨：180片本地增量令可交付达到1140套、缺口收窄至60套，费用9000元。",
            "第四轮锁定方案C分批交付：按订单优先级确认1140套可交付，剩余60套进入D4资源跟进清单。",
        )
        metrics = (
            {"deliverable_units": 960, "gap_units": 240, "added_cost_yuan": 0},
            {"deliverable_units": 1200, "gap_units": 0, "added_cost_yuan": 19200},
            {"deliverable_units": 1140, "gap_units": 60, "added_cost_yuan": 9000},
            {"deliverable_units": 1140, "gap_units": 60, "added_cost_yuan": 9000},
        )
        actions = (
            (
                "固定延期与车次两项前提，记录240套基准缺口",
                "核对原案960套可交付与1200套订单需求",
                "校验预算、交付时限与订单优先级约束",
            ),
            (
                "测算方案B整包跨仓加急的覆盖与费用",
                "校验240片跨仓增量与D3到货窗口",
                "确认19200元费用不突破20000元预算",
            ),
            (
                "切换方案C本地调拨，核对180片本地增量",
                "重排订单优先级并跟踪60套剩余缺口",
                "复核9000元费用与本地调拨节奏",
            ),
            (
                "锁定方案C分批交付路径并确认1140套可交付",
                "把60套缺口纳入D4资源跟进清单",
                "核对规则推荐、人工确认与行动项状态",
            ),
        )
        notes = (
            "本轮重点：在同一冻结快照下比较方案B与方案C。",
            "下一轮观察：60套剩余缺口与D4资源到位情况。",
        )

    event_titles = (
        "第1轮 · 延期与车次减半进入协同清单",
        "第2轮 · 跨仓加急进入执行" if primary else "第2轮 · 整包跨仓方案压力测试",
        "第3轮 · 本地调拨切换执行" if primary else "第3轮 · 预算优先路径收敛",
        "第4轮 · 交付路径确认与复盘",
    )
    event_descriptions = (
        "黄石供方延期48小时，E05加急车次减半；基准可交付960套、缺口240套，冻结批次120片与D3交付截止同步纳入约束。",
        "方案B以240片跨仓增量提升交付保障，团队核对240片增量、D3到货、整包互斥与19200元增量费用。",
        "方案C以180片本地增量推进调拨：可交付1140套、缺口60套、增量费用9000元；按订单优先级分配。",
        "交付、采购与质量团队确认可交付量、追加费用与关键约束，并将本轮结论固化为复盘与行动清单。",
    )
    return EvolutionStory(
        summaries=summaries,
        event_titles=event_titles,
        event_descriptions=event_descriptions,
        actions=actions,
        metrics=metrics,
        notes=notes,
    )


def _story_for(
    *,
    code: str,
    variant: str,
    case: ShowcaseCase | None,
    project: Project,
    entities: Sequence[Entity],
) -> EvolutionStory:
    if code.upper().replace("-", "") == "HB01":
        return _hb01_story(variant)
    return _generic_story(case=case, entities=entities, project=project, variant=variant)


def _pick_agent_entities(entities: Sequence[Entity]) -> list[Entity]:
    people = [entity for entity in entities if entity.entity_type == "person"]
    orgs = [entity for entity in entities if entity.entity_type == "org"]
    selected = (people + orgs)[:3]
    if len(selected) < 3:
        fallback = [entity for entity in entities if entity not in selected]
        selected.extend(fallback[: 3 - len(selected)])
    return selected


def _base_graph(entities: Sequence[Entity], relationships: Sequence[Relationship]) -> tuple[list[dict], list[dict]]:
    nodes = [
        {
            "id": str(entity.id),
            "label": entity.name,
            "type": entity.entity_type,
            "attrs": {
                **(entity.attrs_json or {}),
                "entity_code": entity.entity_code,
                "summary": entity.summary,
                "description": entity.description,
            },
        }
        for entity in entities
    ]
    edges = [
        {
            "id": str(relationship.id),
            "source": str(relationship.from_entity_id),
            "target": str(relationship.to_entity_id),
            "type": relationship.relation_type,
            "weight": float(relationship.weight if relationship.weight is not None else 1.0),
            "attrs": {
                **(relationship.attrs_json or {}),
                "relation_code": relationship.relation_code,
                "confidence_score": relationship.confidence_score,
            },
        }
        for relationship in relationships
    ]
    return nodes, edges


def _state_hash(snapshot: dict) -> str:
    payload = json.dumps(snapshot, ensure_ascii=False, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _make_event_related_ids(
    *,
    anchor_id: str,
    second_id: str,
    constraint_node_id: str,
    action_node_id: str,
) -> list[str]:
    return list(dict.fromkeys([anchor_id, second_id, constraint_node_id, action_node_id]))


def build_evolution_rows(
    project: Project,
    entities: Sequence[Entity],
    relationships: Sequence[Relationship],
    *,
    code: str,
    domain: str = "项目情境",
    case: ShowcaseCase | None = None,
    now: datetime | None = None,
) -> dict:
    """Build all ORM rows for two complete four-round demo runs.

    The history view lists runs newest first.  The primary run is therefore
    created five minutes before ``now`` and the alternate-stress run older than
    that.  Both runs contain round-level events, agent states and cognition logs.
    """

    anchor = _safe_timestamp(now)
    base_nodes, base_edges = _base_graph(entities, relationships)
    agent_entities = _pick_agent_entities(entities)
    if not agent_entities:
        raise ValueError("evolution demo requires at least one entity to act as an agent")

    event_names = _names(entities, "event") or ["情境扰动"]
    offer_names = _names(entities, "offer") or ["协同处置"]
    constraint_names = _names(entities, "constraint") or ["关键约束"]
    order_names = _names(entities, "order") or [project.name]
    resource_names = _names(entities, "resource") or ["关键资源"]
    org_names = _names(entities, "org") or [project.name]

    agents: list[Agent] = []
    for index, entity in enumerate(agent_entities):
        created = anchor - timedelta(hours=2)
        role = AGENT_ROLES[index % len(AGENT_ROLES)]
        agents.append(
            Agent(
                id=uuid.uuid5(EVOLUTION_NAMESPACE, f"{project.id}:agent:{index}"),
                project_id=project.id,
                entity_id=entity.id,
                role_type=role,
                status="active",
                goals_json=[
                    f"保障{order_names[0]}的交付路径清晰",
                    f"把{constraint_names[0]}控制在冻结边界内",
                ],
                beliefs_json=[
                    f"{event_names[0]}会改变{resource_names[0]}的可用节奏",
                    f"{offer_names[0]}可以作为本轮候选路径",
                ],
                traits_json=["审慎", "协同", "数据驱动"],
                knowledge_scope_json=[domain, *order_names[:2], *resource_names[:2]],
                relations_json=[],
                action_space_json=["核对影响范围", "调整资源分配", "提议处置方案", "确认结果与复盘"],
                persona_json={
                    "display_name": entity.name,
                    "background": f"{entity.name}在{domain}中负责{role}工作。",
                    "decision_style": "先核对约束，再匹配资源与行动方案",
                    "demo_seed": DEMO_INIT_SOURCE,
                },
                init_source=DEMO_AGENT_INIT_SOURCE,
                created_at=created,
                updated_at=created,
            )
        )

    runs: list[dict] = []
    all_states: list[WorldState] = []
    all_events: list[TimelineEvent] = []

    for variant, created_at in (
        ("alternate", anchor - timedelta(minutes=45)),
        ("primary", anchor - timedelta(minutes=5)),
    ):
        story = _story_for(
            code=code, variant=variant, case=case, project=project, entities=entities
        )
        run_id = uuid.uuid5(EVOLUTION_NAMESPACE, f"{project.id}:run:{variant}")
        run_name = "主推演 · 四轮协同响应" if variant == "primary" else "备选路径 · 约束压力测试"
        variant_tag = "P" if variant == "primary" else "A"
        run_started_at = created_at
        run_finished_at = created_at + timedelta(minutes=12)
        run = SimulationRun(
            id=run_id,
            project_id=project.id,
            run_name=run_name,
            scenario_type=project.scenario_type,
            # The shared preview schema restricts run status to
            # queued/running/success/failed rather than "completed".
            status="success",
            max_rounds=ROUND_COUNT,
            current_round=ROUND_COUNT,
            stop_reason="completed",
            config_json={
                "seed_source": DEMO_INIT_SOURCE,
                "seeded_demo": True,
                "variant": variant,
                "rounds": ROUND_COUNT,
            },
            summary_json={},
            created_at=created_at,
            started_at=run_started_at,
            finished_at=run_finished_at,
        )

        round_summaries: list[dict] = []
        latest_decisions: list[dict] = []
        nodes_so_far = [dict(node) for node in base_nodes]
        edges_so_far = [dict(edge) for edge in base_edges]
        previous_event_id: str | None = None

        for round_index in range(ROUND_COUNT):
            round_no = round_index + 1
            round_time = run_started_at + timedelta(minutes=(round_index + 1) * 2)
            event_id = uuid.uuid5(EVOLUTION_NAMESPACE, f"{run_id}:event:{round_no}")
            constraint_entity_name = _pick(
                constraint_names, round_index + (0 if variant == "primary" else 1), "关键约束"
            )
            offer_entity_name = _pick(
                offer_names, round_index + (0 if variant == "primary" else 1), "协同处置"
            )
            anchor_entity = next(
                (
                    entity
                    for entity in entities
                    if entity.entity_type in {"order", "resource", "event"}
                    and entity.name
                    in {
                        order_names[round_index % len(order_names)],
                        resource_names[round_index % len(resource_names)],
                        event_names[round_index % len(event_names)],
                    }
                ),
                entities[min(round_index, len(entities) - 1)],
            )
            second_entity = next(
                (
                    entity
                    for entity in entities
                    if entity.entity_type in {"resource", "constraint", "order", "org"}
                    and entity.id != anchor_entity.id
                ),
                anchor_entity,
            )

            constraint_node_id = f"evo:{run_id}:r{round_no}:constraint"
            action_node_id = f"evo:{run_id}:r{round_no}:action"
            constraint_node = {
                "id": constraint_node_id,
                "label": f"约束显性化｜{constraint_entity_name}",
                "type": "constraint",
                "attrs": {
                    "source_type": DEMO_INIT_SOURCE,
                    "round_no": round_no,
                    "summary": f"第{round_no}轮将{constraint_entity_name}纳入可核对边界。",
                },
            }
            action_node = {
                "id": action_node_id,
                "label": f"行动落地｜{offer_entity_name}",
                "type": "offer",
                "attrs": {
                    "source_type": DEMO_INIT_SOURCE,
                    "round_no": round_no,
                    "summary": f"第{round_no}轮围绕{offer_entity_name}推进协同动作。",
                },
            }
            nodes_so_far.extend([constraint_node, action_node])
            edges_so_far.extend(
                [
                    {
                        "id": f"evo:{run_id}:r{round_no}:constraint-edge",
                        "source": constraint_node_id,
                        "target": _entity_id(anchor_entity),
                        "type": "约束作用于",
                        "weight": 1.0,
                        "attrs": {"source_type": DEMO_INIT_SOURCE, "round_no": round_no},
                    },
                    {
                        "id": f"evo:{run_id}:r{round_no}:action-edge",
                        "source": action_node_id,
                        "target": _entity_id(second_entity),
                        "type": "响应服务于",
                        "weight": 1.0,
                        "attrs": {"source_type": DEMO_INIT_SOURCE, "round_no": round_no},
                    },
                ]
            )

            related_ids = _make_event_related_ids(
                anchor_id=_entity_id(anchor_entity),
                second_id=_entity_id(second_entity),
                constraint_node_id=constraint_node_id,
                action_node_id=action_node_id,
            )
            event = TimelineEvent(
                id=event_id,
                project_id=project.id,
                run_id=run_id,
                event_code=f"EVO-{code}-{variant_tag}-R{round_no}",
                # Keep the persisted event type inside the common enum; the
                # round-specific semantics stay in title/description and
                # metrics below.
                event_type="simulated",
                title=story.event_titles[round_index],
                description=story.event_descriptions[round_index],
                happened_at_label=f"T+{round_index * 8:02d}h",
                happened_at_ts=run_started_at + timedelta(hours=round_index * 8),
                round_no=round_no,
                importance_score=(0.78, 0.84, 0.90, 0.96)[round_index],
                cause_event_ids=[previous_event_id] if previous_event_id else [],
                related_entity_ids=related_ids,
                payload_json={
                    "seeded_demo": True,
                    "source": DEMO_INIT_SOURCE,
                    "decision_source": "demo_rule",
                    "decision_summary": story.actions[round_index][0],
                },
                created_at=round_time,
            )
            previous_event_id = str(event_id)

            agent_states: list[dict] = []
            cognition_logs: list[dict] = []
            agent_summaries: list[dict] = []
            accepted_actions: list[dict] = []
            for index, agent in enumerate(agents):
                entity = agent_entities[index]
                action = story.actions[round_index][index % len(AGENT_ROLES)]
                pressure = PRESSURE_BY_ROUND[round_index][index % len(AGENT_ROLES)]
                knowledge = KNOWLEDGE_BY_ROUND[round_index][index % len(AGENT_ROLES)]
                action_type = ACTION_TYPES[round_index]
                rationale = f"基于{constraint_entity_name}与{resource_names[round_index % len(resource_names)]}的核对结果推进本轮动作。"
                agent_states.append(
                    {
                        "agent_id": str(agent.id),
                        "entity_id": str(entity.id),
                        "round_no": round_no,
                        "role_type": agent.role_type,
                        "selected_action": action,
                        "last_actions": [action],
                        "pressure_level": pressure,
                        "knowledge_score": knowledge,
                        "action_type": action_type,
                        "rationale": rationale,
                    }
                )
                cognition_logs.append(
                    {
                        "agent_id": str(agent.id),
                        "entity_id": str(entity.id),
                        "round_no": round_no,
                        "session_key": f"demo:{variant}:{round_no}:{index}",
                        "observation_summary": f"第{round_no}轮聚焦{story.event_titles[round_index].split(' · ', 1)[-1]}；{rationale}",
                        "belief_updates": [
                            f"{constraint_entity_name}的边界已按第{round_no}轮结果刷新。",
                            f"{resource_names[round_index % len(resource_names)]}的可用性已纳入下一轮观察。",
                        ],
                        "final_decision": {
                            "summary": action,
                            "selected_action": action,
                            "selected_action_type": action_type,
                            "rationale": rationale,
                        },
                        "reflection_notes": list(story.notes),
                        "dialogue_transcript": [
                            {"speaker": agent_entities[i].name, "message": story.actions[round_index][i]}
                            for i in range(len(agent_entities))
                        ],
                    }
                )
                agent_summaries.append(
                    {
                        "agent_id": str(agent.id),
                        "display_name": entity.name,
                        "agent_label": entity.name,
                        "role_type": agent.role_type,
                        "summary": action,
                        "selected_action_type": action_type,
                        "rationale": rationale,
                        "priority_score": round(1 - pressure, 2),
                        "risk_score": pressure,
                        "plan_source_method": "demo_rule",
                        "reflection_source_method": "demo_rule",
                        "notes": story.notes[0],
                        "latest_utterance": action,
                    }
                )
                accepted_actions.append(
                    {
                        "agent_id": str(agent.id),
                        "selected_action": action,
                        "selected_action_type": action_type,
                        "rationale": rationale,
                    }
                )

            delta_agent = agents[(round_index) % len(agents)]
            delta_agent_entity_id = str(agent_entities[(round_index) % len(agents)].id)
            delta_target_id = _entity_id(anchor_entity)
            if delta_target_id == delta_agent_entity_id:
                delta_target_id = _entity_id(second_entity)
            relationship_delta = {
                "from_agent_id": str(delta_agent.id),
                "to_entity_id": delta_target_id,
                "impact": IMPACTS[round_index],
                "action_type": ACTION_TYPES[round_index],
                "round_no": round_no,
            }
            entity_states = [
                {
                    "entity_id": _entity_id(entity),
                    "round_no": round_no,
                    "status": "本轮关注" if entity.id == anchor_entity.id else "协同推进",
                    "pressure": PRESSURE_BY_ROUND[round_index][index % len(AGENT_ROLES)],
                }
                for index, entity in enumerate([*agent_entities, anchor_entity])
            ]
            # De-duplicate agent entities when the anchor itself is an agent entity.
            seen_entity_states: set[str] = set()
            entity_states = [
                item
                for item in entity_states
                if not (item["entity_id"] in seen_entity_states or seen_entity_states.add(item["entity_id"]))
            ]

            snapshot = {
                "round_no": round_no,
                "agent_states": agent_states,
                "entity_states": entity_states,
                "relationship_deltas": [relationship_delta],
                "graph_snapshot": {
                    "nodes": [dict(node) for node in nodes_so_far],
                    "edges": [dict(edge) for edge in edges_so_far],
                },
                "interaction_sessions": [
                    {
                        "session_key": f"demo:{variant}:{round_no}",
                        "round_no": round_no,
                        "participant_agent_ids": [str(agent.id) for agent in agents],
                        "summary": story.summaries[round_index],
                    }
                ],
                "agent_cognition_logs": cognition_logs,
                "active_variables": [
                    constraint_entity_name,
                    resource_names[round_index % len(resource_names)],
                    order_names[round_index % len(order_names)],
                ],
                "recent_event_ids": [str(event_id)],
                "metrics": story.metrics[round_index],
                "branch_source": variant,
                "evidence_map": {},
                "accepted_actions": accepted_actions,
            }
            state = WorldState(
                id=uuid.uuid5(EVOLUTION_NAMESPACE, f"{run_id}:state:{round_no}"),
                project_id=project.id,
                run_id=run_id,
                round_no=round_no,
                snapshot_json=snapshot,
                state_hash=_state_hash(snapshot),
                is_checkpoint=True,
                created_at=round_time,
            )

            round_summary = {
                "round_no": round_no,
                "narrative_summary": story.summaries[round_index],
                "agent_count": len(agents),
                "accepted_action_count": len(accepted_actions),
                "event_count": 1,
                "created_graph_nodes": 3,
                "created_graph_edges": 7,
                "updated_graph_edges": 0,
                "graph_judge_source_method": "demo_rule",
                "graph_judge_notes": "演示数据按固定规则生成，字段结构与实时推演一致。",
                "graph_change_explanation": (
                    f"本轮新增 1 个事件节点、2 个态势节点；"
                    "新增 4 条事件关联、2 条态势关系和 1 条 agent 影响关系。"
                ),
                "information_gain": {
                    "new_information_count": 4,
                    "new_entities_detected": 3,
                    "new_relations_detected": 5,
                    "overall_score": 0.72,
                },
                "interaction_summary": {
                    "session_count": 1,
                    "dialogue_count": len(agent_entities),
                },
                "key_metrics": story.metrics[round_index],
                "agent_summaries": agent_summaries,
                "event_briefs": [
                    {
                        "title": story.event_titles[round_index],
                        "description": story.event_descriptions[round_index],
                        "importance_score": float(event.importance_score),
                        "related_entity_ids": related_ids,
                    }
                ],
            }
            round_summaries.append(round_summary)
            latest_decisions = agent_summaries
            all_states.append(state)
            all_events.append(event)

        run.summary_json = {
            "seeded_demo": True,
            "seed_source": DEMO_INIT_SOURCE,
            "variant": variant,
            "total_rounds": len(round_summaries),
            "total_events": len(round_summaries),
            "agent_count": len(agents),
            "accepted_action_count": sum(item["accepted_action_count"] for item in round_summaries),
            "generated_branch_count": 0,
            "decision_source_counts": {"demo_rule": len(round_summaries) * len(agents)},
            "stop_reason": "completed",
            "llm_usage": {"plan": "demo_seed", "reflection": "demo_seed", "graph_judge": "demo_seed"},
            "phase_timings_ms": {},
            "graph_update_source_counts": {"demo_seed": len(round_summaries)},
            "fallback_counts": {},
            "stagnation": {
                "low_gain_threshold": 0.2,
                "low_gain_rounds_to_stop": 2,
                "exploration_trigger_rounds": 2,
                "max_consecutive_low_gain_rounds": 2,
            },
            "latest_decisions": latest_decisions,
            "round_summaries": round_summaries,
        }
        runs.append({"run": run, "states": [], "events": []})

    # Attach states/events to their matching run without relying on SQLAlchemy
    # relationship collections (the models intentionally use scalar FKs only).
    by_run = {str(item["run"].id): item for item in runs}
    for state in all_states:
        by_run[str(state.run_id)]["states"].append(state)
    for event in all_events:
        by_run[str(event.run_id)]["events"].append(event)

    return {"agents": agents, "runs": runs, "states": all_states, "events": all_events}


def build_showcase_evolution(
    case: ShowcaseCase,
    rowset: dict,
    *,
    now: datetime | None = None,
) -> dict:
    return build_evolution_rows(
        rowset["project"],
        rowset["entities"],
        rowset["relationships"],
        code=case.level,
        domain=case.domain,
        case=case,
        now=now,
    )


def build_hb01_evolution(
    project: Project,
    entities: Sequence[Entity],
    relationships: Sequence[Relationship],
    *,
    now: datetime | None = None,
) -> dict:
    return build_evolution_rows(
        project,
        entities,
        relationships,
        code="HB01",
        domain="汽车制造 × 光电显示",
        now=now,
    )


def seed_evolution_rows(
    db: Session,
    project: Project,
    rows: dict,
    *,
    replace_existing: bool = True,
) -> int:
    """Persist one generated demo row set, replacing prior seeded rows if needed.

    Only runs carrying the demo seed marker are removed.  Non-demo user runs
    are left untouched.  Timeline events do not have a DB-level FK to runs in
    this codebase, so they are deleted explicitly before runs.
    """

    if replace_existing:
        old_runs = db.scalars(select(SimulationRun).where(SimulationRun.project_id == project.id)).all()
        old_run_ids = [
            run.id
            for run in old_runs
            if (run.config_json or {}).get("seed_source") == DEMO_INIT_SOURCE
        ]
        if old_run_ids:
            db.execute(delete(TimelineEvent).where(TimelineEvent.run_id.in_(old_run_ids)))
            db.execute(delete(SimulationRun).where(SimulationRun.id.in_(old_run_ids)))
        for agent in db.scalars(select(Agent).where(Agent.project_id == project.id)).all():
            # Keep older local demos (init_source=marker) and legacy-schema
            # demos (init_source=template, persona_json.demo_seed=marker)
            # replaceable without touching real agents in the project.
            if agent.init_source == DEMO_INIT_SOURCE or (
                (agent.persona_json or {}).get("demo_seed") == DEMO_INIT_SOURCE
            ):
                db.delete(agent)
        db.flush()

    db.add_all(rows["agents"])
    db.flush()
    db.add_all([item["run"] for item in rows["runs"]])
    db.flush()
    db.add_all(rows["states"])
    db.add_all(rows["events"])
    db.flush()
    return len(rows["runs"])
