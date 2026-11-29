"""init records

Revision ID: 0001
Revises:
Create Date: 2026-11-28
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    # v0.1.2 的桌面版由 create_all 建库，没有 alembic_version；已有 records
    # 时只补版本表，不再重复建表，旧快照才能原地升级。
    if "records" not in inspector.get_table_names():
        op.create_table(
            "records",
            sa.Column("id", sa.String(24), primary_key=True),
            sa.Column("kind", sa.String(48), nullable=False, index=True),
            sa.Column("status", sa.String(16), nullable=False),
            sa.Column("fields", sa.JSON(), nullable=False),
            sa.Column("result", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        )


def downgrade() -> None:
    op.drop_table("records")
