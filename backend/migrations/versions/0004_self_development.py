"""Controlled Self-Development Engine tables

Revision ID: 0004_self_development
Revises: 0003_memory_engine
Create Date: 2026-12-08 12:30:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_self_development"
down_revision = "0003_memory_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "feature_proposals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature_name", sa.String(255), nullable=False),
        sa.Column("problem_statement", sa.Text(), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column("expected_benefits", sa.Text(), nullable=False),
        sa.Column("implementation_plan", sa.Text(), nullable=False),
        sa.Column("files_likely_to_change", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("database_impact", sa.Text(), nullable=False, server_default="None"),
        sa.Column("api_impact", sa.Text(), nullable=False, server_default="None"),
        sa.Column("security_impact", sa.Text(), nullable=False, server_default="Low"),
        sa.Column("dependencies", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("test_plan", sa.Text(), nullable=False),
        sa.Column("risk_assessment", sa.Text(), nullable=False),
        sa.Column("rollback_plan", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="awaiting_approval"),
        sa.Column("decision_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "development_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("proposal_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("feature_proposals.id", ondelete="CASCADE"), nullable=False),
        sa.Column("branch_name", sa.String(128), nullable=False),
        sa.Column("workspace_path", sa.String(512), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="generating"),
        sa.Column("test_results", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("review_report", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("execution_logs", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("development_jobs")
    op.drop_table("feature_proposals")
