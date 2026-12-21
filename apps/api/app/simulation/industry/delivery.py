"""Pure, deterministic rules for the industrial delivery drill.

Input is the *confirmed scenario only*. Reference expectations, job payloads and
model prose are never accepted as calculator inputs. All quantities are ints;
costs use integer fen. The module has no database, network or clock access.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from .allocation import allocate_by_priority

RULES_VERSION = "delivery-rules-v1"
OPTION_CODES = ("A", "B", "C")


@dataclass(frozen=True)
class DeliveryIssue:
    path: str
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"path": self.path, "code": self.code, "message": self.message}


class DeliveryValidationError(ValueError):
    """Actionable input failure; safe to serialize to an API 422 response."""

    def __init__(self, issues: Sequence[DeliveryIssue]):
        super().__init__("delivery input validation failed")
        self.issues = list(issues)

    def as_detail(self) -> dict[str, Any]:
        return {
            "code": "invalid_delivery_input",
            "message": "输入未通过规则校验，请核对标记的字段",
            "issues": [issue.as_dict() for issue in self.issues],
        }


def _issue(issues: list[DeliveryIssue], path: str, code: str, message: str) -> None:
    issues.append(DeliveryIssue(path=path, code=code, message=message))


def _nonneg_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _positive_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def _orders(raw: Mapping[str, Any], issues: list[DeliveryIssue]) -> list[dict[str, Any]]:
    raw_orders = raw.get("orders")
    raw_clients = raw.get("clients") or []
    if not isinstance(raw_orders, list) or not raw_orders:
        _issue(issues, "orders", "required", "至少需要一笔订单")
        return []
    if not isinstance(raw_clients, list):
        raw_clients = []
    result: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, value in enumerate(raw_orders):
        if isinstance(value, Mapping):
            demand = value.get("demand", value.get("quantity"))
            client = value.get("client") or (raw_clients[index] if index < len(raw_clients) else f"订单 {index + 1}")
            order_id = str(value.get("id") or value.get("order_id") or f"O-{index + 1:03d}")
            priority = value.get("priority", index + 1)
            unit = value.get("unit")
        else:
            demand = value
            client = raw_clients[index] if index < len(raw_clients) else f"订单 {index + 1}"
            order_id = f"O-{index + 1:03d}"
            priority = index + 1
            unit = None
        if not _nonneg_int(demand) or demand == 0:
            _issue(issues, f"orders[{index}].demand", "positive_integer_required", "订单需求必须为正整数")
            continue
        if not _positive_int(priority):
            _issue(issues, f"orders[{index}].priority", "positive_integer_required", "订单优先级必须为正整数")
            continue
        if order_id in seen:
            _issue(issues, f"orders[{index}].id", "duplicate_order", "订单编号不可重复")
            continue
        seen.add(order_id)
        scenario_unit = raw.get("unit")
        if unit is not None and scenario_unit and unit != scenario_unit:
            _issue(issues, f"orders[{index}].unit", "unit_mismatch", "订单单位与场景交付单位不一致")
        result.append(
            {
                "order_id": order_id,
                "client": str(client),
                "demand": demand,
                "priority": priority,
                "unit": unit or scenario_unit or "",
            }
        )
    return result


def _events(raw: Mapping[str, Any], issues: list[DeliveryIssue]) -> list[dict[str, Any]]:
    source = raw.get("events")
    if source is None and "shock" in raw:
        # The four synthetic fixtures store the post-event B quantity in
        # ``shock``. Do not look at checkpoints: this is still scenario input.
        source = [
            {
                "id": "E05",
                "title": raw.get("change") or "突发事件",
                "target": "B",
                "quantity": raw.get("shock"),
                "source_id": "E05",
            }
        ]
    if source is None:
        return []
    if not isinstance(source, list):
        _issue(issues, "events", "invalid_type", "events 必须为数组")
        return []
    events: list[dict[str, Any]] = []
    for index, event in enumerate(source):
        if not isinstance(event, Mapping):
            _issue(issues, f"events[{index}]", "invalid_type", "事件必须为对象")
            continue
        event_id = str(event.get("id") or "").strip()
        target = str(event.get("target") or "").upper()
        quantity = event.get("quantity")
        if not event_id:
            _issue(issues, f"events[{index}].id", "required", "事件必须包含 id")
            continue
        if target not in {"B", "C"}:
            _issue(issues, f"events[{index}].target", "unsupported_target", "事件只能修改方案 B 或 C 的可增补量")
            continue
        if not _nonneg_int(quantity):
            _issue(issues, f"events[{index}].quantity", "non_negative_integer_required", "事件后的可增补量必须为非负整数")
            continue
        events.append(
            {
                "id": event_id,
                "title": str(event.get("title") or event_id),
                "target": target,
                "quantity": quantity,
                "source_id": str(event.get("source_id") or event_id),
            }
        )
    return events


def validate_scenario(scenario: Mapping[str, Any]) -> list[DeliveryIssue]:
    """Return every actionable input issue. Does not mutate the input."""
    issues: list[DeliveryIssue] = []
    if not isinstance(scenario, Mapping):
        return [DeliveryIssue("scenario", "invalid_type", "场景输入必须为对象")]
    orders = _orders(scenario, issues)
    events = _events(scenario, issues)
    for key in ("finished", "book", "blocked", "incoming", "cap", "budget", "rate"):
        if key not in scenario:
            _issue(issues, key, "required", f"缺少字段 {key}")
    for key in ("finished", "book", "blocked", "incoming", "cap", "budget"):
        if key in scenario and not _nonneg_int(scenario.get(key)):
            _issue(issues, key, "non_negative_integer_required", f"{key} 必须为非负整数")
    rate = scenario.get("rate")
    if "rate" in scenario and (isinstance(rate, bool) or not isinstance(rate, (int, float)) or rate < 0):
        _issue(issues, "rate", "non_negative_number_required", "单位资源产出率必须为非负数")
    if all(isinstance(scenario.get(k), int) and not isinstance(scenario.get(k), bool) for k in ("blocked", "book")):
        if scenario["blocked"] > scenario["book"]:
            _issue(issues, "blocked", "blocked_exceeds_book", "冻结量不可超过账面总量")
    offer = scenario.get("offer")
    price = scenario.get("price")
    if not isinstance(offer, list) or len(offer) != 2 or not all(_nonneg_int(v) for v in offer):
        _issue(issues, "offer", "invalid_offer", "offer 必须为 B、C 两套非负整数可增补量")
    if not isinstance(price, list) or len(price) != 2 or not all(_nonneg_int(v) for v in price):
        _issue(issues, "price", "invalid_price", "price 必须为 B、C 两套非负整数单价")
    for key in ("unit", "ru"):
        value = scenario.get(key)
        if not isinstance(value, str) or not value.strip():
            _issue(issues, key, "required", f"缺少计量单位 {key}")
    ids = [event["id"] for event in events]
    if len(ids) != len(set(ids)):
        _issue(issues, "events", "duplicate_event", "事件编号不可重复")
    return issues


def _parse_orders(raw: Mapping[str, Any]) -> list[dict[str, Any]]:
    issues: list[DeliveryIssue] = []
    orders = _orders(raw, issues)
    if issues:
        raise DeliveryValidationError(issues)
    return orders


def _parse_events(raw: Mapping[str, Any]) -> list[dict[str, Any]]:
    issues: list[DeliveryIssue] = []
    events = _events(raw, issues)
    if issues:
        raise DeliveryValidationError(issues)
    return events


def _event_state(
    raw: Mapping[str, Any],
    active_event_ids: Sequence[str],
    events: list[dict[str, Any]],
) -> tuple[int, int, list[dict[str, Any]]]:
    """Return current B quantity, current C quantity and applied event rows."""
    issues: list[DeliveryIssue] = []
    events_by_id = {event["id"]: event for event in events}
    active: list[str] = []
    for event_id in active_event_ids:
        if event_id not in events_by_id:
            _issue(issues, "event_ids", "unknown_event", f"未找到事件 {event_id}")
        elif event_id not in active:
            active.append(event_id)
    by_target: dict[str, list[dict[str, Any]]] = {"B": [], "C": []}
    for event_id in active:
        event = events_by_id[event_id]
        by_target[event["target"]].append(event)
    for target, items in by_target.items():
        if len(items) > 1:
            _issue(issues, "event_ids", "event_conflict", f"方案 {target} 同时命中多个未定义组合规则的事件")
            for item in items:
                item_issue = DeliveryIssue("event_ids", "event_conflict", f"事件 {item['id']} 与方案 {target} 的其他事件冲突")
                issues.append(item_issue)
    if issues:
        raise DeliveryValidationError(issues)
    offer = raw["offer"]
    quantities = {"B": offer[0], "C": offer[1]}
    applied: list[dict[str, Any]] = []
    for target in ("B", "C"):
        for event in by_target[target]:
            quantities[target] = event["quantity"]
            applied.append(dict(event))
    return quantities["B"], quantities["C"], applied


def _formula(label: str, expression: str, value: int, unit: str, source_ids: list[str] | None = None) -> dict[str, Any]:
    return {"label": label, "expression": expression, "value": value, "unit": unit, "source_ids": source_ids or []}


def compute_comparison(
    scenario: Mapping[str, Any],
    *,
    budget_fen: int,
    active_event_ids: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Compute A/B/C in one scenario state and recommend an eligible option.

    The caller owns the frozen scenario. Changing an event or budget passes new
    conditions only; the original mapping is never mutated.
    """
    issues = validate_scenario(scenario)
    if isinstance(budget_fen, bool) or not isinstance(budget_fen, int) or budget_fen < 0:
        issues.append(DeliveryIssue("budget_fen", "non_negative_integer_required", "预算必须为非负整数（单位：分）"))
    if issues:
        raise DeliveryValidationError(issues)
    orders = _parse_orders(scenario)
    events = _parse_events(scenario)
    active_ids = list(active_event_ids or [])
    b_quantity, c_quantity, applied_events = _event_state(scenario, active_ids, events)

    finished: int = scenario["finished"]
    gross_resource: int = scenario["book"]
    blocked: int = scenario["blocked"]
    incoming: int = scenario["incoming"]
    rate: float = scenario["rate"]
    cap: int = scenario["cap"]
    demand = sum(order["demand"] for order in orders)
    net_resource = gross_resource - blocked
    base_resource = net_resource + incoming
    unit = str(scenario.get("unit") or "")
    ru = str(scenario.get("ru") or "")
    titles = {
        "A": str(scenario.get("baseline_title") or "维持原案"),
        "B": str(scenario.get("b") or "增补 B"),
        "C": str(scenario.get("c") or "增补 C"),
    }
    quantities = {"A": 0, "B": b_quantity, "C": c_quantity}
    prices = {"A": 0, "B": scenario["price"][0], "C": scenario["price"][1]}
    options: list[dict[str, Any]] = []
    for index, code in enumerate(OPTION_CODES):
        x = quantities[code]
        unit_price = prices[code]
        cost_fen = x * unit_price * 100
        available_resource = base_resource + x
        # Decimal-free integer math for integer rates; float rates use Decimal
        # to preserve the business rule's floor while tolerating 0.5 etc.
        if isinstance(rate, int):
            unlimited_output = (available_resource * rate // 1)
        else:
            from decimal import Decimal, ROUND_FLOOR

            unlimited_output = int((Decimal(available_resource) * Decimal(str(rate))).to_integral_value(rounding=ROUND_FLOOR))
        new_output = min(cap, max(0, unlimited_output))
        delivery = min(demand, finished + new_output)
        gap = demand - delivery
        allocation = allocate_by_priority(orders, delivery)
        reasons: list[dict[str, str]] = []
        if cost_fen > budget_fen:
            reasons.append(
                {
                    "code": "budget_exceeded",
                    "message": f"增量费用 ¥{cost_fen / 100:,.2f} 超过预算 ¥{budget_fen / 100:,.2f}",
                }
            )
        eligible = not reasons
        formulas = [
            _formula("净可用资源", f"{gross_resource} − {blocked} + {incoming}", base_resource, ru, ["E02"]),
            _formula("本轮可用增补", f"{x} × ¥{unit_price}", x, ru),
            _formula("新增产出", f"min({cap}, floor(({base_resource} + {x}) × {rate:g}))", new_output, unit, ["E03"]),
            _formula("到期可交量", f"min({demand}, {finished} + {new_output})", delivery, unit),
            _formula("缺口", f"{demand} − {delivery}", gap, unit),
            _formula("增量费用", f"{x} × {unit_price} 元", cost_fen // 100, "元"),
        ]
        options.append(
            {
                "code": code,
                "title": titles[code],
                "fixed_index": index,
                "incremental_quantity": x,
                "incremental_unit": ru,
                "unit_price_yuan": unit_price,
                "cost_fen": cost_fen,
                "cost_yuan": cost_fen // 100,
                "new_output": new_output,
                "delivery": delivery,
                "gap": gap,
                "fulfillment_rate": round(delivery / demand, 6) if demand else 0.0,
                "allocation": allocation,
                "eligible": eligible,
                "reasons": reasons,
                "formulas": formulas,
                "blocked_by_budget": cost_fen > budget_fen,
            }
        )

    eligible_options = [option for option in options if option["eligible"]]
    ranked = sorted(eligible_options, key=lambda item: (item["gap"], item["cost_fen"], item["code"]))
    recommended = ranked[0]["code"] if ranked else None
    for rank, option in enumerate(ranked, start=1):
        option["rank"] = rank
        option["recommended"] = option["code"] == recommended
    for option in options:
        option.setdefault("rank", None)
        option.setdefault("recommended", False)
    # Put options back in stable A/B/C order for display.
    options.sort(key=lambda item: item["fixed_index"])
    return {
        "schema_version": "industry.comparison.v1",
        "rules_version": RULES_VERSION,
        "scenario_code": str(scenario.get("code") or ""),
        "title": str(scenario.get("title") or ""),
        "conditions": {"budget_fen": budget_fen, "event_ids": sorted(active_ids)},
        "basis": {
            "demand": demand,
            "finished": finished,
            "book": gross_resource,
            "blocked": blocked,
            "incoming": incoming,
            "net_resource": net_resource,
            "base_resource": base_resource,
            "rate": rate,
            "capacity": cap,
            "unit": unit,
            "resource_unit": ru,
        },
        "orders": orders,
        "options": options,
        "recommended": recommended,
        "recommendation_reason": (
            f"在预算内先比较缺口、再比较增量费用；推荐 {recommended}。"
            if recommended
            else "当前没有预算内可行方案，请调整预算或资源条件。"
        ),
        "applied_events": applied_events,
        "exclusion_groups": [{"code": "EX-01", "option_codes": ["B", "C"], "rule": "整包二选一"}],
        "assumptions": ["同一截止时点", "同一紧缺资源", "一次性整包可用量", "按订单优先级逐笔分配", "采纳后生成行动清单并跟踪复盘"],
    }
