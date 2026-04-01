"""add atc phraseology tables

Revision ID: e3419463cf5b
Revises: dddc8de3d395
Create Date: 2026-02-21 17:17:38.507826

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import sqlalchemy_utc
import sqlmodel.sql.sqltypes
from sqlmodel import Text

# revision identifiers, used by Alembic.
revision: str = 'e3419463cf5b'
down_revision: Union[str, None] = 'b41f7909ce01'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create ATC Phraseology tables
    op.create_table('atc_facilities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=20), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('name_ko', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('display_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('code')
    )

    op.create_table('atc_categories',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('facility_id', sa.Integer(), nullable=False),
        sa.Column('code', sa.String(length=50), nullable=False),
        sa.Column('name', sa.String(length=100), nullable=False),
        sa.Column('name_ko', sa.String(length=100), nullable=False),
        sa.Column('description', sa.Text(), nullable=True),
        sa.Column('flight_phase', sa.String(length=50), nullable=True),
        sa.Column('display_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['facility_id'], ['atc_facilities.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_atc_categories_facility_id', 'atc_categories', ['facility_id'])
    op.create_index('idx_atc_categories_flight_phase', 'atc_categories', ['flight_phase'])

    op.create_table('atc_phrases',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('category_id', sa.Integer(), nullable=False),
        sa.Column('role', sa.String(length=20), nullable=False),
        sa.Column('phrase', sa.Text(), nullable=False),
        sa.Column('phrase_ko', sa.Text(), nullable=True),
        sa.Column('meaning', sa.Text(), nullable=True),
        sa.Column('meaning_ko', sa.Text(), nullable=True),
        sa.Column('readback_required', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('pilot_readback_template', sa.Text(), nullable=True),
        sa.Column('tags', sa.Text(), nullable=True),  # JSON stored as TEXT
        sa.Column('context_conditions', sa.Text(), nullable=True),  # JSON stored as TEXT
        sa.Column('icao_standard', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('faa_standard', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('priority', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('display_order', sa.Integer(), nullable=False, server_default='0'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('source_document', sa.String(length=255), nullable=True),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['category_id'], ['atc_categories.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_atc_phrases_category_id', 'atc_phrases', ['category_id'])
    op.create_index('idx_atc_phrases_role', 'atc_phrases', ['role'])

    op.create_table('atc_phrase_contexts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('phrase_id', sa.Integer(), nullable=False),
        sa.Column('altitude_min', sa.Integer(), nullable=True),
        sa.Column('altitude_max', sa.Integer(), nullable=True),
        sa.Column('speed_min', sa.Integer(), nullable=True),
        sa.Column('speed_max', sa.Integer(), nullable=True),
        sa.Column('position_type', sa.String(length=50), nullable=True),
        sa.Column('distance_from_airport', sa.String(length=50), nullable=True),
        sa.Column('weather_conditions', sa.Text(), nullable=True),  # JSON stored as TEXT
        sa.Column('situation_type', sa.String(length=100), nullable=True),
        sa.Column('match_weight', sa.Float(), nullable=False, server_default='1.0'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['phrase_id'], ['atc_phrases.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_atc_phrase_contexts_phrase_id', 'atc_phrase_contexts', ['phrase_id'])

    op.create_table('atc_phrase_selections',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('instructor_id', sa.String(length=20), nullable=False),
        sa.Column('phrase_id', sa.Integer(), nullable=False),
        sa.Column('training_session_id', sa.String(length=100), nullable=True),
        sa.Column('notes', sa.Text(), nullable=True),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['phrase_id'], ['atc_phrases.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_atc_phrase_selections_instructor_id', 'atc_phrase_selections', ['instructor_id'])


def downgrade() -> None:
    op.drop_index('idx_atc_phrase_selections_instructor_id', table_name='atc_phrase_selections')
    op.drop_table('atc_phrase_selections')
    op.drop_index('idx_atc_phrase_contexts_phrase_id', table_name='atc_phrase_contexts')
    op.drop_table('atc_phrase_contexts')
    op.drop_index('idx_atc_phrases_role', table_name='atc_phrases')
    op.drop_index('idx_atc_phrases_category_id', table_name='atc_phrases')
    op.drop_table('atc_phrases')
    op.drop_index('idx_atc_categories_flight_phase', table_name='atc_categories')
    op.drop_index('idx_atc_categories_facility_id', table_name='atc_categories')
    op.drop_table('atc_categories')
    op.drop_table('atc_facilities')
