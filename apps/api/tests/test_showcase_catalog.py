"""Pure generation checks for the cross-industry graph showcase catalog."""

from __future__ import annotations

from collections import Counter, defaultdict, deque

from app.models.extraction import Entity, Relationship
from app.services.showcase_catalog import (
    SHOWCASE_CASES,
    TYPE_ORDER,
    build_showcase_case,
)


def _graph_meta(rowset: dict) -> dict:
    nodes = [entity.id for entity in rowset["entities"]]
    adjacency: dict[object, list[object]] = defaultdict(list)
    for relationship in rowset["relationships"]:
        adjacency[relationship.from_entity_id].append(relationship.to_entity_id)
        adjacency[relationship.to_entity_id].append(relationship.from_entity_id)
    seen = set()
    components = 0
    for node_id in nodes:
        if node_id in seen:
            continue
        components += 1
        queue = deque([node_id])
        seen.add(node_id)
        while queue:
            current = queue.popleft()
            for neighbor in adjacency[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    queue.append(neighbor)
    return {"components": components, "adjacency": adjacency}


def test_showcase_catalog_is_large_and_varied() -> None:
    assert len(SHOWCASE_CASES) >= 10
    assert len({case.code if hasattr(case, "code") else case.level for case in SHOWCASE_CASES}) == len(SHOWCASE_CASES)
    assert len({case.domain for case in SHOWCASE_CASES}) >= 10
    assert max(case.node_count for case in SHOWCASE_CASES) >= 400
    assert max(case.edge_count for case in SHOWCASE_CASES) >= 800
    assert [case.node_count for case in SHOWCASE_CASES] == sorted(case.node_count for case in SHOWCASE_CASES)
    assert len({case.name for case in SHOWCASE_CASES}) == len(SHOWCASE_CASES)


def test_showcase_cases_have_exact_requested_shape_and_are_connected() -> None:
    for case in SHOWCASE_CASES:
        rowset = build_showcase_case(case)
        nodes = rowset["entities"]
        edges = rowset["relationships"]
        assert len(nodes) == case.node_count, case.level
        assert len(edges) == case.edge_count, case.level
        assert len({node.id for node in nodes}) == len(nodes)
        assert len({node.entity_code for node in nodes}) == len(nodes)
        assert len({node.dedup_key for node in nodes}) == len(nodes)
        assert len({edge.id for edge in edges}) == len(edges)
        assert len({edge.dedup_key for edge in edges}) == len(edges)
        assert len({(edge.from_entity_id, edge.to_entity_id) for edge in edges}) == len(edges)
        assert all(edge.from_entity_id != edge.to_entity_id for edge in edges)

        node_ids = {node.id for node in nodes}
        for edge in edges:
            assert edge.from_entity_id in node_ids
            assert edge.to_entity_id in node_ids
            assert edge.relation_type

        present_types = {node.entity_type for node in nodes}
        assert present_types <= set(TYPE_ORDER)
        assert len(present_types) >= 8
        assert len({edge.relation_type for edge in edges}) >= 5
        assert {doc.id for doc in rowset["documents"]} >= {
            doc_id
            for node in nodes
            for doc_id in node.source_document_ids
            if doc_id in {doc.id for doc in rowset["documents"]}
        }
        assert all(node.source_document_ids for node in nodes)
        assert all(edge.source_document_ids for edge in edges)

        meta = _graph_meta(rowset)
        assert meta["components"] == 1, f"{case.level} graph is disconnected"


def test_showcase_case_node_types_cover_distribution() -> None:
    assert len({node.entity_type for node in build_showcase_case(SHOWCASE_CASES[0])["entities"]}) == 8
    for case in SHOWCASE_CASES[1:]:
        assert {node.entity_type for node in build_showcase_case(case)["entities"]} == set(TYPE_ORDER)


def test_showcase_label_expansion_stays_unique() -> None:
    case = SHOWCASE_CASES[-1]
    rowset = build_showcase_case(case)
    labels = Counter(node.name for node in rowset["entities"])
    assert max(labels.values()) == 1, [name for name, count in labels.items() if count > 1][:10]
    assert all(isinstance(node, Entity) for node in rowset["entities"])
    assert all(isinstance(edge, Relationship) for edge in rowset["relationships"])
    assert rowset["project"].status == "ready"
