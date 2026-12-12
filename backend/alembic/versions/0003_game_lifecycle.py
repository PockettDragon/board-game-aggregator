"""Состояния встреч и записей, история переходов и единый учёт мест."""

import sqlalchemy as sa

from alembic import context, op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if not context.is_offline_mode():
        connection = op.get_bind()
        invalid_game = connection.scalar(
            sa.text(
                "SELECT games.id FROM games LEFT JOIN registrations ON registrations.game_id = games.id "
                "GROUP BY games.id, games.max_players "
                "HAVING games.max_players NOT BETWEEN 1 AND 50 OR COUNT(registrations.id) > games.max_players "
                "ORDER BY games.id LIMIT 1"
            )
        )
        if invalid_game is not None:
            raise RuntimeError(f"Встреча {invalid_game}: устраните расхождение лимита и записей до миграции 0003.")
    with op.batch_alter_table("games") as batch:
        batch.add_column(sa.Column("status", sa.String(20), nullable=False, server_default="published"))
        batch.create_check_constraint("ck_game_status", "status IN ('published', 'cancelled', 'completed')")
        batch.create_check_constraint("ck_game_max_players", "max_players BETWEEN 1 AND 50")
        batch.drop_column("reserved_count")

    with op.batch_alter_table("registrations") as batch:
        batch.add_column(sa.Column("status", sa.String(20), nullable=False, server_default="registered"))
        batch.create_check_constraint(
            "ck_registration_status", "status IN ('registered', 'cancelled', 'attended', 'no_show')"
        )
        batch.create_index("ix_registrations_game_status", ["game_id", "status"])

    op.create_table(
        "game_transitions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("game_id", sa.Integer(), sa.ForeignKey("games.id", ondelete="CASCADE"), nullable=False),
        sa.Column("registration_id", sa.Integer(), sa.ForeignKey("registrations.id", ondelete="CASCADE")),
        sa.Column("actor_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("previous_status", sa.String(20)),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("changed_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_game_transitions_game_id", "game_transitions", ["game_id"])
    # Из старых строк известны дата создания и факт записи. Актор не установлен.
    op.execute(
        "INSERT INTO game_transitions (game_id, status, changed_at) SELECT id, 'published', created_at FROM games"
    )
    op.execute(
        "INSERT INTO game_transitions (game_id, registration_id, status, changed_at) "
        "SELECT game_id, id, 'registered', created_at FROM registrations"
    )


def downgrade() -> None:
    if context.is_offline_mode():
        raise RuntimeError("Откат 0003 требует проверки сохранённой истории в подключённой базе.")
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT 1 FROM game_transitions WHERE previous_status IS NOT NULL LIMIT 1")):
        raise RuntimeError("Откат 0003 потеряет состояния и историю пилота. Используйте резервную копию.")

    with op.batch_alter_table("games") as batch:
        batch.add_column(sa.Column("reserved_count", sa.Integer(), nullable=False, server_default="0"))
        batch.drop_constraint("ck_game_max_players", type_="check")
        batch.drop_constraint("ck_game_status", type_="check")
        batch.drop_column("status")
    op.execute("UPDATE games SET reserved_count = (SELECT COUNT(*) FROM registrations WHERE game_id = games.id)")
    with op.batch_alter_table("games") as batch:
        batch.alter_column("reserved_count", existing_type=sa.Integer(), server_default=None)

    op.drop_table("game_transitions")
    with op.batch_alter_table("registrations") as batch:
        batch.drop_index("ix_registrations_game_status")
        batch.drop_constraint("ck_registration_status", type_="check")
        batch.drop_column("status")
