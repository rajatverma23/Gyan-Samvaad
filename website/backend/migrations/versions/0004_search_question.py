"""Keep what was searched for when a follow-up was rewritten."""

from alembic import op
import sqlalchemy as sa

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column('messages', sa.Column('search_question', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('messages', 'search_question')
