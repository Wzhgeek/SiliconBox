"""HB-01 packaged evidence + decision graph seed.

The five synthetic HB-01 source documents are embedded verbatim here so seeding
never depends on the repository's ``plan/`` directory at runtime. Everything is
written through the existing ``Document`` / ``Entity`` / ``Relationship``
tables; deterministic UUID5 ids and ``dedup_key`` values make seeding idempotent
per project. Existing, non-seed rows in the project are never deleted.
"""

from __future__ import annotations

import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.extraction import Entity, Relationship
from app.models.industry import IndustryDraft, IndustrySnapshot
from app.models.project import Document, Project
from app.schemas.industry import IndustryEvidenceCoverage, IndustryGraphSeedResponse
from app.services.graph_service import GraphService

HB01_TEMPLATE_CODE = "HB-01"
HB01_SEED_SOURCE = "hb01-demo"
HB01_DOCUMENT_SOURCE_TYPE = "industry_demo"
HB01_ENTITY_DEDUP_PREFIX = "hb01:entity:"
HB01_RELATIONSHIP_DEDUP_PREFIX = "hb01:rel:"
_UUID_NAMESPACE = uuid.uuid5(uuid.NAMESPACE_URL, "siliconbox/industry/hb01/decision-graph")


@dataclass(frozen=True)
class Hb01Evidence:
    code: str
    label: str
    filename: str
    file_type: str
    source_ref: str
    excerpt: str
    content: str


HB01_EVIDENCE: tuple[Hb01Evidence, ...] = (
    Hb01Evidence(
        code="E01",
        label="订单优先级",
        filename="订单.csv",
        file_type="csv",
        source_ref="订单.csv · 行 2–3",
        excerpt="O-101 800 套优先级 1；O-102 400 套优先级 2；均须 D3 18:00 前交付且允许分批。",
        content=(
            "订单,客户,物料,数量,单位,优先级,截止时刻,允许分批\n"
            "O-101,襄阳整车厂,显示模组,800,套,1,D3 18:00,是\n"
            "O-102,十堰装配厂,显示模组,400,套,2,D3 18:00,是\n"
        ),
    ),
    Hb01Evidence(
        code="E02",
        label="账面与冻结",
        filename="台账.csv",
        file_type="csv",
        source_ref="台账.csv · 行 2",
        excerpt="武汉厂原料库驱动板账面总量 600 片，其中冻结量 120 片，冻结批号 L-120，待检不可用。",
        content=(
            "库位,物料,账面总量,其中冻结量,单位,冻结批号,状态\n"
            "武汉厂原料库,驱动板,600,120,片,L-120,待检不可用\n"
        ),
    ),
    Hb01Evidence(
        code="E03",
        label="成品、来料与产能",
        filename="产能.md",
        file_type="md",
        source_ref="产能.md · 第 1 段",
        excerpt=(
            "已有 360 套成品，另有 120 片驱动板 D1 到厂且不在账面；单耗 1 片/套，"
            "冻结量不得使用，至 D3 18:00 最多新增 840 套。"
        ),
        content=(
            "武汉模组厂已有 360 套合格成品，与驱动板库存分开核算。另有 120 片驱动板确定在 D1 到厂，不在当前账面总量中。"
            "每套模组消耗 1 片合格驱动板，台账冻结量不得使用。至 D3 18:00 最多新增 840 套。"
            "假设所有按期到料均能在有效窗口内完成组装、检验和交接。\n"
            "\n"
            "数量按整数核算，采用当前冻结的产能与到料条件。\n"
        ),
    ),
    Hb01Evidence(
        code="E04",
        label="报价与互斥",
        filename="报价.csv",
        file_type="csv",
        source_ref="报价.csv · 行 2–3",
        excerpt=(
            "B 跨仓加急 240 片、每片 80 元；C 本地调拨 180 片、每片 50 元；"
            "均 D2 08:00 前到厂、已核准，同属互斥组 EX-01。"
        ),
        content=(
            "方案,名称,可增补,单位,每片增量费用_元,最迟到厂,资质,互斥组\n"
            "B,跨仓加急,240,片,80,D2 08:00,已核准,EX-01\n"
            "C,本地调拨,180,片,50,D2 08:00,已核准,EX-01\n"
        ),
    ),
    Hb01Evidence(
        code="E05",
        label="车次减半",
        filename="演练脚本.md",
        file_type="md",
        source_ref="演练脚本.md · 第 1–2 段",
        excerpt=(
            "黄石供方 240 片驱动板延误 48 小时至 D4，不计入 D3；初始增量预算 20,000 元；"
            "可注入“加急车次减半”，B 从 240 降至 120 片、单价不变。"
        ),
        content=(
            "D0 08:00，黄石原供方告知一批 240 片驱动板将延误 48 小时，原定 D2 08:00 的该批到货改至 D4，不计入 D3 可用量。"
            "它与 D1 确定来料、两份增补报价均不同。初始增量预算 20,000 元，按优先级分批交付。只能采用一份整包报价，也可维持原案不追加支出。\n"
            "\n"
            "D0 10:00，主持人可选择注入“加急车次减半”。若注入，跨仓加急可提供量从 240 片降至 120 片，按新数量结算，单价不变，本地调拨不受影响。"
            "尚未下单，允许重选。未注入时，参与角色不得提前获得这条消息。\n"
            "\n"
            "以上事件、参与方、报价与数量均已纳入本次推演。\n"
        ),
    ),
)

