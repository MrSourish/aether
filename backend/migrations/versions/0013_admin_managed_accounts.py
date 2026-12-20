"""Remove privileges inherited from the former public signup."""

from alembic import op

revision = "0013_admin_managed_accounts"
down_revision = "0012_operations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE users SET role = 'user' WHERE role = 'owner'")
    op.alter_column("users", "role", server_default="user")


def downgrade() -> None:
    op.alter_column("users", "role", server_default="owner")
