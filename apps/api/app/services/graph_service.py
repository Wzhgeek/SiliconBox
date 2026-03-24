from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.neo4j import neo4j_clear_project_graph
from app.db.neo4j import neo4j_delete_edge
from app.db.neo4j import neo4j_delete_node
from app.db.neo4j import neo4j_list_graph
from app.db.neo4j import neo4j_upsert_edge
from app.db.neo4j import neo4j_upsert_node
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.project import get_project
from app.schemas.extraction import GraphEdge
from app.schemas.extraction import GraphEdgeCreateRequest
from app.schemas.extraction import GraphEdgeUpdateRequest
from app.schemas.extraction import GraphNode
from app.schemas.extraction import GraphNodeCreateRequest
from app.schemas.extraction import GraphNodeUpdateRequest
from app.schemas.extraction import GraphResponse


class GraphService:
    def __init__(self, db: Session):
        self.db = db

    def get_graph(self, project_id: uuid.UUID) -> GraphResponse:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        graph = neo4j_list_graph(str(project_id))
        if not graph["nodes"] and not graph["edges"] and list_entities(self.db, project_id):
            return self.sync_project_graph(project_id)
        return GraphResponse(
            nodes=[GraphNode(**item) for item in graph["nodes"]],
            edges=[GraphEdge(**item) for item in graph["edges"]],
            stats={"node_count": len(graph["nodes"]), "edge_count": len(graph["edges"])},
            metadata={"storage": "neo4j", "project_id": str(project_id)},
        )

    def sync_project_graph(self, project_id: uuid.UUID) -> GraphResponse:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        entity_rows = list_entities(self.db, project_id)
        relationship_rows = list_relationships(self.db, project_id)
        neo4j_clear_project_graph(str(project_id))

        for entity in entity_rows:
            neo4j_upsert_node(
                project_id=str(project_id),
                node_id=str(entity.id),
                label=entity.name,
                node_type=entity.entity_type,
                attrs={
                    **(entity.attrs_json or {}),
                    "entity_code": entity.entity_code,
                    "summary": entity.summary,
                    "description": entity.description,
                    "source_type": "extraction",
                },
            )

        for relationship in relationship_rows:
            neo4j_upsert_edge(
                project_id=str(project_id),
                edge_id=str(relationship.id),
                source=str(relationship.from_entity_id),
                target=str(relationship.to_entity_id),
                edge_type=relationship.relation_type,
                weight=relationship.weight,
                attrs={
                    **(relationship.attrs_json or {}),
                    "relation_code": relationship.relation_code,
                    "confidence_score": relationship.confidence_score,
                    "source_type": "extraction",
                },
            )

        return self.get_graph(project_id)

    def create_node(self, project_id: uuid.UUID, payload: GraphNodeCreateRequest) -> GraphNode:
        self._ensure_project(project_id)
        node = neo4j_upsert_node(
            project_id=str(project_id),
            node_id=payload.id or str(uuid.uuid4()),
            label=payload.label,
            node_type=payload.type,
            attrs={**payload.attrs, "source_type": payload.attrs.get("source_type", "manual")},
        )
        return GraphNode(**node)

    def update_node(self, project_id: uuid.UUID, node_id: str, payload: GraphNodeUpdateRequest) -> GraphNode:
        self._ensure_project(project_id)
        current = self.get_graph(project_id)
        existing = next((item for item in current.nodes if item.id == node_id), None)
        if not existing:
            raise ValueError("graph node not found")
        node = neo4j_upsert_node(
            project_id=str(project_id),
            node_id=node_id,
            label=payload.label or existing.label,
            node_type=payload.type or existing.type,
            attrs=payload.attrs if payload.attrs is not None else dict(existing.attrs),
        )
        return GraphNode(**node)

    def delete_node(self, project_id: uuid.UUID, node_id: str) -> None:
        self._ensure_project(project_id)
        if not neo4j_delete_node(project_id=str(project_id), node_id=node_id):
            raise ValueError("graph node not found")

    def create_edge(self, project_id: uuid.UUID, payload: GraphEdgeCreateRequest) -> GraphEdge:
        self._ensure_project(project_id)
        edge = neo4j_upsert_edge(
            project_id=str(project_id),
            edge_id=payload.id or str(uuid.uuid4()),
            source=payload.source,
            target=payload.target,
            edge_type=payload.type,
            weight=payload.weight,
            attrs={**payload.attrs, "source_type": payload.attrs.get("source_type", "manual")},
        )
        if not edge:
            raise ValueError("graph edge source or target not found")
        return GraphEdge(**edge)

    def update_edge(self, project_id: uuid.UUID, edge_id: str, payload: GraphEdgeUpdateRequest) -> GraphEdge:
        self._ensure_project(project_id)
        current = self.get_graph(project_id)
        existing = next((item for item in current.edges if item.id == edge_id), None)
        if not existing:
            raise ValueError("graph edge not found")
        edge = neo4j_upsert_edge(
            project_id=str(project_id),
            edge_id=edge_id,
            source=existing.source,
            target=existing.target,
            edge_type=payload.type or existing.type,
            weight=payload.weight if payload.weight is not None else existing.weight,
            attrs=payload.attrs if payload.attrs is not None else dict(existing.attrs),
        )
        return GraphEdge(**edge)

    def delete_edge(self, project_id: uuid.UUID, edge_id: str) -> None:
        self._ensure_project(project_id)
        if not neo4j_delete_edge(project_id=str(project_id), edge_id=edge_id):
            raise ValueError("graph edge not found")

    def _ensure_project(self, project_id: uuid.UUID) -> None:
        if not get_project(self.db, project_id):
            raise ValueError("project not found")