_EVIDENCE_BY_CODE = {item.code: item for item in HB01_EVIDENCE}


def _source_names(codes: tuple[str, ...]) -> str:
    return "；".join(_EVIDENCE_BY_CODE[code].filename for code in codes)


def _node(
    key: str,
    entity_type: str,
    name: str,
    summary: str,
    evidence: tuple[str, ...],
    attrs: dict[str, Any],
) -> dict[str, Any]:
    return {
        "key": key,
        "entity_type": entity_type,
        "name": name,
        "summary": summary,
        "description": "",
        "evidence": evidence,
        "attrs": {
            **attrs,
            "evidence_codes": list(evidence),
            "source": _source_names(evidence),
            "template_code": HB01_TEMPLATE_CODE,
            "seed_source": HB01_SEED_SOURCE,
        },
    }


def _edge(
    source_key: str,
    target_key: str,
    relation_type: str,
    evidence: tuple[str, ...],
    attrs: dict[str, Any] | None = None,
    *,
    weight: float | None = None,
) -> dict[str, Any]:
    return {
        "key": f"{source_key}>{target_key}",
        "from": source_key,
        "to": target_key,
        "relation_type": relation_type,
        "evidence": evidence,
        "attrs": {
            **(attrs or {}),
            "evidence_codes": list(evidence),
            "source": _source_names(evidence),
            "template_code": HB01_TEMPLATE_CODE,
            "seed_source": HB01_SEED_SOURCE,
        },
        "weight": weight,
    }


