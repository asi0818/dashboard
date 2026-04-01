"""add airport ground data tables

Revision ID: f8a92d7c3e01
Revises: e3419463cf5b
Create Date: 2026-02-21 18:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlalchemy_utc

# revision identifiers, used by Alembic.
revision: str = 'f8a92d7c3e01'
down_revision: Union[str, None] = 'e3419463cf5b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create airports table
    op.create_table('airports',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('icao_code', sa.String(length=4), nullable=False),
        sa.Column('iata_code', sa.String(length=3), nullable=True),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('name_ko', sa.String(length=200), nullable=False),
        sa.Column('latitude', sa.Float(), nullable=False),
        sa.Column('longitude', sa.Float(), nullable=False),
        sa.Column('elevation_ft', sa.Integer(), nullable=False),
        sa.Column('magnetic_variation', sa.Float(), nullable=True),
        sa.Column('transition_altitude', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('aip_effective_date', sa.DateTime(), nullable=True),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('icao_code')
    )
    op.create_index('idx_airports_icao_code', 'airports', ['icao_code'])

    # Create runways table
    op.create_table('runways',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('airport_id', sa.Integer(), nullable=False),
        sa.Column('designator', sa.String(length=4), nullable=False),
        sa.Column('reciprocal', sa.String(length=4), nullable=True),
        sa.Column('length_m', sa.Integer(), nullable=False),
        sa.Column('width_m', sa.Integer(), nullable=False),
        sa.Column('surface', sa.String(length=50), nullable=False),
        sa.Column('pcn', sa.String(length=50), nullable=True),
        sa.Column('true_bearing', sa.Float(), nullable=False),
        sa.Column('threshold_lat', sa.Float(), nullable=False),
        sa.Column('threshold_lon', sa.Float(), nullable=False),
        sa.Column('threshold_elev_ft', sa.Float(), nullable=True),
        sa.Column('ils_category', sa.String(length=20), nullable=True),
        sa.Column('tora', sa.Integer(), nullable=True),
        sa.Column('toda', sa.Integer(), nullable=True),
        sa.Column('asda', sa.Integer(), nullable=True),
        sa.Column('lda', sa.Integer(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['airport_id'], ['airports.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_runways_airport_id', 'runways', ['airport_id'])

    # Create taxiways table
    op.create_table('taxiways',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('airport_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=10), nullable=False),
        sa.Column('width_m', sa.Float(), nullable=True),
        sa.Column('surface', sa.String(length=50), nullable=True),
        sa.Column('pcn', sa.String(length=50), nullable=True),
        sa.Column('taxiway_type', sa.String(length=30), nullable=False, server_default='standard'),
        sa.Column('has_centerline_lights', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('has_edge_lights', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['airport_id'], ['airports.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_taxiways_airport_id', 'taxiways', ['airport_id'])

    # Create holding_points table
    op.create_table('holding_points',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('runway_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=20), nullable=False),
        sa.Column('taxiway_name', sa.String(length=10), nullable=False),
        sa.Column('available_tora', sa.Integer(), nullable=True),
        sa.Column('available_toda', sa.Integer(), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('ils_critical_area', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('has_stop_bar', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['runway_id'], ['runways.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_holding_points_runway_id', 'holding_points', ['runway_id'])

    # Create parking_stands table
    op.create_table('parking_stands',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('airport_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=20), nullable=False),
        sa.Column('apron_name', sa.String(length=50), nullable=True),
        sa.Column('latitude', sa.Float(), nullable=True),
        sa.Column('longitude', sa.Float(), nullable=True),
        sa.Column('heading', sa.Float(), nullable=True),
        sa.Column('stand_type', sa.String(length=30), nullable=False, server_default='contact'),
        sa.Column('max_wingspan_m', sa.Float(), nullable=True),
        sa.Column('max_length_m', sa.Float(), nullable=True),
        sa.Column('max_aircraft_code', sa.String(length=2), nullable=True),
        sa.Column('has_jetbridge', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('has_gpu', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('has_fuel_hydrant', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('terminal', sa.String(length=50), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['airport_id'], ['airports.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_parking_stands_airport_id', 'parking_stands', ['airport_id'])

    # Create taxi_routes table
    op.create_table('taxi_routes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('airport_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=50), nullable=True),
        sa.Column('from_stand', sa.String(length=20), nullable=True),
        sa.Column('from_taxiway', sa.String(length=10), nullable=True),
        sa.Column('to_runway', sa.String(length=4), nullable=False),
        sa.Column('to_holding_point', sa.String(length=20), nullable=False),
        sa.Column('route_taxiways', sa.Text(), nullable=False),
        sa.Column('distance_m', sa.Integer(), nullable=True),
        sa.Column('estimated_time_min', sa.Float(), nullable=True),
        sa.Column('route_type', sa.String(length=20), nullable=False, server_default='departure'),
        sa.Column('preferred', sa.Boolean(), nullable=False, server_default='0'),
        sa.Column('remarks', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['airport_id'], ['airports.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_taxi_routes_airport_id', 'taxi_routes', ['airport_id'])

    # Create radio_frequencies table
    op.create_table('radio_frequencies',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('airport_id', sa.Integer(), nullable=False),
        sa.Column('facility_type', sa.String(length=20), nullable=False),
        sa.Column('callsign', sa.String(length=50), nullable=False),
        sa.Column('frequency', sa.String(length=20), nullable=False),
        sa.Column('frequency_mhz', sa.Float(), nullable=False),
        sa.Column('secondary_frequency', sa.String(length=20), nullable=True),
        sa.Column('hours', sa.String(length=50), nullable=False, server_default='H24'),
        sa.Column('remarks', sa.Text(), nullable=True),
        sa.Column('is_active', sa.Boolean(), nullable=False, server_default='1'),
        sa.Column('created_at', sqlalchemy_utc.sqltypes.UtcDateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['airport_id'], ['airports.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('idx_radio_frequencies_airport_id', 'radio_frequencies', ['airport_id'])


def downgrade() -> None:
    op.drop_index('idx_radio_frequencies_airport_id', table_name='radio_frequencies')
    op.drop_table('radio_frequencies')
    op.drop_index('idx_taxi_routes_airport_id', table_name='taxi_routes')
    op.drop_table('taxi_routes')
    op.drop_index('idx_parking_stands_airport_id', table_name='parking_stands')
    op.drop_table('parking_stands')
    op.drop_index('idx_holding_points_runway_id', table_name='holding_points')
    op.drop_table('holding_points')
    op.drop_index('idx_taxiways_airport_id', table_name='taxiways')
    op.drop_table('taxiways')
    op.drop_index('idx_runways_airport_id', table_name='runways')
    op.drop_table('runways')
    op.drop_index('idx_airports_icao_code', table_name='airports')
    op.drop_table('airports')
