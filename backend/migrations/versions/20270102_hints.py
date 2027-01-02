"""Hints and explanations"""

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("templates", sa.Column("hint", sa.String(), nullable=True))
    op.add_column("templates", sa.Column("explanation", sa.String(), nullable=True))
    op.add_column("attempts", sa.Column("hint_used", sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    op.drop_column("attempts", "hint_used")
    op.drop_column("templates", "explanation")
    op.drop_column("templates", "hint")
