from uuid import UUID

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, JSONType, TimestampMixin, UUIDPrimaryKeyMixin, UUIDType


class FeatureProposal(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Structured feature proposal requiring owner approval before code generation."""

    __tablename__ = "feature_proposals"

    owner_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    feature_name: Mapped[str] = mapped_column(String(255), nullable=False)
    problem_statement: Mapped[str] = mapped_column(Text, nullable=False)
    purpose: Mapped[str] = mapped_column(Text, nullable=False)
    expected_benefits: Mapped[str] = mapped_column(Text, nullable=False)
    implementation_plan: Mapped[str] = mapped_column(Text, nullable=False)
    files_likely_to_change: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    database_impact: Mapped[str] = mapped_column(Text, default="None", nullable=False)
    api_impact: Mapped[str] = mapped_column(Text, default="None", nullable=False)
    security_impact: Mapped[str] = mapped_column(Text, default="Low", nullable=False)
    dependencies: Mapped[list] = mapped_column(JSONType, default=list, nullable=False)
    test_plan: Mapped[str] = mapped_column(Text, nullable=False)
    risk_assessment: Mapped[str] = mapped_column(Text, nullable=False)
    rollback_plan: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="awaiting_approval", nullable=False, index=True)
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)


class DevelopmentJob(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Tracks isolated sandbox execution, branch, test results, and code review."""

    __tablename__ = "development_jobs"

    proposal_id: Mapped[UUID] = mapped_column(UUIDType, ForeignKey("feature_proposals.id", ondelete="CASCADE"), nullable=False, index=True)
    branch_name: Mapped[str] = mapped_column(String(128), nullable=False)
    workspace_path: Mapped[str] = mapped_column(String(512), nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="generating", nullable=False)
    test_results: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    review_report: Mapped[dict] = mapped_column(JSONType, default=dict, nullable=False)
    execution_logs: Mapped[str] = mapped_column(Text, default="", nullable=False)
