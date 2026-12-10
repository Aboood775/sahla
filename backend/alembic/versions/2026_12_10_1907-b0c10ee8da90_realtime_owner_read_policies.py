"""realtime owner read policies

Revision ID: b0c10ee8da90
Revises: c8ee5e34aefb
Create Date: 2026-12-10 19:07:09.205131

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b0c10ee8da90'
down_revision: Union[str, Sequence[str], None] = 'c8ee5e34aefb'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Tables the dashboard listens to via Supabase Realtime. Realtime delivers a change only if
# the signed-in user may SELECT the row, so each gets an owner-only read policy.
REALTIME_TABLES = ["conversations", "messages", "orders", "bookings"]
OWNER_CHECK = "business_id in (select id from public.businesses where owner_user_id = (select auth.uid()))"


def upgrade() -> None:
    """Upgrade schema."""
    # Supabase-only objects (auth schema, realtime publication): skip on plain Postgres.
    op.execute("""
    do $$
    begin
      if exists (select 1 from pg_namespace where nspname = 'auth') then
        create policy owner_read on public.businesses for select to authenticated
          using (owner_user_id = (select auth.uid()));
      end if;
    end $$;
    """)
    for table in REALTIME_TABLES:
        op.execute(f"""
        do $$
        begin
          if exists (select 1 from pg_namespace where nspname = 'auth') then
            create policy owner_read on public.{table} for select to authenticated
              using ({OWNER_CHECK});
          end if;
          if exists (select 1 from pg_publication where pubname = 'supabase_realtime') then
            alter publication supabase_realtime add table public.{table};
          end if;
        end $$;
        """)


def downgrade() -> None:
    """Downgrade schema."""
    for table in REALTIME_TABLES:
        op.execute(f"""
        do $$
        begin
          if exists (select 1 from pg_publication_tables
                     where pubname = 'supabase_realtime' and tablename = '{table}') then
            alter publication supabase_realtime drop table public.{table};
          end if;
        end $$;
        """)
        op.execute(f"drop policy if exists owner_read on public.{table}")
    op.execute("drop policy if exists owner_read on public.businesses")
