"""Accounts"""

import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("username", sa.String(), nullable=True))
    op.add_column("users", sa.Column("password_hash", sa.String(), nullable=True))
    op.add_column("users", sa.Column("is_owner", sa.Boolean(), server_default=sa.false(), nullable=False))
    op.add_column("users", sa.Column("session_version", sa.Integer(), server_default="1", nullable=False))
    op.add_column("users", sa.Column("reset_hash", sa.String(), nullable=True))
    op.add_column("users", sa.Column("reset_expires", sa.DateTime(timezone=True), nullable=True))
    op.create_unique_constraint(op.f("uq_users_username"), "users", ["username"])
    # Everything so far belongs to the one user there is, who becomes the owner.
    op.execute("update users set is_owner = true where id = (select id from users order by created_at limit 1)")


def downgrade() -> None:
    op.drop_constraint(op.f("uq_users_username"), "users")
    for column in ("reset_expires", "reset_hash", "session_version", "is_owner", "password_hash", "username"):
        op.drop_column("users", column)
