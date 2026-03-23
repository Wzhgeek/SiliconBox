import uuid
from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy import ForeignKey
from sqlalchemy import String
from sqlalchemy import func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped
from sqlalchemy.orm import mapped_column

from app.models.base import Base


class Agent(Base):
    __tablename__ = "agents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    project_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"))
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"))
    role_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="active")
    goals_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    beliefs_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    traits_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    knowledge_scope_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    relations_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    action_space_json: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    persona_json: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    init_source: Mapped[str] = mapped_column(String(32), nullable=False, default="template")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

