"""normalize arabic in chunks tsv

Revision ID: 437f4a1e90c3
Revises: 3bd8d943c985
Create Date: 2026-12-10 15:57:41.771780

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '437f4a1e90c3'
down_revision: Union[str, Sequence[str], None] = '3bd8d943c985'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Frozen copy of app.models.knowledge.TSV_EXPRESSION at this revision.
TSV_NORMALIZED = (
    "to_tsvector('simple', translate("
    "regexp_replace(lower(content), '[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]', '', 'g'), "
    "'أإآٱىةؤئ٠١٢٣٤٥٦٧٨٩', 'اااايهوي0123456789'))"
)


def upgrade() -> None:
    """Upgrade schema."""
    # PG17+: change the generated column's expression in place (rewrites existing rows).
    op.execute(f"ALTER TABLE chunks ALTER COLUMN tsv SET EXPRESSION AS ({TSV_NORMALIZED})")


def downgrade() -> None:
    """Downgrade schema."""
    op.execute("ALTER TABLE chunks ALTER COLUMN tsv SET EXPRESSION AS (to_tsvector('simple', content))")
