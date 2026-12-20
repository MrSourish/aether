"""Move sign-in from email addresses to usernames."""

import re

import sqlalchemy as sa
from alembic import op

revision = "0014_account_usernames"
down_revision = "0013_admin_managed_accounts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("username", sa.String(48), nullable=True))
    connection = op.get_bind()
    accounts = connection.execute(sa.text("SELECT id, email FROM users ORDER BY created_at, id"))
    assigned: set[str] = set()
    for user_id, email in accounts:
        stem = re.sub(r"[^a-z0-9._-]+", "-", email.split("@", 1)[0].lower()).strip("-._")[:48]
        username = stem
        if len(stem) < 3 or stem in assigned or stem.startswith("legacy-"):
            username = f"legacy-{user_id.hex}"
        connection.execute(sa.text("UPDATE users SET username = :username WHERE id = :id"), {
            "username": username, "id": user_id,
        })
        assigned.add(username)
    op.alter_column("users", "username", existing_type=sa.String(48), nullable=False)
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.alter_column("users", "email", existing_type=sa.String(255), nullable=True)


def downgrade() -> None:
    missing_emails = op.get_bind().scalar(sa.text("SELECT 1 FROM users WHERE email IS NULL LIMIT 1"))
    if missing_emails:
        raise RuntimeError("Username-only accounts cannot be migrated back to email sign-in.")
    op.alter_column("users", "email", existing_type=sa.String(255), nullable=False)
    op.drop_index("ix_users_username", table_name="users")
    op.drop_column("users", "username")