HB01_NODES: tuple[dict[str, Any], ...] = (
    # ── 事件 ────────────────────────────────────────────────────────────────
    _node(
        "EVT-DELAY",
        "event",
        "黄石供方延期 48 小时",
        "黄石原供方一批 240 片驱动板由 D2 08:00 延至 D4 到厂，不计入 D3 18:00 可用量；与 D1 确定来料、两份增补报价均不同。",
        ("E05",),
        {
            "event_code": "黄石供方延期",
            "delay_hours": 48,
            "quantity": 240,
            "unit": "片",
            "original_arrival": "D2 08:00",
            "new_arrival": "D4",
        },
    ),
    _node(
        "EVT-SHOCK",
        "event",
        "E05 加急车次减半",
        "D0 10:00 可注入：跨仓加急 B 可提供量从 240 片降至 120 片，按新数量结算、单价不变，本地调拨 C 不受影响；尚未下单，允许重选。",
        ("E05",),
        {
            "event_code": "E05 加急车次减半",
            "target": "B（跨仓加急）",
            "quantity_before": 240,
            "quantity_after": 120,
            "unit": "片",
            "price_unchanged": True,
        },
    ),
    # ── 组织 ────────────────────────────────────────────────────────────────
    _node(
        "ORG-SUPPLIER",
        "org",
        "黄石驱动板供方",
        "黄石原供方，原定 D2 08:00 交付的 240 片驱动板延误 48 小时至 D4 到厂。",
        ("E05",),
        {"role": "原供方", "material": "驱动板", "location": "黄石"},
    ),
    _node(
        "ORG-PLANT",
        "org",
        "武汉模组厂",
        "武汉模组厂持有 360 套合格成品与驱动板原料库存；至 D3 18:00 最多新增 840 套，按优先级分批交付。",
        ("E02", "E03"),
        {"role": "模组厂", "location": "武汉", "warehouse": "武汉厂原料库"},
    ),
    _node(
        "ORG-CUSTOMER-XY",
        "org",
        "襄阳整车厂",
        "O-101 客户：800 套显示模组，优先级 1，D3 18:00 前交付，允许分批。",
        ("E01",),
        {"role": "客户", "priority": 1, "order_id": "O-101"},
    ),
    _node(
        "ORG-CUSTOMER-SY",
        "org",
        "十堰装配厂",
        "O-102 客户：400 套显示模组，优先级 2，D3 18:00 前交付，允许分批。",
        ("E01",),
        {"role": "客户", "priority": 2, "order_id": "O-102"},
    ),
    # ── 资源 ────────────────────────────────────────────────────────────────
    _node(
        "RES-DB-BOOK",
        "resource",
        "驱动板账面库存 600 片",
        "武汉厂原料库驱动板账面总量 600 片，其中冻结量 120 片（L-120，待检不可用）；与另送的 120 片 D1 来料分开核算。",
        ("E02",),
        {"material": "驱动板", "book_qty": 600, "unit": "片", "warehouse": "武汉厂原料库"},
    ),
    _node(
        "RES-DB-FROZEN",
        "resource",
        "冻结批次 L-120（120 片）",
        "冻结批号 L-120，状态待检不可用，冻结量不得用于生产。",
        ("E02",),
        {"batch": "L-120", "quantity": 120, "unit": "片", "status": "待检不可用"},
    ),
    _node(
        "RES-DB-INT",
        "resource",
        "D1 确定来料 120 片",
        "另有 120 片驱动板确定在 D1 到厂，不在当前账面总量中；与黄石延误批次不是同一批。",
        ("E03",),
        {"quantity": 120, "unit": "片", "arrival": "D1", "in_book": False},
    ),
    _node(
        "RES-DB-DELAYED",
        "resource",
        "延误批次 240 片（D4 到厂）",
        "黄石供方一批 240 片驱动板原定 D2 08:00 到货，延误 48 小时后改至 D4，不计入 D3 18:00 可用量。",
        ("E05",),
        {
            "quantity": 240,
            "unit": "片",
            "original_arrival": "D2 08:00",
            "new_arrival": "D4",
            "included_in_d3": False,
        },
    ),
    _node(
        "RES-FG",
        "resource",
        "合格成品库存 360 套",
        "武汉模组厂已有 360 套合格成品，与驱动板库存分开核算。",
        ("E03",),
        {"quantity": 360, "unit": "套", "grade": "合格"},
    ),
    _node(
        "RES-CAP",
        "resource",
        "D3 18:00 前最多新增 840 套",
        "至 D3 18:00 最多新增 840 套；假设所有按期到料均能在有效窗口内完成组装、检验和交接。",
        ("E03",),
        {"max_new_output": 840, "unit": "套", "deadline": "D3 18:00"},
    ),
    _node(
        "RES-PRODUCT",
        "resource",
        "显示模组",
        "每套显示模组消耗 1 片合格驱动板；订单物料为显示模组，单位套。",
        ("E01", "E03"),
        {"material": "显示模组", "unit": "套", "board_per_set": 1},
    ),
    _node(
        "RES-OUTPUT",
        "resource",
        "基准可交付量 960 套（需求 1200 套）",
        "360 套成品 + 600 片可用驱动板 × 1 片/套 = 960 套；对 1200 套总需求缺口 240 套，按优先级先满足 O-101。",
        ("E01", "E02", "E03"),
        {
            "baseline_delivery": 960,
            "demand": 1200,
            "shortfall": 240,
            "unit": "套",
            "formula": "360 成品 + (600 账面 − 120 冻结 + 120 来料) × 1 = 960",
        },
    ),
    # ── 订单 ────────────────────────────────────────────────────────────────
    _node(
        "ORD-101",
        "order",
        "订单 O-101（800 套·优先级 1）",
        "襄阳整车厂 800 套显示模组，优先级 1，截止 D3 18:00，允许分批。",
        ("E01",),
        {
            "order_id": "O-101",
            "quantity": 800,
            "unit": "套",
            "priority": 1,
            "due": "D3 18:00",
            "allow_partial": True,
        },
    ),
    _node(
        "ORD-102",
        "order",
        "订单 O-102（400 套·优先级 2）",
        "十堰装配厂 400 套显示模组，优先级 2，截止 D3 18:00，允许分批。",
        ("E01",),
        {
            "order_id": "O-102",
            "quantity": 400,
            "unit": "套",
            "priority": 2,
            "due": "D3 18:00",
            "allow_partial": True,
        },
    ),
    # ── 方案 / 报价 ─────────────────────────────────────────────────────────
    _node(
        "OPT-A",
        "offer",
        "方案 A：维持原案（不追加）",
        "不采用增补报价、不追加支出；基准可交付 960 套（成品 360 + 新增 600），缺口 240 套，O-102 未满足。",
        ("E01", "E02", "E03", "E05"),
        {
            "option_code": "A",
            "increment_qty": 0,
            "unit": "套",
            "cost_yuan": 0,
            "delivery": 960,
            "gap": 240,
        },
    ),
    _node(
        "OPT-B",
        "offer",
        "方案 B：跨仓加急（240 片 / ¥80）",
        "已核准整包报价，240 片、每片增量费用 80 元，最迟 D2 08:00 到厂，属互斥组 EX-01。未注入 E05 时可交付 1200 套（费用 19,200 元）；注入后增补量减半至 120 片、按新数量结算（9,600 元），可交付 1080 套、缺口 120 套。",
        ("E04", "E05"),
        {
            "option_code": "B",
            "increment_qty": 240,
            "shock_qty": 120,
            "unit_price_yuan": 80,
            "cost_yuan": 19200,
            "shock_cost_yuan": 9600,
            "arrival": "D2 08:00",
        },
    ),
    _node(
        "OPT-C",
        "offer",
        "方案 C：本地调拨（180 片 / ¥50）",
        "已核准整包报价，180 片、每片 50 元，最迟 D2 08:00 到厂，属互斥组 EX-01；不受 E05 加急车次减半影响。可交付 1140 套（费用 9,000 元），缺口 60 套。",
        ("E04", "E05"),
        {
            "option_code": "C",
            "increment_qty": 180,
            "unit_price_yuan": 50,
            "cost_yuan": 9000,
            "arrival": "D2 08:00",
            "shock_sensitive": False,
        },
    ),
    # ── 约束 ────────────────────────────────────────────────────────────────
    _node(
        "CON-BUDGET",
        "constraint",
        "增量预算上限 20,000 元",
        "初始增量预算 20,000 元；只能采用一份整包报价，也可维持原案不追加支出。",
        ("E05",),
        {"limit_yuan": 20000, "unit": "元", "applies_to": "增量报价"},
    ),
    _node(
        "CON-EX01",
        "constraint",
        "EX-01 整包互斥（B 或 C 二选一）",
        "报价 B 与 C 同属互斥组 EX-01，只能采用一份整包报价；尚未下单，允许重选。",
        ("E04", "E05"),
        {"group": "EX-01", "options": ["B", "C"], "rule": "整包二选一"},
    ),
    _node(
        "CON-DEADLINE",
        "constraint",
        "D3 18:00 交付截止（允许分批）",
        "两张订单截止时刻均为 D3 18:00，均允许分批交付；按优先级分批交付（先 O-101 后 O-102）。",
        ("E01", "E05"),
        {"deadline": "D3 18:00", "allow_partial": True, "priority_order": [1, 2]},
    ),
    _node(
        "CON-FROZEN",
        "constraint",
        "冻结量 120 片不得使用",
        "台账冻结量 120 片（L-120，待检不可用）不得用于生产，不得计入可交付量。",
        ("E02", "E03"),
        {"blocked_qty": 120, "unit": "片", "rule": "冻结量不得使用"},
    ),
) + tuple(
    {
        "key": evidence.code,
        "entity_type": "evidence",
        "name": f"{evidence.code} · {evidence.label}",
        "summary": evidence.excerpt,
        "description": "",
        "evidence": (evidence.code,),
        "attrs": {
            "evidence_code": evidence.code,
            "label": evidence.label,
            "excerpt": evidence.excerpt,
            "evidence_codes": [evidence.code],
            "source": evidence.source_ref,
            "template_code": HB01_TEMPLATE_CODE,
            "seed_source": HB01_SEED_SOURCE,
        },
    }
    for evidence in HB01_EVIDENCE
)

