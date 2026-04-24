from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.db.neo4j import neo4j_batch_upsert_edges
from app.db.neo4j import neo4j_batch_upsert_nodes
from app.db.neo4j import neo4j_clear_project_graph
from app.db.neo4j import neo4j_delete_edge
from app.db.neo4j import neo4j_delete_node
from app.db.neo4j import neo4j_list_graph
from app.db.neo4j import neo4j_upsert_edge
from app.db.neo4j import neo4j_upsert_node
from app.models.agent import Agent
from app.models.extraction import Entity
from app.models.extraction import Relationship
from app.repositories.agent import create_agent
from app.repositories.agent import list_agents
from app.repositories.extraction import create_entity
from app.repositories.extraction import create_relationship
from app.repositories.extraction import delete_entity
from app.repositories.extraction import delete_relationship
from app.repositories.extraction import get_entity
from app.repositories.extraction import get_relationship
from app.repositories.extraction import list_entities
from app.repositories.extraction import list_relationships
from app.repositories.extraction import update_entity
from app.repositories.extraction import update_relationship
from app.repositories.project import get_project
from app.repositories.project import create_job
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
        try:
            graph = neo4j_list_graph(str(project_id))
            if not graph["nodes"] and not graph["edges"] and list_entities(self.db, project_id):
                return self.sync_project_graph(project_id)
            return GraphResponse(
                nodes=[GraphNode(**item) for item in graph["nodes"]],
                edges=[GraphEdge(**item) for item in graph["edges"]],
                stats={"node_count": len(graph["nodes"]), "edge_count": len(graph["edges"])},
                metadata={"storage": "neo4j", "project_id": str(project_id)},
            )
        except Exception as exc:
            return self._build_postgres_graph(project_id, storage="postgres_fallback", sync_error=type(exc).__name__)

    def sync_project_graph(self, project_id: uuid.UUID) -> GraphResponse:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")

        entity_rows = list_entities(self.db, project_id)
        relationship_rows = list_relationships(self.db, project_id)
        try:
            neo4j_clear_project_graph(str(project_id))

            node_batch = []
            for entity in entity_rows:
                node_batch.append({
                    "project_id": str(project_id),
                    "node_id": str(entity.id),
                    "label": entity.name,
                    "type": entity.entity_type,
                    "attrs": {
                        **(entity.attrs_json or {}),
                        "entity_code": entity.entity_code,
                        "summary": entity.summary,
                        "description": entity.description,
                        "source_type": "extraction",
                    },
                })
            neo4j_batch_upsert_nodes(node_batch)

            edge_batch = []
            for relationship in relationship_rows:
                edge_batch.append({
                    "project_id": str(project_id),
                    "edge_id": str(relationship.id),
                    "source": str(relationship.from_entity_id),
                    "target": str(relationship.to_entity_id),
                    "type": relationship.relation_type,
                    "weight": relationship.weight,
                    "attrs": {
                        **(relationship.attrs_json or {}),
                        "relation_code": relationship.relation_code,
                        "confidence_score": relationship.confidence_score,
                        "source_type": "extraction",
                    },
                })
            neo4j_batch_upsert_edges(edge_batch)
            return self.get_graph(project_id)
        except Exception as exc:
            return self._build_postgres_graph(project_id, storage="postgres_fallback", sync_error=type(exc).__name__)

    def create_node(self, project_id: uuid.UUID, payload: GraphNodeCreateRequest) -> GraphNode:
        self._ensure_project(project_id)
        node_uuid = self._coerce_or_create_uuid(payload.id)
        entity = Entity(
            id=node_uuid,
            project_id=project_id,
            entity_code=f"manual_{node_uuid.hex[:8]}",
            entity_type=payload.type,
            name=payload.label,
            summary=(payload.attrs or {}).get("summary"),
            description=(payload.attrs or {}).get("description"),
            attrs_json={**payload.attrs, "source_type": payload.attrs.get("source_type", "manual")},
            confidence_score=None,
            source_document_ids=[],
        )
        create_entity(self.db, entity)
        node = neo4j_upsert_node(
            project_id=str(project_id),
            node_id=str(node_uuid),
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
        entity = self._get_entity_by_node_id(project_id, node_id)
        entity.name = payload.label or existing.label
        entity.entity_type = payload.type or existing.type
        entity.attrs_json = payload.attrs if payload.attrs is not None else dict(existing.attrs)
        update_entity(self.db, entity)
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
        entity = self._get_entity_by_node_id(project_id, node_id)
        existing_agent = self._get_agent_by_entity_id(project_id, entity.id)
        if existing_agent:
            raise ValueError("graph node is already bound to an agent; delete agent first")
        if not neo4j_delete_node(project_id=str(project_id), node_id=node_id):
            raise ValueError("graph node not found")
        delete_entity(self.db, entity)

    def create_edge(self, project_id: uuid.UUID, payload: GraphEdgeCreateRequest) -> GraphEdge:
        self._ensure_project(project_id)
        source_entity = self._get_entity_by_node_id(project_id, payload.source)
        target_entity = self._get_entity_by_node_id(project_id, payload.target)
        edge_uuid = self._coerce_or_create_uuid(payload.id)
        relationship = Relationship(
            id=edge_uuid,
            project_id=project_id,
            relation_code=f"manual_rel_{edge_uuid.hex[:8]}",
            from_entity_id=source_entity.id,
            to_entity_id=target_entity.id,
            relation_type=payload.type,
            directionality="directed",
            weight=payload.weight,
            confidence_score=None,
            attrs_json={**payload.attrs, "source_type": payload.attrs.get("source_type", "manual")},
            source_document_ids=[],
        )
        create_relationship(self.db, relationship)
        edge = neo4j_upsert_edge(
            project_id=str(project_id),
            edge_id=str(edge_uuid),
            source=str(source_entity.id),
            target=str(target_entity.id),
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
        relationship = self._get_relationship_by_edge_id(project_id, edge_id)
        relationship.relation_type = payload.type or existing.type
        relationship.weight = payload.weight if payload.weight is not None else existing.weight
        relationship.attrs_json = payload.attrs if payload.attrs is not None else dict(existing.attrs)
        update_relationship(self.db, relationship)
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
        relationship = self._get_relationship_by_edge_id(project_id, edge_id)
        delete_relationship(self.db, relationship)

    def promote_node_to_agent(self, project_id: uuid.UUID, node_id: str, payload) -> Agent:
        project = get_project(self.db, project_id)
        if not project:
            raise ValueError("project not found")
        entity = self._get_entity_by_node_id(project_id, node_id)
        existing = self._get_agent_by_entity_id(project_id, entity.id)
        if existing:
            return existing
        attrs = entity.attrs_json or {}
        agent = Agent(
            id=uuid.uuid4(),
            project_id=project_id,
            entity_id=entity.id,
            role_type=payload.role_type,
            status=payload.status,
            goals_json=payload.goals_json,
            beliefs_json=payload.beliefs_json,
            traits_json=payload.traits_json,
            knowledge_scope_json=payload.knowledge_scope_json,
            relations_json=payload.relations_json,
            action_space_json=payload.action_space_json,
            persona_json={
                **payload.persona_json,
                "entity_name": entity.name,
                "summary": entity.summary,
                "graph_node_source": attrs.get("source_type", "manual"),
            },
            init_source=payload.init_source,
        )
        created = create_agent(self.db, agent)
        create_job(
            self.db,
            project_id=project_id,
            job_type="agent_init",
            status="success",
            progress=100,
            request_json={"node_id": node_id, "promotion_mode": "graph_node"},
            result_json={"agent_id": str(created.id), "entity_id": str(entity.id)},
        )
        return created

    def _ensure_project(self, project_id: uuid.UUID) -> None:
        if not get_project(self.db, project_id):
            raise ValueError("project not found")

    def _coerce_or_create_uuid(self, raw_id: str | None) -> uuid.UUID:
        if raw_id:
            try:
                return uuid.UUID(raw_id)
            except ValueError as exc:
                raise ValueError("graph node/edge id must be a valid UUID string") from exc
        return uuid.uuid4()

    def _get_entity_by_node_id(self, project_id: uuid.UUID, node_id: str) -> Entity:
        try:
            entity_id = uuid.UUID(node_id)
        except ValueError as exc:
            raise ValueError("graph node id is not linked to a structured entity") from exc
        entity = get_entity(self.db, project_id, entity_id)
        if entity is None:
            raise ValueError("graph node not found in structured entities")
        return entity

    def _get_relationship_by_edge_id(self, project_id: uuid.UUID, edge_id: str) -> Relationship:
        try:
            relationship_id = uuid.UUID(edge_id)
        except ValueError as exc:
            raise ValueError("graph edge id is not linked to a structured relationship") from exc
        relationship = get_relationship(self.db, project_id, relationship_id)
        if relationship is None:
            raise ValueError("graph edge not found in structured relationships")
        return relationship

    def _get_agent_by_entity_id(self, project_id: uuid.UUID, entity_id: uuid.UUID):
        for agent in list_agents(self.db, project_id):
            if agent.entity_id == entity_id:
                return agent
        return None

    def _build_postgres_graph(self, project_id: uuid.UUID, *, storage: str, sync_error: str | None = None) -> GraphResponse:
        entities = list_entities(self.db, project_id)
        relationships = list_relationships(self.db, project_id)
        nodes = [
            GraphNode(
                id=str(entity.id),
                label=entity.name,
                type=entity.entity_type,
                attrs={
                    **(entity.attrs_json or {}),
                    "entity_code": entity.entity_code,
                    "summary": entity.summary,
                    "description": entity.description,
                },
            )
            for entity in entities
        ]
        edges = [
            GraphEdge(
                id=str(relationship.id),
                source=str(relationship.from_entity_id),
                target=str(relationship.to_entity_id),
                type=relationship.relation_type,
                weight=relationship.weight,
                attrs={
                    **(relationship.attrs_json or {}),
                    "relation_code": relationship.relation_code,
                    "confidence_score": relationship.confidence_score,
                },
            )
            for relationship in relationships
        ]
        metadata = {"storage": storage, "project_id": str(project_id)}
        if sync_error:
            metadata["sync_error"] = sync_error
        return GraphResponse(
            nodes=nodes,
            edges=edges,
            stats={"node_count": len(nodes), "edge_count": len(edges)},
            metadata=metadata,
        )
