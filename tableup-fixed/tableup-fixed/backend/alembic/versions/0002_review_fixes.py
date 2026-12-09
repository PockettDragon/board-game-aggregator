"""Исправления ревью: BigInteger для telegram_id, JSON-колонки, флаг discoverable.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-09
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.alter_column("telegram_id", existing_type=sa.Integer(), type_=sa.BigInteger(), existing_nullable=False)
        # Текст вида '["a","b"]' в SQLite совместим с JSON как есть; в PostgreSQL нужен явный cast.
        batch.alter_column(
            "interests",
            existing_type=sa.Text(),
            type_=sa.JSON(),
            existing_nullable=False,
            postgresql_using="interests::json",
        )
        batch.add_column(sa.Column("discoverable", sa.Boolean(), nullable=False, server_default="0"))
    with op.batch_alter_table("clubs") as batch:
        batch.alter_column(
            "games",
            existing_type=sa.Text(),
            type_=sa.JSON(),
            existing_nullable=False,
            postgresql_using="games::json",
        )


def downgrade() -> None:
    with op.batch_alter_table("clubs") as batch:
        batch.alter_column(
            "games",
            existing_type=sa.JSON(),
            type_=sa.Text(),
            existing_nullable=False,
            postgresql_using="games::text",
        )
    with op.batch_alter_table("users") as batch:
        batch.drop_column("discoverable")
        batch.alter_column(
            "interests",
            existing_type=sa.JSON(),
            type_=sa.Text(),
            existing_nullable=False,
            postgresql_using="interests::text",
        )
        batch.alter_column("telegram_id", existing_type=sa.BigInteger(), type_=sa.Integer(), existing_nullable=False)
