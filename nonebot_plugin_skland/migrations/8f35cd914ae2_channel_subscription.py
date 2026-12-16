"""动态频道的全局授权、更新基线和群订阅。"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "8f35cd914ae2"
down_revision: str | Sequence[str] | None = "4b71c2a9e650"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade(name: str = "") -> None:
    if name:
        return
    op.create_table(
        "skland_channel_authorization",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=False),
        sa.Column("character_id", sa.Integer(), nullable=True),
        sa.Column("generation", sa.Integer(), nullable=False),
        sa.Column("last_checked_at", sa.BigInteger(), nullable=False),
        sa.Column("seen_ids", sa.JSON(), nullable=False),
        sa.CheckConstraint("id = 1", name="ck_skland_channel_singleton"),
        sa.ForeignKeyConstraint(["character_id"], ["skland_characters.id"], ondelete="SET NULL"),
    )
    op.create_table(
        "skland_channel_subscription",
        sa.Column("target", sa.Text(), primary_key=True),
        sa.Column("pending_ids", sa.JSON(), nullable=False),
    )


def downgrade(name: str = "") -> None:
    if name:
        return
    op.drop_table("skland_channel_subscription")
    op.drop_table("skland_channel_authorization")
