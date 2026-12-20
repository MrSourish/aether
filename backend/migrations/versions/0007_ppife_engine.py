"""PPIFE (Predictive Personal Intelligence and Forecasting Engine) tables

Revision ID: 0007_ppife_engine
Revises: 0006_adle_engine
Create Date: 2026-12-08 13:15:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0007_ppife_engine"
down_revision = "0006_adle_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "prediction_records",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("prediction_type", sa.String(64), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("predicted_outcome", sa.Text(), nullable=False),
        sa.Column("probability", sa.Float(), nullable=True),
        sa.Column("confidence_level", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("evidence_refs", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("assumptions", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("forecast_horizon", sa.String(64), nullable=False, server_default="30d"),
        sa.Column("actual_outcome", sa.Text(), nullable=True),
        sa.Column("evaluation_score", sa.Float(), nullable=True),
        sa.Column("method_version", sa.String(64), nullable=False, server_default="cpu_stat_v1"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "anticipated_needs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_name", sa.String(255), nullable=False),
        sa.Column("need_title", sa.String(255), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("expected_period", sa.String(64), nullable=False, server_default="upcoming"),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("dependencies", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("anticipated_needs")
    op.drop_table("prediction_records")
