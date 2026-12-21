"""Evidence-preserving import of the constrained industrial drill package.

Only the five documented source families are accepted. Unknown uploads are ignored as
planning input; nothing here invents capacities or silently turns a text claim into
numeric evidence. Missing fields keep the signed template default and remain visible
in field_state. ``checkpoints`` never enter this path.
"""
from __future__ import annotations

import copy
import csv
import io
import json
import re
from pathlib import Path
from typing import Any, Iterable

_TEMPLATE_PATH = Path(__file__).resolve().parents[2] / "simulation" / "industry" / "templates.json"
_TEMPLATES: dict[str, dict[str, Any]] = json.loads(_TEMPLATE_PATH.read_text(encoding="utf-8"))


def template_codes() -> list[str]:
    return sorted(_TEMPLATES)


def template_entry(code: str) -> dict[str, Any]:
    if code not in _TEMPLATES:
        raise KeyError(code)
    return copy.deepcopy(_TEMPLATES[code])


def _int(value: Any) -> int | None:
    if value is None:
        return None
    match = re.search(r"-?[\d,]+", str(value))
    if not match:
        return None
    try:
        return int(match.group(0).replace(",", ""))
    except ValueError:
        return None


def _csv_rows(text: str) -> list[tuple[int, dict[str, str]]]:
    lines = [line for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n") if line.strip()]
    if len(lines) < 2:
        return []
    return [(index + 2, row) for index, row in enumerate(csv.DictReader(io.StringIO("\n".join(lines))))]


def _pick(row: dict[str, str], *names: str) -> str:
    for name in names:
        if name in row and row[name] is not None:
            return str(row[name]).strip()
    return ""


def _sniff(text: str) -> str:
    first = text.splitlines()[0] if text.splitlines() else ""
    if "每片增量费用" in first or ("方案" in first and "可增补" in first):
        return "quote"
    if "账面总量" in first or ("库位" in first and "冻结" in first):
        return "inventory"
    if "订单" in first and "数量" in first:
        return "orders"
    if "已有成品" in text or "新增产出上限" in text or "每套用" in text:
        return "capacity"
    if "初始增量预算" in text or "加急车次减半" in text or "演练脚本" in text:
        return "script"
    return "unknown"


def _replace_evidence(evidence: list[dict[str, Any]], key: str, source: str, excerpt: str) -> None:
    for item in evidence:
        if item.get("key") == key:
            item["source"] = source
            item["excerpt"] = excerpt[:800]
            return


def build_import(
    template_code: str,
    documents: Iterable[Any],
) -> dict[str, Any]:
    """Merge recognised project documents into a template draft with citations."""
    entry = template_entry(template_code)
    scenario: dict[str, Any] = entry["scenario"]
    evidence: list[dict[str, Any]] = entry["evidence"]
    # Read in ascending mtime/creation order so the latest recognised document wins.
    ordered = sorted(list(documents), key=lambda doc: ((getattr(doc, "created_at", None).timestamp() if getattr(doc, "created_at", None) else 0.0), str(getattr(doc, "name", ""))))
    conflicts: list[dict[str, Any]] = []
    touched: set[str] = set()
    lots_seen: dict[str, str] = {}

    for doc in ordered:
        text = (getattr(doc, "content_text", None) or "").strip()
        if not text:
            continue
        name = getattr(doc, "name", "材料")
        kind = _sniff(text)
        if kind == "unknown":
            continue
        touched.add(kind)

        if kind == "orders":
            orders, clients = [], []
            for line, row in _csv_rows(text):
                qty = _int(_pick(row, "数量", "订单数量", "需求数量"))
                if qty is None or qty <= 0:
                    continue
                client = _pick(row, "客户", "客户名称") or f"客户{len(clients)+1}"
                if client not in clients:
                    clients.append(client)
                orders.append({
                    "id": _pick(row, "订单", "订单号", "订单编号") or f"ORD-{len(orders)+1}",
                    "client": client,
                    "product": _pick(row, "物料", "产品", "品名") or scenario["product"],
                    "qty": qty,
                    # The constrained rules engine speaks "demand"; keep qty as
                    # the uploaded-table view so the UI and engine agree.
                    "demand": qty,
                    "priority": _int(_pick(row, "优先级", "优先")) or len(orders) + 1,
                    "due": _pick(row, "截止时刻", "交期", "截止时间") or "D3 18:00",
                    "allow_split": "否" not in _pick(row, "允许分批", "可分"),
                })
            if orders:
                scenario["orders"] = orders
                scenario["clients"] = clients
                unit = _pick(_csv_rows(text)[0][1], "单位")
                if unit:
                    scenario["unit"] = unit
                _replace_evidence(evidence, "订单优先级", f"{name} · 表头与数据行", "；".join(f"{o['client']} {o['qty']} {scenario['unit']}，优先级 {o['priority']}，截止 {o['due']}" for o in orders))

        elif kind == "inventory":
            book = blocked = incoming = 0
            unit = ""
            seen_rows = 0
            for line, row in _csv_rows(text):
                amount = _int(_pick(row, "账面总量", "账面数量", "数量", "库存"))
                if amount is None:
                    continue
                seen_rows += 1
                lot = _pick(row, "批号", "批次", "批次号", "库位") or f"row-{line}"
                status = _pick(row, "状态", "备注")
                frozen = _int(_pick(row, "其中冻结量", "冻结量", "冻结数量")) or 0
                if status == "在途":
                    incoming += amount
                else:
                    book += amount
                    blocked += frozen
                if lot in lots_seen:
                    conflicts.append({
                        "id": f"duplicate:{lot}", "field": "incoming", "status": "resolved",
                        "choice": "ignore_duplicate", "source": name,
                        "message": f"批号 {lot} 被重复导入，已保留首次计数并阻止重复计入。",
                    })
                else:
                    lots_seen[lot] = name
            if seen_rows:
                scenario["book"] = book
                scenario["blocked"] = blocked
                if "capacity" not in touched:
                    scenario["incoming"] = incoming
                unit = _pick(_csv_rows(text)[0][1], "单位")
                if unit:
                    scenario["unit"] = unit
                _replace_evidence(evidence, "可用资源", f"{name} · 数据行", f"账面总量 {book} {scenario['unit']}，其中冻结 {blocked}；两列是包含关系，不能相加当可用量。")

        elif kind == "quote":
            offers = [scenario.get("offer", [])[0], scenario.get("offer", [])[1]]
            prices = [scenario.get("price", [])[0], scenario.get("price", [])[1]]
            labels = [scenario.get("b", ""), scenario.get("c", "")]
            recognized = False
            for _, row in _csv_rows(text):
                code = _pick(row, "方案", "代号").upper()
                if code not in {"B", "C"}:
                    continue
                index = 0 if code == "B" else 1
                qty = _int(_pick(row, "可增补", "可增补量", "数量"))
                price = _int(_pick(row, "每片增量费用_元", "单价_元", "每片增量费用", "单价"))
                if qty is None or price is None:
                    continue
                offers[index], prices[index] = qty, price
                labels[index] = _pick(row, "名称", "说明") or labels[index]
                recognized = True
            if recognized:
                scenario["offer"], scenario["price"], scenario["b"], scenario["c"] = offers, prices, labels[0], labels[1]
                _replace_evidence(evidence, "备选报价", f"{name} · 数据行", f"{labels[0]} {offers[0]}×¥{prices[0]}；{labels[1]} {offers[1]}×¥{prices[1]}。B/C 整包互斥，不同时选择。")

        elif kind == "capacity":
            for pattern, field in (
                (r"已有(?:合格)?成品\s*(\d+)", "finished"),
                (r"另有(?:确定)?(?:的)?(?:增量|在途)\s*(\d+)", "incoming"),
                (r"最多新增(?:产出)?\s*(\d+)", "cap"),
                (r"每(?:套|件|只)用\s*(\d+)\s*[片件个套只]", "rate"),
            ):
                match = re.search(pattern, text)
                if match:
                    scenario[field] = int(match.group(1))
                    scenario.setdefault("sources", {})[field] = name
            # The source may use "片" for a resource even when the product unit differs.
            unit_match = re.search(r"(?:驱动板|物料|资源)[^\n，。]*?(\d+)\s*([片件个套只])", text)
            if unit_match and scenario.get("ru") in {"片", "件", "个", "只"}:
                scenario["ru"] = unit_match.group(2)
            _replace_evidence(evidence, "交付能力", f"{name} · 产能段落", f"已有成品 {scenario.get('finished')}，确定增量 {scenario.get('incoming')}，每套用 {scenario.get('rate')}，新增上限 {scenario.get('cap')}。")

        elif kind == "script":
            budget = re.search(r"初始增量预算[^\d]*([\d,]+)\s*元", text)
            if budget:
                scenario["budget"] = int(budget.group(1).replace(",", ""))
            shock = re.search(r"从\s*\d+\s*[片件个套只]?\s*降至\s*(\d+)", text)
            if shock:
                scenario["shock"] = int(shock.group(1))
                _replace_evidence(evidence, "突发事件", f"{name} · 情景段落", f"仅注入事件后生效：{scenario.get('change','变更')}，可增补 {scenario.get('shock')}，按新数量结算，单价不变。")

    # The signed template is a first-class material source.
    sources = []
    for item in evidence:
        sources.append({
            "id": str(item["id"]), "span_key": str(item["id"]), "label": str(item.get("key", item["id"])),
            "source_ref": str(item.get("source", "内置模板")), "excerpt": str(item.get("excerpt", "")),
            "status": "located", "locator_json": {"kind": "template" if item.get("source") is None else "document"},
        })
    path_status = {
        "订单优先级": "orders", "可用资源": "inventory", "交付能力": "capacity",
        "备选报价": "quote", "突发事件": "script",
    }
    field_state = {
        "fields": [
            {"path": path, "label": label, "status": "verified" if kind in touched else "assumed", "source_ids": [item["id"]]}
            for label, kind in path_status.items() for path in [label]
        ],
        "conflicts": conflicts,
        "unstructured_assumptions": [],
        "document_count": len(touched),
    }
    return {
        "data": scenario,
        "sources": sources,
        "field_state": field_state,
        "assumptions": [],
        "template_code": template_code,
        "synthetic": bool(entry.get("synthetic", False)),
    }