HB01_EDGES: tuple[dict[str, Any], ...] = (
    # ── 供方延误影响链 ──────────────────────────────────────────────────────
    _edge(
        "ORG-SUPPLIER",
        "EVT-DELAY",
        "触发延期",
        ("E05",),
        {"delay_hours": 48, "quantity": 240, "unit": "片"},
    ),
    _edge(
        "EVT-DELAY",
        "RES-DB-DELAYED",
        "延至 D4 到厂",
        ("E05",),
        {"new_arrival": "D4", "original_arrival": "D2 08:00", "quantity": 240},
    ),
    _edge(
        "RES-DB-DELAYED",
        "RES-OUTPUT",
        "不计入 D3 可用量",
        ("E05",),
        {"excluded_qty": 240, "unit": "片", "new_arrival": "D4"},
        weight=240,
    ),
    _edge(
        "RES-DB-DELAYED",
        "RES-DB-INT",
        "区别于 D1 确定来料",
        ("E05",),
        {"quantity": 240, "unit": "片"},
    ),
    # ── 库存、来料、成品、产能 → 可交付量 ────────────────────────────────
    _edge(
        "RES-DB-FROZEN",
        "RES-DB-BOOK",
        "包含于账面库存",
        ("E02",),
        {"quantity": 120, "unit": "片", "batch": "L-120"},
    ),
    _edge(
        "RES-DB-BOOK",
        "RES-OUTPUT",
        "扣冻结后形成可用量",
        ("E02", "E03"),
        {"book_qty": 600, "frozen_qty": 120, "unit": "片"},
        weight=480,
    ),
    _edge(
        "RES-DB-INT",
        "RES-OUTPUT",
        "计入 D3 可用资源",
        ("E03",),
        {"quantity": 120, "unit": "片", "arrival": "D1"},
        weight=120,
    ),
    _edge(
        "RES-DB-FROZEN",
        "RES-OUTPUT",
        "冻结量不得计入",
        ("E02", "E03"),
        {"excluded_qty": 120, "unit": "片"},
    ),
    _edge(
        "CON-FROZEN",
        "RES-OUTPUT",
        "排除冻结量",
        ("E02", "E03"),
        {"blocked_qty": 120, "unit": "片"},
    ),
    _edge(
        "RES-FG",
        "RES-OUTPUT",
        "形成成品供给",
        ("E03",),
        {"quantity": 360, "unit": "套"},
        weight=360,
    ),
    _edge("ORG-PLANT", "RES-FG", "持有合格成品", ("E03",), {"quantity": 360, "unit": "套"}),
    _edge("ORG-PLANT", "RES-CAP", "具有产能", ("E03",), {"max_new_output": 840, "unit": "套"}),
    _edge("ORG-PLANT", "RES-PRODUCT", "装配显示模组", ("E03",), {"site": "武汉"}),
    _edge("ORG-PLANT", "RES-DB-BOOK", "持有原料库存", ("E02",), {"warehouse": "武汉厂原料库"}),
    _edge("RES-PRODUCT", "RES-DB-BOOK", "单耗 1 片/套", ("E03",), {"board_per_set": 1}),
    _edge(
        "RES-CAP",
        "RES-OUTPUT",
        "限制新增产出",
        ("E03",),
        {"max_new_output": 840, "unit": "套"},
    ),
    # ── 订单、客户与交期 ────────────────────────────────────────────────────
    _edge("CON-DEADLINE", "ORD-101", "约束交付时刻", ("E01",), {"deadline": "D3 18:00"}),
    _edge("CON-DEADLINE", "ORD-102", "约束交付时刻", ("E01",), {"deadline": "D3 18:00"}),
    _edge("ORG-CUSTOMER-XY", "ORD-101", "提交订单", ("E01",), {"customer": "襄阳整车厂"}),
    _edge("ORG-CUSTOMER-SY", "ORD-102", "提交订单", ("E01",), {"customer": "十堰装配厂"}),
    _edge(
        "ORD-101",
        "RES-PRODUCT",
        "需求显示模组",
        ("E01",),
        {"quantity": 800, "unit": "套", "priority": 1},
        weight=800,
    ),
    _edge(
        "ORD-102",
        "RES-PRODUCT",
        "需求显示模组",
        ("E01",),
        {"quantity": 400, "unit": "套", "priority": 2},
        weight=400,
    ),
    _edge("ORG-PLANT", "ORD-101", "承接订单", ("E01",), {"priority": 1}),
    _edge("ORG-PLANT", "ORD-102", "承接订单", ("E01",), {"priority": 2}),
    # ── E05 加急车次减半 → 方案 ─────────────────────────────────────────────
    _edge(
        "EVT-SHOCK",
        "OPT-B",
        "削减可增补量",
        ("E05",),
        {"quantity_before": 240, "quantity_after": 120, "unit": "片"},
    ),
    _edge(
        "EVT-SHOCK",
        "OPT-C",
        "不产生影响",
        ("E05",),
        {"quantity": 180, "unit": "片", "affected": False},
    ),
    # ── 约束 → 方案 ─────────────────────────────────────────────────────────
    _edge(
        "CON-BUDGET",
        "OPT-A",
        "受预算约束（不追加）",
        ("E05",),
        {"cost_yuan": 0, "limit_yuan": 20000},
    ),
    _edge(
        "CON-BUDGET",
        "OPT-B",
        "受预算约束",
        ("E04", "E05"),
        {"cost_yuan": 19200, "limit_yuan": 20000},
    ),
    _edge(
        "CON-BUDGET",
        "OPT-C",
        "受预算约束",
        ("E04", "E05"),
        {"cost_yuan": 9000, "limit_yuan": 20000},
    ),
    _edge("CON-EX01", "OPT-B", "整包互斥", ("E04",), {"group": "EX-01"}),
    _edge("CON-EX01", "OPT-C", "整包互斥", ("E04",), {"group": "EX-01"}),
    # ── 方案 → 增补 → 可交付量 / 订单 ──────────────────────────────────────
    _edge(
        "OPT-A",
        "RES-OUTPUT",
        "维持基准供给",
        ("E01", "E02", "E03", "E05"),
        {"increment_qty": 0, "delivery": 960, "gap": 240, "unit": "套"},
    ),
    _edge(
        "OPT-B",
        "RES-OUTPUT",
        "增补供给",
        ("E03", "E04"),
        {
            "increment_qty": 240,
            "shock_qty": 120,
            "delivery": 1200,
            "shock_delivery": 1080,
            "cost_yuan": 19200,
        },
        weight=240,
    ),
    _edge(
        "OPT-C",
        "RES-OUTPUT",
        "增补供给",
        ("E03", "E04"),
        {"increment_qty": 180, "delivery": 1140, "gap": 60, "cost_yuan": 9000, "unit": "套"},
        weight=180,
    ),
    _edge(
        "RES-OUTPUT",
        "ORD-101",
        "按优先级分配",
        ("E01", "E05"),
        {"baseline_allocated": 800, "gap": 0, "unit": "套"},
        weight=800,
    ),
    _edge(
        "RES-OUTPUT",
        "ORD-102",
        "按优先级分配",
        ("E01", "E05"),
        {"baseline_allocated": 160, "gap": 240, "unit": "套"},
        weight=160,
    ),
    _edge(
        "OPT-B",
        "ORD-102",
        "增补交付",
        ("E01", "E04", "E05"),
        {"delivery": 1200, "shock_delivery": 1080, "gap": 0, "shock_gap": 120, "unit": "套"},
        weight=240,
    ),
    _edge(
        "OPT-C",
        "ORD-102",
        "增补交付",
        ("E01", "E04"),
        {"delivery": 1140, "gap": 60, "unit": "套"},
        weight=180,
    ),
    # ── 证据 → 事实节点 ────────────────────────────────────────────────────
    _edge("E01", "ORD-101", "证据支持", ("E01",)),
    _edge("E01", "ORD-102", "证据支持", ("E01",)),
    _edge("E01", "CON-DEADLINE", "证据支持", ("E01",)),
    _edge("E02", "RES-DB-BOOK", "证据支持", ("E02",)),
    _edge("E02", "RES-DB-FROZEN", "证据支持", ("E02",)),
    _edge("E03", "RES-FG", "证据支持", ("E03",)),
    _edge("E03", "RES-CAP", "证据支持", ("E03",)),
    _edge("E03", "RES-DB-INT", "证据支持", ("E03",)),
    _edge("E03", "RES-PRODUCT", "证据支持", ("E03",)),
    _edge("E03", "RES-OUTPUT", "证据支持", ("E03",)),
    _edge("E04", "OPT-B", "证据支持", ("E04",)),
    _edge("E04", "OPT-C", "证据支持", ("E04",)),
    _edge("E04", "CON-EX01", "证据支持", ("E04",)),
    _edge("E05", "EVT-DELAY", "证据支持", ("E05",)),
    _edge("E05", "EVT-SHOCK", "证据支持", ("E05",)),
    _edge("E05", "CON-BUDGET", "证据支持", ("E05",)),
    _edge("E05", "RES-DB-DELAYED", "证据支持", ("E05",)),
)


