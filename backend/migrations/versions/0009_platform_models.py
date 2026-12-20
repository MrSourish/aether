"""Add platform models tables."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009_platform_models"
down_revision = "0008_nlsa_engine"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "universal_plugins",
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "config",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_universal_plugins_name"),
        "universal_plugins",
        ["name"],
        unique=True,
        if_not_exists=True,
    )
    op.create_table(
        "ai_personas",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("ai_name", sa.String(length=64), nullable=False),
        sa.Column("voice_style", sa.String(length=64), nullable=False),
        sa.Column(
            "preferences",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id"),
        if_not_exists=True,
    )
    op.create_table(
        "biometric_credentials",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("biometric_type", sa.String(length=32), nullable=False),
        sa.Column("credential_hash", sa.String(length=255), nullable=False),
        sa.Column("device_name", sa.String(length=128), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_biometric_credentials_user_id"),
        "biometric_credentials",
        ["user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "business_entities",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("business_type", sa.String(length=128), nullable=False),
        sa.Column(
            "departments",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "metadata_json",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_business_entities_business_type"),
        "business_entities",
        ["business_type"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_business_entities_user_id"),
        "business_entities",
        ["user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "guest_sessions",
        sa.Column("host_user_id", sa.UUID(), nullable=False),
        sa.Column("guest_label", sa.String(length=128), nullable=False),
        sa.Column("token_jti", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("admin_reviewed_by", sa.UUID(), nullable=True),
        sa.Column("admin_reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["admin_reviewed_by"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["host_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_guest_sessions_host_user_id"),
        "guest_sessions",
        ["host_user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_guest_sessions_status"),
        "guest_sessions",
        ["status"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_guest_sessions_token_jti"),
        "guest_sessions",
        ["token_jti"],
        unique=True,
        if_not_exists=True,
    )
    op.create_table(
        "knowledge_entries",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("domain", sa.String(length=32), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column(
            "metadata_json",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "tags",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_knowledge_entries_category"),
        "knowledge_entries",
        ["category"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_knowledge_entries_domain"),
        "knowledge_entries",
        ["domain"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_knowledge_entries_user_id"),
        "knowledge_entries",
        ["user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "managed_devices",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("device_name", sa.String(length=128), nullable=False),
        sa.Column("device_type", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "capabilities",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_managed_devices_user_id"),
        "managed_devices",
        ["user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "sub_bots",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("purpose", sa.Text(), nullable=False),
        sa.Column(
            "allowed_domains",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "allowed_categories",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_sub_bots_user_id"), "sub_bots", ["user_id"], unique=False, if_not_exists=True
    )
    op.create_table(
        "user_integrations",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("domain", sa.String(length=32), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "config",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_user_integrations_domain"),
        "user_integrations",
        ["domain"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_user_integrations_provider"),
        "user_integrations",
        ["provider"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_user_integrations_user_id"),
        "user_integrations",
        ["user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "cross_domain_links",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("source_entry_id", sa.UUID(), nullable=False),
        sa.Column("target_entry_id", sa.UUID(), nullable=False),
        sa.Column("link_type", sa.String(length=64), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["source_entry_id"], ["knowledge_entries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["target_entry_id"], ["knowledge_entries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_cross_domain_links_source_entry_id"),
        "cross_domain_links",
        ["source_entry_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_cross_domain_links_target_entry_id"),
        "cross_domain_links",
        ["target_entry_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_cross_domain_links_user_id"),
        "cross_domain_links",
        ["user_id"],
        unique=False,
        if_not_exists=True,
    )
    op.create_table(
        "guest_data_records",
        sa.Column("guest_session_id", sa.UUID(), nullable=False),
        sa.Column("data_type", sa.String(length=64), nullable=False),
        sa.Column(
            "content",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=False,
        ),
        sa.Column("visible_to_guest", sa.Boolean(), nullable=False),
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["guest_session_id"], ["guest_sessions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        if_not_exists=True,
    )
    op.create_index(
        op.f("ix_guest_data_records_guest_session_id"),
        "guest_data_records",
        ["guest_session_id"],
        unique=False,
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_guest_data_records_guest_session_id"), table_name="guest_data_records")
    op.drop_table("guest_data_records")
    op.drop_index(op.f("ix_cross_domain_links_user_id"), table_name="cross_domain_links")
    op.drop_index(op.f("ix_cross_domain_links_target_entry_id"), table_name="cross_domain_links")
    op.drop_index(op.f("ix_cross_domain_links_source_entry_id"), table_name="cross_domain_links")
    op.drop_table("cross_domain_links")
    op.drop_index(op.f("ix_user_integrations_user_id"), table_name="user_integrations")
    op.drop_index(op.f("ix_user_integrations_provider"), table_name="user_integrations")
    op.drop_index(op.f("ix_user_integrations_domain"), table_name="user_integrations")
    op.drop_table("user_integrations")
    op.drop_index(op.f("ix_sub_bots_user_id"), table_name="sub_bots")
    op.drop_table("sub_bots")
    op.drop_index(op.f("ix_managed_devices_user_id"), table_name="managed_devices")
    op.drop_table("managed_devices")
    op.drop_index(op.f("ix_knowledge_entries_user_id"), table_name="knowledge_entries")
    op.drop_index(op.f("ix_knowledge_entries_domain"), table_name="knowledge_entries")
    op.drop_index(op.f("ix_knowledge_entries_category"), table_name="knowledge_entries")
    op.drop_table("knowledge_entries")
    op.drop_index(op.f("ix_guest_sessions_token_jti"), table_name="guest_sessions")
    op.drop_index(op.f("ix_guest_sessions_status"), table_name="guest_sessions")
    op.drop_index(op.f("ix_guest_sessions_host_user_id"), table_name="guest_sessions")
    op.drop_table("guest_sessions")
    op.drop_index(op.f("ix_business_entities_user_id"), table_name="business_entities")
    op.drop_index(op.f("ix_business_entities_business_type"), table_name="business_entities")
    op.drop_table("business_entities")
    op.drop_index(op.f("ix_biometric_credentials_user_id"), table_name="biometric_credentials")
    op.drop_table("biometric_credentials")
    op.drop_table("ai_personas")
    op.drop_index(op.f("ix_universal_plugins_name"), table_name="universal_plugins")
    op.drop_table("universal_plugins")
