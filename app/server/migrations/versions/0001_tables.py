"""The app server's tables"""

from alembic import op
import sqlalchemy as sa
import pgvector.sqlalchemy

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute('CREATE EXTENSION IF NOT EXISTS vector')
    op.create_table('sources',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('code', sa.Text(), nullable=False),
    sa.Column('name_en', sa.Text(), nullable=False),
    sa.Column('name_hi', sa.Text(), nullable=False),
    sa.Column('verse_label', sa.Text(), nullable=True),
    sa.CheckConstraint("verse_label IN ('sutra', 'shloka')", name=op.f('ck_sources_verse_label')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_sources')),
    sa.UniqueConstraint('code', name=op.f('uq_sources_code'))
    )
    op.create_table('users',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('email', sa.Text(), nullable=True),
    sa.Column('password_hash', sa.Text(), nullable=True),
    sa.Column('role', sa.Text(), server_default='guest', nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(role = 'guest') = (email IS NULL)", name=op.f('ck_users_guest_has_no_email')),
    sa.CheckConstraint("role IN ('guest', 'user', 'admin')", name=op.f('ck_users_role')),
    sa.CheckConstraint('(email IS NULL) = (password_hash IS NULL)', name=op.f('ck_users_email_with_password')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_users'))
    )
    op.create_index('uq_users_email_lower', 'users', [sa.literal_column('lower(email)')], unique=True)
    op.create_table('conversations',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('deleted_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint('deleted_at IS NULL OR user_id IS NULL', name=op.f('ck_conversations_deleted_is_unlinked')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_conversations_user_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_conversations'))
    )
    op.create_index(op.f('ix_conversations_user_id'), 'conversations', ['user_id'], unique=False)
    op.create_table('qa_entries',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('source_id', sa.Integer(), nullable=False),
    sa.Column('external_id', sa.Text(), nullable=True),
    sa.Column('entry_type', sa.Text(), server_default='', nullable=False),
    sa.Column('question_en', sa.Text(), nullable=False),
    sa.Column('question_hi', sa.Text(), nullable=True),
    sa.Column('answer_en', sa.Text(), nullable=False),
    sa.Column('answer_hi', sa.Text(), nullable=True),
    sa.Column('sanskrit', sa.Text(), nullable=True),
    sa.Column('sanskrit_romanised', sa.Text(), nullable=True),
    sa.Column('reference_raw', sa.Text(), server_default='', nullable=False),
    sa.Column('reference_url', sa.Text(), nullable=True),
    sa.Column('page_number', sa.Text(), nullable=True),
    sa.Column('verse_number', sa.Text(), nullable=True),
    sa.Column('reference_problem', sa.Text(), nullable=True),
    sa.Column('active', sa.Boolean(), server_default=sa.text('true'), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['source_id'], ['sources.id'], name=op.f('fk_qa_entries_source_id')),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_qa_entries')),
    sa.UniqueConstraint('source_id', 'external_id', name=op.f('uq_qa_entries_source_id_external_id'))
    )
    op.create_table('user_sessions',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('token_hash', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_user_sessions_user_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_user_sessions')),
    sa.UniqueConstraint('token_hash', name=op.f('uq_user_sessions_token_hash'))
    )
    op.create_index(op.f('ix_user_sessions_user_id'), 'user_sessions', ['user_id'], unique=False)
    op.create_table('messages',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('conversation_id', sa.Uuid(), nullable=False),
    sa.Column('language', sa.Text(), nullable=False),
    sa.Column('input_mode', sa.Text(), server_default='typed', nullable=False),
    sa.Column('question', sa.Text(), nullable=False),
    sa.Column('search_question', sa.Text(), nullable=True),
    sa.Column('answer', sa.Text(), nullable=False),
    sa.Column('matched_entry_id', sa.Integer(), nullable=True),
    sa.Column('suggested_entry_id', sa.Integer(), nullable=True),
    sa.Column('score', sa.Double(), nullable=True),
    sa.Column('answer_source', sa.Text(), nullable=False),
    sa.Column('model', sa.Text(), nullable=True),
    sa.Column('response_ms', sa.Integer(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("(answer_source = 'model') = (model IS NOT NULL)", name=op.f('ck_messages_model_answer_names_model')),
    sa.CheckConstraint("answer_source IN ('model', 'stored', 'none')", name=op.f('ck_messages_answer_source')),
    sa.CheckConstraint("input_mode IN ('typed', 'voice')", name=op.f('ck_messages_input_mode')),
    sa.CheckConstraint("language IN ('en', 'hi')", name=op.f('ck_messages_language')),
    sa.CheckConstraint('response_ms >= 0', name=op.f('ck_messages_response_ms')),
    sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], name=op.f('fk_messages_conversation_id'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['matched_entry_id'], ['qa_entries.id'], name=op.f('fk_messages_matched_entry_id'), ondelete='SET NULL'),
    sa.ForeignKeyConstraint(['suggested_entry_id'], ['qa_entries.id'], name=op.f('fk_messages_suggested_entry_id'), ondelete='SET NULL'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_messages'))
    )
    op.create_index(op.f('ix_messages_conversation_id'), 'messages', ['conversation_id'], unique=False)
    op.create_index(op.f('ix_messages_created_at'), 'messages', ['created_at'], unique=False)
    op.create_index(op.f('ix_messages_matched_entry_id'), 'messages', ['matched_entry_id'], unique=False)
    op.create_table('qa_embeddings',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('entry_id', sa.Integer(), nullable=False),
    sa.Column('language', sa.Text(), nullable=False),
    sa.Column('model', sa.Text(), nullable=False),
    sa.Column('text_hash', sa.Text(), nullable=False),
    sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("language IN ('en', 'hi')", name=op.f('ck_qa_embeddings_language')),
    sa.ForeignKeyConstraint(['entry_id'], ['qa_entries.id'], name=op.f('fk_qa_embeddings_entry_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_qa_embeddings')),
    sa.UniqueConstraint('entry_id', 'language', 'model', name=op.f('uq_qa_embeddings_entry_id_language_model'))
    )
    op.create_table('feedback',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('message_id', sa.Integer(), nullable=False),
    sa.Column('rating', sa.SmallInteger(), nullable=False),
    sa.Column('comment', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('rating IN (-1, 1)', name=op.f('ck_feedback_rating')),
    sa.ForeignKeyConstraint(['message_id'], ['messages.id'], name=op.f('fk_feedback_message_id'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_feedback')),
    sa.UniqueConstraint('message_id', name=op.f('uq_feedback_message_id'))
    )


def downgrade() -> None:
    op.drop_table('feedback')
    op.drop_table('qa_embeddings')
    op.drop_index(op.f('ix_messages_matched_entry_id'), table_name='messages')
    op.drop_index(op.f('ix_messages_created_at'), table_name='messages')
    op.drop_index(op.f('ix_messages_conversation_id'), table_name='messages')
    op.drop_table('messages')
    op.drop_index(op.f('ix_user_sessions_user_id'), table_name='user_sessions')
    op.drop_table('user_sessions')
    op.drop_table('qa_entries')
    op.drop_index(op.f('ix_conversations_user_id'), table_name='conversations')
    op.drop_table('conversations')
    op.drop_index('uq_users_email_lower', table_name='users')
    op.drop_table('users')
    op.drop_table('sources')
    op.execute('DROP EXTENSION IF EXISTS vector')