def _validate_spec() -> None:
    node_keys = [node["key"] for node in HB01_NODES]
    assert len(node_keys) == len(set(node_keys)), "duplicate HB-01 node key"
    edge_keys = [edge["key"] for edge in HB01_EDGES]
    assert len(edge_keys) == len(set(edge_keys)), "duplicate HB-01 edge key"
    known = set(node_keys)
    for edge in HB01_EDGES:
        assert edge["from"] in known and edge["to"] in known, f"unknown endpoint: {edge['key']}"


_validate_spec()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _reject_hb01_scope(message: str) -> None:
    raise HTTPException(
        status_code=409,
        detail={"code": "project_not_hb01", "message": message},
    )


def _assert_hb01_eligible(db: Session, project: Project) -> None:
    """Allow HB-01 drafts/snapshots or a fresh industrial_delivery project.

    Projects that already carry a different industry template (and no HB-01
    draft/snapshot) are rejected rather than seeded with the wrong graph.
    """
    draft_codes = {
        code
        for code in db.scalars(
            select(IndustryDraft.template_code).where(IndustryDraft.project_id == project.id)
        ).all()
        if code
    }
    snapshot_codes = {
        code
        for code in db.scalars(
            select(IndustrySnapshot.template_code).where(IndustrySnapshot.project_id == project.id)
        ).all()
        if code
    }
    template_codes = draft_codes | snapshot_codes
    if HB01_TEMPLATE_CODE in template_codes:
        return
    demo_code = (project.demo_dataset_code or "").strip().upper()
    if demo_code.startswith("HB-") and demo_code not in {"HB-01", "HB01"}:
        _reject_hb01_scope("该项目绑定的不是 HB-01 模板")
    if template_codes:
        _reject_hb01_scope(
            "该项目已有其他行业模板的草稿/快照，且没有 HB-01 草稿或快照"
        )
    if project.scenario_type != "industrial_delivery":
        _reject_hb01_scope("仅 industrial_delivery 项目或启用 HB-01 模板的项目可生成 HB-01 决策图谱")


