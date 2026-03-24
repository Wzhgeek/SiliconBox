import uuid

from sqlalchemy import text
from sqlalchemy import delete
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.agent import Agent


def clear_project_agents(db: Session, project_id: uuid.UUID) -> None:
    db.execute(delete(Agent).where(Agent.project_id == project_id))
    db.commit()


def create_agents(db: Session, agents: list[Agent]) -> list[Agent]:
    db.add_all(agents)
    db.commit()
    for item in agents:
        db.refresh(item)
    return agents


def create_agent(db: Session, agent: Agent) -> Agent:
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent


def list_agents(db: Session, project_id: uuid.UUID) -> list[Agent]:
    stmt = text(
        """
        SELECT
          id,
          project_id,
          entity_id,
          role_type,
          status,
          goals_json,
          beliefs_json,
          traits_json,
          knowledge_scope_json,
          relations_json,
          action_space_json,
          persona_json,
          init_source,
          created_at,
          updated_at
        FROM agents
        WHERE project_id = :project_id
        ORDER BY created_at ASC, role_type ASC
        """
    )
    rows = db.execute(stmt, {"project_id": str(project_id)}).mappings().all()
    return [
        Agent(
            id=row["id"],
            project_id=row["project_id"],
            entity_id=row["entity_id"],
            role_type=row["role_type"],
            status=row["status"],
            goals_json=row["goals_json"],
            beliefs_json=row["beliefs_json"],
            traits_json=row["traits_json"],
            knowledge_scope_json=row["knowledge_scope_json"],
            relations_json=row["relations_json"],
            action_space_json=row["action_space_json"],
            persona_json=row["persona_json"],
            init_source=row["init_source"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )
        for row in rows
    ]


def get_agent(db: Session, project_id: uuid.UUID, agent_id: uuid.UUID) -> Agent | None:
    stmt = select(Agent).where(Agent.project_id == project_id, Agent.id == agent_id)
    return db.scalar(stmt)


def update_agent(db: Session, agent: Agent) -> Agent:
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return agent


def delete_agent(db: Session, agent: Agent) -> None:
    db.delete(agent)
    db.commit()
