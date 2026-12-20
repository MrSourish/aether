"""Memory Engine tables

Revision ID: 0003_memory_engine
Revises: 0002_intelligence_engine
Create Date: 2026-12-08 12:15:00
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0003_memory_engine"
down_revision = "0002_intelligence_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "memory_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_type", sa.String(64), nullable=False),
        sa.Column("source_ref", sa.String(255), nullable=True),
        sa.Column("raw_content", sa.Text(), nullable=False),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "memory_items",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("memory_sources.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_reference", sa.String(255), nullable=True),
        sa.Column("supporting_evidence", sa.Text(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False, server_default="0.7"),
        sa.Column("importance", sa.Float(), nullable=False, server_default="0.5"),
        sa.Column("recency_score", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("verification_status", sa.String(32), nullable=False, server_default="inferred"),
        sa.Column("validity_status", sa.String(32), nullable=False, server_default="active"),
        sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("embedding", postgresql.JSONB(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_memory_items_category", "memory_items", ["category"])
    op.create_index("ix_memory_items_validity", "memory_items", ["validity_status"])

    op.create_table(
        "memory_links",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_memory_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("memory_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_type", sa.String(64), nullable=False),
        sa.Column("target_id", sa.String(128), nullable=False),
        sa.Column("relation_label", sa.String(64), nullable=False, server_default="related_to"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("memory_links")
    op.drop_index("ix_memory_items_validity", table_name="memory_items")
    op.drop_index("ix_memory_items_category", table_name="memory_items")
    op.drop_table("memory_items")
    op.drop_table("memory_sources")