def _document_id(project_id: uuid.UUID, evidence_code: str) -> uuid.UUID:
    return uuid.uuid5(_UUID_NAMESPACE, f"{project_id}:document:{evidence_code}")


def _entity_id(project_id: uuid.UUID, key: str) -> uuid.UUID:
    return uuid.uuid5(_UUID_NAMESPACE, f"{project_id}:entity:{key}")


def _relationship_id(project_id: uuid.UUID, key: str) -> uuid.UUID:
    return uuid.uuid5(_UUID_NAMESPACE, f"{project_id}:relationship:{key}")


def _document_fields(evidence: Hb01Evidence) -> dict[str, Any]:
    return {
        "name": f"{evidence.code} {evidence.label}（{evidence.filename}）",
        "source_type": HB01_DOCUMENT_SOURCE_TYPE,
        "file_type": evidence.file_type,
        "storage_path": f"industry/hb01/{evidence.filename}",
        "content_text": evidence.content,
        "parse_status": "success",
        "parse_error": None,
        "meta_json": {
            "template_code": HB01_TEMPLATE_CODE,
            "seed_source": HB01_SEED_SOURCE,
            "evidence_code": evidence.code,
            "evidence_label": evidence.label,
            "filename": evidence.filename,
            "source_ref": evidence.source_ref,
            "synthetic": True,
        },
    }


