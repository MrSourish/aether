"""PLUE (Personal Learning and Understanding Engine) tables

Revision ID: 0005_plue_engine
Revises: 0004_self_development
Create Date: 2026-12-08 12:45:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0005_plue_engine"
down_revision = "0004_self_development"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "learning_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", sa.String(64), nullable=False),
        sa.Column("source_ref", sa.String(255), nullable=True),
        sa.Column("domain", sa.String(32), nullable=False),
        sa.Column("observation_kind", sa.String(32), nullable=False, server_default="said"),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("context", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("classification", sa.String(32), nullable=False, server_default="explicit"),
        sa.Column("processing_status", sa.String(32), nullable=False, server_default="pending"),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "learning_signals",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("observation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("learning_observations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(32), nullable=False),
        sa.Column("attribute", sa.String(128), nullable=False),
        sa.Column("extracted_value", sa.Text(), nullable=False),
        sa.Column("supporting_evidence", sa.Text(), nullable=False),
        sa.Column("classification", sa.String(32), nullable=False, server_default="inferred"),
        sa.Column("raw_confidence", sa.Float(), nullable=False, server_default="0.6"),
        sa.Column("extraction_model", sa.String(64), nullable=False, server_default="cpu_baseline"),
        sa.Column("validation_status", sa.String(32), nullable=False, server_default="valid"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "learning_hypotheses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("domain", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("proposed_interpretation", sa.Text(), nullable=False),
        sa.Column("alternative_explanations", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("raw_confidence", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("calibrated_confidence", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("status", sa.String(32), nullable=False, server_default="awaiting_owner_review"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("first_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("latest_observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "hypothesis_evidence",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("hypothesis_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("learning_hypotheses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("observation_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("learning_observations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("stance", sa.String(16), nullable=False, server_default="supporting"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "profile_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("confirmed_insights", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("active_hypotheses", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("summary_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "learning_configs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True),
        sa.Column("is_paused", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("enabled_domains", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("disabled_sources", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("learning_configs")
    op.drop_table("profile_versions")
    op.drop_table("hypothesis_evidence")
    op.drop_table("learning_hypotheses")
    op.drop_table("learning_signals")
    op.drop_table("learning_observations")
