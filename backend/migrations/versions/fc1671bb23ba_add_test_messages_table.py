"""add messages table

Revision ID: fc1671bb23ba
Revises: 0001
Create Date: 2026-10-06 04:16:34.079646
"""

from alembic import op

revision = "fc1671bb23ba"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE TABLE messages (
               id   serial PRIMARY KEY,
               content  text NOT NULL);
        """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS messages;")