def _counts() -> dict[str, int]:
    return {
        "created_documents": 0,
        "updated_documents": 0,
        "created_nodes": 0,
        "updated_nodes": 0,
        "created_edges": 0,
        "updated_edges": 0,
    }


def _upsert_documents(db: Session, project: Project) -> tuple[dict[str, str], dict[str, int]]:
    counts = _counts()
    existing_by_code: dict[str, Document] = {}
    existing = db.scalars(
        select(Document).where(
            Document.project_id == project.id,
            Document.source_type == HB01_DOCUMENT_SOURCE_TYPE,
        )
    ).all()
    for document in existing:
        meta = document.meta_json or {}
        if (
            meta.get("seed_source") == HB01_SEED_SOURCE
            and meta.get("template_code") == HB01_TEMPLATE_CODE
            and meta.get("evidence_code")
        ):
            existing_by_code.setdefault(str(meta["evidence_code"]), document)
    doc_ids: dict[str, str] = {}
    now = _now()
    for evidence in HB01_EVIDENCE:
        fields = _document_fields(evidence)
        document = existing_by_code.get(evidence.code)
        if document is None:
            document = db.get(Document, _document_id(project.id, evidence.code))
        if document is None:
            document = Document(
                id=_document_id(project.id, evidence.code),
                project_id=project.id,
                created_at=now,
                updated_at=now,
                **fields,
            )
            db.add(document)
            counts["created_documents"] += 1
        else:
            if document.project_id != project.id:
                raise HTTPException(
                    status_code=409,
                    detail={"code": "document_id_conflict", "message": "HB-01 证据文档 ID 冲突"},
                )
            changed = False
            for field, value in fields.items():
                if getattr(document, field) != value:
                    setattr(document, field, value)
                    changed = True
            if changed:
                document.updated_at = now
                counts["updated_documents"] += 1
        doc_ids[evidence.code] = str(document.id)
    db.flush()
    return doc_ids, counts


