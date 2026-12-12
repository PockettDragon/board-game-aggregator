"""Organizer card, cancellation reason and history of meeting changes."""

import sqlalchemy as sa

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

TEXT_FIELDS = {
    "entrance": 240,
    "price_details": 240,
    "language": 60,
    "rpg_system": 80,
    "participation_rules": 1000,
    "cancellation_reason": 500,
}


def upgrade() -> None:
    for name, length in TEXT_FIELDS.items():
        op.add_column("games", sa.Column(name, sa.String(length), nullable=False, server_default=""))
    op.add_column("games", sa.Column("solo_welcome", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("games", sa.Column("duration_minutes", sa.Integer()))
    op.create_table(
        "game_edits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("game_id", sa.Integer(), sa.ForeignKey("games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("before", sa.JSON(), nullable=False),
        sa.Column("after", sa.JSON(), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_game_edits_game_id", "game_edits", ["game_id"])


def downgrade() -> None:
    op.drop_table("game_edits")
    with op.batch_alter_table("games") as batch:
        for name in (*TEXT_FIELDS, "solo_welcome", "duration_minutes"):
            batch.drop_column(name)
