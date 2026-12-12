"""Store pilot access, acknowledgements, operator actions and privacy requests."""

import sqlalchemy as sa

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.alter_column("telegram_id", existing_type=sa.BigInteger(), nullable=True)
        batch.add_column(sa.Column("organizer_approved", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("blocked", sa.Boolean(), nullable=False, server_default=sa.false()))
        batch.add_column(sa.Column("organizer_contact", sa.String(240), nullable=False, server_default=""))
        batch.add_column(sa.Column("rules_version", sa.String(50)))
        batch.add_column(sa.Column("rules_accepted_at", sa.DateTime(timezone=True)))
        batch.add_column(sa.Column("consent_version", sa.String(50)))
        batch.add_column(sa.Column("consent_accepted_at", sa.DateTime(timezone=True)))
    op.add_column("clubs", sa.Column("pilot_approved", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("games", sa.Column("moderated", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.create_table(
        "operator_audit",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("target_type", sa.String(30), nullable=False),
        sa.Column("target_id", sa.Integer()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_table(
        "privacy_requests",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(12), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "uq_privacy_requests_pending",
        "privacy_requests",
        ["user_id", "kind"],
        unique=True,
        sqlite_where=sa.text("completed_at IS NULL"),
        postgresql_where=sa.text("completed_at IS NULL"),
    )


def downgrade() -> None:
    op.drop_table("privacy_requests")
    op.drop_table("operator_audit")
    with op.batch_alter_table("games") as batch:
        batch.drop_column("moderated")
    with op.batch_alter_table("clubs") as batch:
        batch.drop_column("pilot_approved")
    # Keep historical foreign keys without recovering erased Telegram identifiers.
    users = sa.table("users", sa.column("id", sa.Integer()), sa.column("telegram_id", sa.BigInteger()))
    op.execute(
        users.update().where(users.c.telegram_id.is_(None)).values(telegram_id=sa.literal(-9223372036854775808, type_=sa.BigInteger()) + users.c.id)
    )
    with op.batch_alter_table("users") as batch:
        batch.drop_column("consent_accepted_at")
        batch.drop_column("consent_version")
        batch.drop_column("rules_accepted_at")
        batch.drop_column("rules_version")
        batch.drop_column("organizer_contact")
        batch.drop_column("blocked")
        batch.drop_column("organizer_approved")
        batch.alter_column("telegram_id", existing_type=sa.BigInteger(), nullable=False)
