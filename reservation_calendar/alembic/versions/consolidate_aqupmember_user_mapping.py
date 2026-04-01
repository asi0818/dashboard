"""consolidate_aqupmember_user_mapping

Revision ID: consolidate_aqupmember_user_mapping
Revises: 13d80f4e6a05
Create Date: 2026-01-22

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'consolidate_aqupmember'
down_revision: Union[str, None] = '13d80f4e6a05'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """
    마이그레이션: aqupMember 테이블 통합
    - Calendar.host_id: int → VARCHAR(40) FK aqupMember.userId
    - Booking.guest_id: int → VARCHAR(40) FK aqupMember.userId
    - Calendar.google_calendar_id: 옵션 설정
    """
    # 1. Calendar 테이블의 google_calendar_id를 nullable로 변경
    op.alter_column('calendars', 'google_calendar_id',
                   existing_type=sa.String(1024),
                   nullable=True)

    # 2. Calendar.host_id를 int에서 VARCHAR(40)로 변경
    # MySQL에서 FK를 변경하려면 먼저 FK를 삭제하고 컬럼을 변경해야 함
    op.drop_constraint('fk_calendars_host_id', 'calendars', type_='foreignkey')
    op.drop_column('calendars', 'host_id')
    op.add_column('calendars', sa.Column('host_id', sa.String(40), nullable=False))
    op.create_foreign_key('fk_calendars_host_id_aqupmember_userid',
                         'calendars', 'aqupMember',
                         ['host_id'], ['userId'])

    # 3. Booking.guest_id를 int에서 VARCHAR(40)로 변경
    op.drop_constraint('fk_bookings_guest_id', 'bookings', type_='foreignkey')
    op.drop_column('bookings', 'guest_id')
    op.add_column('bookings', sa.Column('guest_id', sa.String(40), nullable=False))
    op.create_foreign_key('fk_bookings_guest_id_aqupmember_userid',
                         'bookings', 'aqupMember',
                         ['guest_id'], ['userId'])


def downgrade() -> None:
    """
    롤백: 이전 INT 기반 시스템으로 복구
    """
    # 1. Booking.guest_id를 VARCHAR(40)에서 int로 복원
    op.drop_constraint('fk_bookings_guest_id_aqupmember_userid', 'bookings', type_='foreignkey')
    op.drop_column('bookings', 'guest_id')
    op.add_column('bookings', sa.Column('guest_id', sa.Integer(), nullable=False))
    op.create_foreign_key('fk_bookings_guest_id', 'bookings', 'users',
                         ['guest_id'], ['id'])

    # 2. Calendar.host_id를 VARCHAR(40)에서 int로 복원
    op.drop_constraint('fk_calendars_host_id_aqupmember_userid', 'calendars', type_='foreignkey')
    op.drop_column('calendars', 'host_id')
    op.add_column('calendars', sa.Column('host_id', sa.Integer(), nullable=False))
    op.create_foreign_key('fk_calendars_host_id', 'calendars', 'users',
                         ['host_id'], ['id'])

    # 3. Calendar.google_calendar_id를 NOT NULL로 복원
    op.alter_column('calendars', 'google_calendar_id',
                   existing_type=sa.String(1024),
                   nullable=False)