def _upsert_entities(
    db: Session,
    project: Project,
    doc_ids: dict[str, str],
    counts: dict[str, int],
) -> dict[str, str]:
    now = _now()
    rows = db.scalars(
        select(Entity).where(
            Entity.project_id == project.id,
            Entity.dedup_key.like(f"{HB01_ENTITY_DEDUP_PREFIX}%"),
        )
    ).all()
    existing_by_dedup = {row.dedup_key: row for row in rows if row.dedup_key}
    entity_ids: dict[str, str] = {}
    for node in HB01_NODES:
        key = node["key"]
        dedup_key = f"{HB01_ENTITY_DEDUP_PREFIX}{key}"
        source_document_ids = [doc_ids[code] for code in node["evidence"]]
        desired = {
            "entity_code": f"HB01:{key}",
            "entity_type": node["entity_type"],
            "name": node["name"],
            "summary": node["summary"],
            "description": node.get("description") or "",
            "attrs_json": node["attrs"],
            "confidence_score": 1.0,
            "source_document_ids": source_document_ids,
        }
        entity = existing_by_dedup.get(dedup_key)
        if entity is None:
            entity = Entity(
                id=_entity_id(project.id, key),
                project_id=project.id,
                dedup_key=dedup_key,
                first_seen_at=now,
                created_at=now,
                updated_at=now,
                **desired,
            )
            db.add(entity)
            counts["created_nodes"] += 1
        else:
            changed = False
            for field, value in desired.items():
                if getattr(entity, field) != value:
                    setattr(entity, field, value)
                    changed = True
            if changed:
                entity.updated_at = now
                counts["updated_nodes"] += 1
        entity_ids[key] = str(entity.id)
    db.flush()
    return entity_ids


def _upsert_relationships(
    db: Session,
    project: Project,
    doc_ids: dict[str, str],
    entity_ids: dict[str, str],
    counts: dict[str, int],
) -> None:
    now = _now()
    rows = db.scalars(
        select(Relationship).where(
            Relationship.project_id == project.id,
            Relationship.dedup_key.like(f"{HB01_RELATIONSHIP_DEDUP_PREFIX}%"),
        )
    ).all()
    existing_by_dedup = {row.dedup_key: row for row in rows if row.dedup_key}
    for edge in HB01_EDGES:
        key = edge["key"]
        dedup_key = f"{HB01_RELATIONSHIP_DEDUP_PREFIX}{key}"
        source_document_ids = [doc_ids[code] for code in edge["evidence"]]
        desired = {
            "relation_code": f"HB01:R:{key}",
            "from_entity_id": uuid.UUID(entity_ids[edge["from"]]),
            "to_entity_id": uuid.UUID(entity_ids[edge["to"]]),
            "relation_type": edge["relation_type"],
            "directionality": "directed",
            "weight": edge["weight"],
            "confidence_score": 1.0,
            "attrs_json": edge["attrs"],
            "source_document_ids": source_document_ids,
        }
        relationship = existing_by_dedup.get(dedup_key)
        if relationship is None:
            relationship = Relationship(
                id=_relationship_id(project.id, key),
                project_id=project.id,
                dedup_key=dedup_key,
                created_at=now,
                updated_at=now,
                **desired,
            )
            db.add(relationship)
            counts["created_edges"] += 1
        else:
            changed = False
            for field, value in desired.items():
                if getattr(relationship, field) != value:
                    setattr(relationship, field, value)
                    changed = True
            if changed:
                relationship.updated_at = now
                counts["updated_edges"] += 1
    db.flush()


def seed_hb01_graph(db: Session, project_id: uuid.UUID) -> IndustryGraphSeedResponse:
    """Idempotently seed HB-01 documents + decision graph for one project."""
    project = db.scalar(
        select(Project).where(Project.id == project_id).with_for_update()
    )
    if project is None:
        raise HTTPException(
            status_code=404,
            detail={"code": "project_not_found", "message": "project not found"},
        )
    try:
        _assert_hb01_eligible(db, project)
        doc_ids, counts = _upsert_documents(db, project)
        entity_ids = _upsert_entities(db, project, doc_ids, counts)
        _upsert_relationships(db, project, doc_ids, entity_ids, counts)
        db.commit()
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise

    # Mirror to Neo4j when it is reachable; GraphService falls back to Postgres.
    graph = GraphService(db).sync_project_graph(project_id)
    covered: Counter[str] = Counter()
    for node in graph.nodes:
        for code in (node.attrs or {}).get("evidence_codes") or []:
            covered[str(code)] += 1
    evidence_coverage = [
        IndustryEvidenceCoverage(
            code=evidence.code,
            label=evidence.label,
            source=evidence.source_ref,
            document_id=doc_ids[evidence.code],
            node_count=covered.get(evidence.code, 0),
        )
        for evidence in HB01_EVIDENCE
    ]
    return IndustryGraphSeedResponse(
        template_code="HB-01",
        seeded=True,
        document_count=len(doc_ids),
        graph=graph,
        created_documents=counts["created_documents"],
        updated_documents=counts["updated_documents"],
        created_nodes=counts["created_nodes"],
        updated_nodes=counts["updated_nodes"],
        created_edges=counts["created_edges"],
        updated_edges=counts["updated_edges"],
        evidence_coverage=evidence_coverage,
    )
