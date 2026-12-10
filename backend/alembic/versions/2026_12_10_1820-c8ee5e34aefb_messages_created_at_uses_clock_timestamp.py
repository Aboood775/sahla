"""messages created_at uses clock_timestamp

Revision ID: c8ee5e34aefb
Revises: 7208eebf3e32
Create Date: 2026-12-10 18:20:47.807187

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c8ee5e34aefb'
down_revision: Union[str, Sequence[str], None] = '7208eebf3e32'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column("messages", "created_at", server_default=sa.text("clock_timestamp()"))


def downgrade() -> None:
    """Downgrade schema."""
    op.alter_column("messages", "created_at", server_default=sa.text("now()"))
