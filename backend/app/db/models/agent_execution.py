"""AutoGen bounded-run execution persistence model."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AgentExecution(Base):
    """Execution record for a bounded AutoGen agent subsystem run."""

    __tablename__ = "agent_executions"

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    execution_key: Mapped[str] = mapped_column(String(160), nullable=False)
    workflow_id: Mapped[UUID] = mapped_column(
        Uuid,
        ForeignKey(
            "workflow_runs.workflow_id",
            name="fk_agent_executions_workflow",
            ondelete="CASCADE",
        ),
        nullable=False,
        index=True,
    )
    node: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    input: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)
    output: Mapped[dict] = mapped_column(JSONB, nullable=True)
    error_code: Mapped[str] = mapped_column(String(64), nullable=True)
    model: Mapped[str] = mapped_column(String(255), nullable=True)
    request_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))

    workflow_run: Mapped["WorkflowRun"] = relationship(back_populates="agent_executions")

    __table_args__ = (
        UniqueConstraint("execution_key", name="uq_agent_executions_execution_key"),
    )
