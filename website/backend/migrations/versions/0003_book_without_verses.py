"""A source may have no verses ("general" entries belong to no book)."""

from alembic import op
import sqlalchemy as sa

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column('sources', 'verse_label', existing_type=sa.Text(), nullable=True)


def downgrade() -> None:
    op.execute("UPDATE sources SET verse_label = 'shloka' WHERE verse_label IS NULL")
    op.alter_column('sources', 'verse_label', existing_type=sa.Text(), nullable=False)
