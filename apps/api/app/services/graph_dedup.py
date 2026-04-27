from __future__ import annotations

import functools
import re
from typing import Any


@functools.lru_cache(maxsize=2048)
def normalize_text(value: str | None) -> str:
    text = str(value or "").strip().lower()
    if not text:
        return ""
    return re.sub(r"\s+", " ", text)


def entity_dedup_key(
    *,
    entity_type: str | None,
    name: str | None,
    summary: str | None = None,
    entity_code: str | None = None,
) -> str:
    normalized_type = normalize_text(entity_type)
    primary = normalize_text(name) or normalize_text(summary) or normalize_text(entity_code)
    return f"{normalized_type}|{primary}" if primary else f"{normalized_type}|unknown"


def relationship_dedup_key(
    *,
    from_entity_id: str,
    to_entity_id: str,
    relation_type: str | None,
    directionality: str | None = "directed",
) -> str:
    return (
        f"{normalize_text(from_entity_id)}|{normalize_text(to_entity_id)}|"
        f"{normalize_text(relation_type)}|{normalize_text(directionality) or 'directed'}"
    )


@functools.lru_cache(maxsize=4096)
def _graph_node_fp_cached(
    node_type: str | None,
    label: str | None,
    _reason_key: str,
    _entity_code_key: str,
) -> str:
    primary = normalize_text(label) or normalize_text(_reason_key) or normalize_text(_entity_code_key)
    normalized_type = normalize_text(node_type)
    return f"{normalized_type}|{primary}" if primary else ""


def graph_node_fingerprint(
    *,
    node_type: str | None,
    label: str | None,
    attrs: dict[str, Any] | None = None,
) -> str:
    attrs = attrs or {}
    return _graph_node_fp_cached(
        node_type,
        label,
        str(attrs.get("reason") or ""),
        str(attrs.get("entity_code") or ""),
    )


@functools.lru_cache(maxsize=4096)
def graph_edge_fingerprint(
    *,
    source: str | None,
    target: str | None,
    edge_type: str | None,
) -> str:
    normalized_source = normalize_text(source)
    normalized_target = normalize_text(target)
    normalized_type = normalize_text(edge_type)
    if not normalized_source or not normalized_target or not normalized_type:
        return ""
    return f"{normalized_source}->{normalized_target}:{normalized_type}"
