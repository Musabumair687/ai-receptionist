"""initial_schema

Revision ID: 0001
Revises:
Create Date: 2026-11-25 01:18:48.956392

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        'clinics',
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('timezone', sa.Text(), server_default='UTC', nullable=False),
        sa.Column('currency', sa.Text(), nullable=False),
        sa.Column('email', sa.Text(), nullable=True),
        sa.Column('phone_e164', sa.Text(), nullable=True),
        sa.Column('address', sa.Text(), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("currency ~ '^[A-Z]{3}$'", name=op.f('ck_clinics_currency_format')),
        sa.CheckConstraint("email = lower(email) AND email <> '' AND email !~ '[[:space:]]'", name=op.f('ck_clinics_email_normalized')),
        sa.CheckConstraint("name ~ '[^[:space:]]'", name=op.f('ck_clinics_name_nonblank')),
        sa.CheckConstraint("phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name=op.f('ck_clinics_phone_format')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_clinics')),
    )
    op.create_index('uq_clinics_singleton', 'clinics', [sa.literal_column('(true)')], unique=True)
    op.create_table(
        'contacts',
        sa.Column('clinic_id', sa.Uuid(), nullable=False),
        sa.Column('display_name', sa.Text(), nullable=True),
        sa.Column('email', sa.Text(), nullable=True),
        sa.Column('phone_e164', sa.Text(), nullable=True),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("email = lower(email) AND email <> '' AND email !~ '[[:space:]]'", name=op.f('ck_contacts_email_normalized')),
        sa.CheckConstraint("phone_e164 ~ '^[+][1-9][0-9]{1,14}$'", name=op.f('ck_contacts_phone_format')),
        sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], name=op.f('fk_contacts_clinic_id_clinics'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_contacts')),
    )
    op.create_index(op.f('ix_contacts_clinic_id'), 'contacts', ['clinic_id'], unique=False)
    op.create_index('ix_contacts_email', 'contacts', ['email'], unique=False, postgresql_where=sa.text('email IS NOT NULL'))
    op.create_index('ix_contacts_phone_e164', 'contacts', ['phone_e164'], unique=False, postgresql_where=sa.text('phone_e164 IS NOT NULL'))
    op.create_table(
        'knowledge_sources',
        sa.Column('clinic_id', sa.Uuid(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('source_type', sa.Text(), nullable=False),
        sa.Column('locator', sa.Text(), nullable=True),
        sa.Column('inline_text', sa.Text(), nullable=True),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(source_type IN ('url', 'file') AND locator IS NOT NULL AND locator ~ '[^[:space:]]' AND inline_text IS NULL) OR (source_type = 'inline' AND locator IS NULL AND inline_text IS NOT NULL AND inline_text ~ '[^[:space:]]')", name=op.f('ck_knowledge_sources_source_fields')),
        sa.CheckConstraint("title ~ '[^[:space:]]'", name=op.f('ck_knowledge_sources_title_nonblank')),
        sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], name=op.f('fk_knowledge_sources_clinic_id_clinics'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_knowledge_sources')),
    )
    op.create_index(op.f('ix_knowledge_sources_clinic_id'), 'knowledge_sources', ['clinic_id'], unique=False)
    op.create_index('uq_knowledge_sources_locator', 'knowledge_sources', ['clinic_id', 'source_type', 'locator'], unique=True, postgresql_where=sa.text('locator IS NOT NULL'))
    op.create_table(
        'services',
        sa.Column('clinic_id', sa.Uuid(), nullable=False),
        sa.Column('name', sa.Text(), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('duration_minutes', sa.Integer(), nullable=False),
        sa.Column('price_minor_units', sa.BigInteger(), nullable=True),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("name ~ '[^[:space:]]'", name=op.f('ck_services_name_nonblank')),
        sa.CheckConstraint('duration_minutes > 0', name=op.f('ck_services_duration_positive')),
        sa.CheckConstraint('price_minor_units >= 0', name=op.f('ck_services_price_nonnegative')),
        sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], name=op.f('fk_services_clinic_id_clinics'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_services')),
    )
    op.create_index('uq_services_clinic_name', 'services', ['clinic_id', sa.literal_column('lower(btrim(name))')], unique=True)
    op.create_table(
        'users',
        sa.Column('clinic_id', sa.Uuid(), nullable=False),
        sa.Column('display_name', sa.Text(), nullable=False),
        sa.Column('email', sa.Text(), nullable=False),
        sa.Column('role', sa.Text(), nullable=False),
        sa.Column('archived_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("display_name ~ '[^[:space:]]'", name=op.f('ck_users_display_name_nonblank')),
        sa.CheckConstraint("email = lower(email) AND email <> '' AND email !~ '[[:space:]]'", name=op.f('ck_users_email_normalized')),
        sa.CheckConstraint("role IN ('owner', 'staff')", name=op.f('ck_users_role_allowed')),
        sa.ForeignKeyConstraint(['clinic_id'], ['clinics.id'], name=op.f('fk_users_clinic_id_clinics'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_users')),
        sa.UniqueConstraint('email', name=op.f('uq_users_email')),
    )
    op.create_index(op.f('ix_users_clinic_id'), 'users', ['clinic_id'], unique=False)
    op.create_table(
        'appointments',
        sa.Column('contact_id', sa.Uuid(), nullable=False),
        sa.Column('service_id', sa.Uuid(), nullable=False),
        sa.Column('starts_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('ends_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('status', sa.Text(), server_default='scheduled', nullable=False),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("status IN ('scheduled', 'completed', 'cancelled', 'no_show')", name=op.f('ck_appointments_status_allowed')),
        sa.CheckConstraint('ends_at > starts_at', name=op.f('ck_appointments_time_order')),
        sa.ForeignKeyConstraint(['contact_id'], ['contacts.id'], name=op.f('fk_appointments_contact_id_contacts'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['service_id'], ['services.id'], name=op.f('fk_appointments_service_id_services'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_appointments')),
    )
    op.create_index('ix_appointments_calendar', 'appointments', ['starts_at', 'id'], unique=False)
    op.create_index('ix_appointments_contact_history', 'appointments', ['contact_id', sa.literal_column('starts_at DESC'), 'id'], unique=False)
    op.create_index(op.f('ix_appointments_service_id'), 'appointments', ['service_id'], unique=False)
    op.create_table(
        'conversations',
        sa.Column('contact_id', sa.Uuid(), nullable=False),
        sa.Column('channel', sa.Text(), nullable=False),
        sa.Column('closed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("channel IN ('web', 'phone', 'sms')", name=op.f('ck_conversations_channel_allowed')),
        sa.CheckConstraint('closed_at >= created_at', name=op.f('ck_conversations_closed_after_creation')),
        sa.ForeignKeyConstraint(['contact_id'], ['contacts.id'], name=op.f('fk_conversations_contact_id_contacts'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_conversations')),
        sa.UniqueConstraint('id', 'contact_id', name=op.f('uq_conversations_id_contact_id')),
    )
    op.create_index('ix_conversations_contact_history', 'conversations', ['contact_id', sa.literal_column('created_at DESC'), 'id'], unique=False)
    op.create_table(
        'leads',
        sa.Column('contact_id', sa.Uuid(), nullable=False),
        sa.Column('conversation_id', sa.Uuid(), nullable=True),
        sa.Column('service_id', sa.Uuid(), nullable=True),
        sa.Column('source', sa.Text(), nullable=False),
        sa.Column('summary', sa.Text(), nullable=False),
        sa.Column('status', sa.Text(), server_default='new', nullable=False),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("source ~ '[^[:space:]]'", name=op.f('ck_leads_source_nonblank')),
        sa.CheckConstraint("status IN ('new', 'qualified', 'converted', 'closed')", name=op.f('ck_leads_status_allowed')),
        sa.CheckConstraint("summary ~ '[^[:space:]]'", name=op.f('ck_leads_summary_nonblank')),
        sa.ForeignKeyConstraint(['contact_id'], ['contacts.id'], name=op.f('fk_leads_contact_id_contacts'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['conversation_id', 'contact_id'], ['conversations.id', 'conversations.contact_id'], name=op.f('fk_leads_conversation_id_contact_id_conversations'), onupdate='RESTRICT', ondelete='RESTRICT', match='SIMPLE'),
        sa.ForeignKeyConstraint(['service_id'], ['services.id'], name=op.f('fk_leads_service_id_services'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_leads')),
    )
    op.create_index('ix_leads_contact_history', 'leads', ['contact_id', sa.literal_column('created_at DESC'), 'id'], unique=False)
    op.create_index('ix_leads_conversation_contact', 'leads', ['conversation_id', 'contact_id'], unique=False, postgresql_where=sa.text('conversation_id IS NOT NULL'))
    op.create_index('ix_leads_service_id', 'leads', ['service_id'], unique=False, postgresql_where=sa.text('service_id IS NOT NULL'))
    op.create_index('ix_leads_status_queue', 'leads', ['status', sa.literal_column('created_at DESC'), 'id'], unique=False)
    op.create_table(
        'messages',
        sa.Column('conversation_id', sa.Uuid(), nullable=False),
        sa.Column('author_kind', sa.Text(), nullable=False),
        sa.Column('author_user_id', sa.Uuid(), nullable=True),
        sa.Column('content', sa.Text(), nullable=False),
        sa.Column('delivery_status', sa.Text(), nullable=True),
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.CheckConstraint("(author_kind = 'staff') = (author_user_id IS NOT NULL)", name=op.f('ck_messages_staff_author')),
        sa.CheckConstraint("author_kind IN ('contact', 'staff', 'assistant', 'system')", name=op.f('ck_messages_author_kind_allowed')),
        sa.CheckConstraint("content ~ '[^[:space:]]'", name=op.f('ck_messages_content_nonblank')),
        sa.CheckConstraint("delivery_status IS NULL OR (author_kind IN ('staff', 'assistant') AND delivery_status IN ('pending', 'sent', 'delivered', 'failed'))", name=op.f('ck_messages_delivery_status_allowed')),
        sa.ForeignKeyConstraint(['author_user_id'], ['users.id'], name=op.f('fk_messages_author_user_id_users'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['conversation_id'], ['conversations.id'], name=op.f('fk_messages_conversation_id_conversations'), onupdate='RESTRICT', ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_messages')),
    )
    op.create_index('ix_messages_author_user_id', 'messages', ['author_user_id'], unique=False, postgresql_where=sa.text('author_user_id IS NOT NULL'))
    op.create_index('ix_messages_transcript', 'messages', ['conversation_id', 'created_at', 'id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table('messages')
    op.drop_table('leads')
    op.drop_table('conversations')
    op.drop_table('appointments')
    op.drop_table('users')
    op.drop_table('services')
    op.drop_table('knowledge_sources')
    op.drop_table('contacts')
    op.drop_table('clinics')
