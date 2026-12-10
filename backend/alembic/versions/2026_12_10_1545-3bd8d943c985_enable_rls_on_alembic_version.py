"""enable rls on alembic_version

Revision ID: 3bd8d943c985
Revises: 9585b46fcdcc
Create Date: 2026-12-10 15:45:09.627307

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '3bd8d943c985'
down_revision: Union[str, Sequence[str], None] = '9585b46fcdcc'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # Hide Alembic's bookkeeping table from Supabase's public REST API.
    # Migrations connect as the table owner, which bypasses RLS.
    op.execute("ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("ALTER TABLE public.alembic_version DISABLE ROW LEVEL SECURITY")
