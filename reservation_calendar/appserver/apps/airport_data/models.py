"""
Airport Ground Movement Data Models

Stores airport taxiway, runway, and parking stand information
for realistic ATC simulation with proper taxi routes.
"""
from datetime import datetime, timezone
from typing import Optional, List
from sqlmodel import SQLModel, Field, Relationship
from sqlalchemy import Column, Text
from sqlalchemy_utc import UtcDateTime
import json


def utc_now():
    """Return timezone-aware UTC datetime"""
    return datetime.now(timezone.utc)


class Airport(SQLModel, table=True):
    """Airport basic information"""
    __tablename__ = "airports"

    id: Optional[int] = Field(default=None, primary_key=True)
    icao_code: str = Field(max_length=4, unique=True, index=True)  # RKSS, RKSI
    iata_code: Optional[str] = Field(default=None, max_length=3)   # GMP, ICN
    name: str = Field(max_length=200)                               # Seoul/Gimpo International
    name_ko: str = Field(max_length=200)                            # 서울/김포국제공항

    # Location
    latitude: float                                                  # 37.5583
    longitude: float                                                 # 126.7906
    elevation_ft: int                                                # 59 (feet)
    magnetic_variation: Optional[float] = Field(default=None)        # -9.0 (West)

    # ATC Info
    transition_altitude: Optional[int] = Field(default=None)         # 14000

    # Metadata
    is_active: bool = Field(default=True)
    aip_effective_date: Optional[datetime] = Field(default=None)
    created_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()")
    )
    updated_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()", onupdate=utc_now)
    )

    # Relationships
    runways: List["Runway"] = Relationship(back_populates="airport")
    taxiways: List["Taxiway"] = Relationship(back_populates="airport")
    parking_stands: List["ParkingStand"] = Relationship(back_populates="airport")
    radio_frequencies: List["RadioFrequency"] = Relationship(back_populates="airport")


class Runway(SQLModel, table=True):
    """Runway information"""
    __tablename__ = "runways"

    id: Optional[int] = Field(default=None, primary_key=True)
    airport_id: int = Field(foreign_key="airports.id", index=True)

    # Runway designator (e.g., "14L/32R" stored as two entries: "14L" and "32R")
    designator: str = Field(max_length=4)  # 14L, 32R, 33, etc.
    reciprocal: Optional[str] = Field(default=None, max_length=4)  # Opposite end

    # Physical characteristics
    length_m: int                             # 3600
    width_m: int                              # 60
    surface: str = Field(max_length=50)       # Asphalt, Concrete
    pcn: Optional[str] = Field(default=None, max_length=50)  # PCR 693/F/B/X/T

    # Location
    true_bearing: float                       # 135.01
    threshold_lat: float
    threshold_lon: float
    threshold_elev_ft: Optional[float] = Field(default=None)

    # Operations
    ils_category: Optional[str] = Field(default=None, max_length=20)  # CAT II, CAT III

    # Declared distances (meters)
    tora: Optional[int] = Field(default=None)  # Take-Off Run Available
    toda: Optional[int] = Field(default=None)  # Take-Off Distance Available
    asda: Optional[int] = Field(default=None)  # Accelerate-Stop Distance Available
    lda: Optional[int] = Field(default=None)   # Landing Distance Available

    is_active: bool = Field(default=True)
    created_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()")
    )

    # Relationships
    airport: Optional[Airport] = Relationship(back_populates="runways")
    holding_points: List["HoldingPoint"] = Relationship(back_populates="runway")


class Taxiway(SQLModel, table=True):
    """Taxiway information"""
    __tablename__ = "taxiways"

    id: Optional[int] = Field(default=None, primary_key=True)
    airport_id: int = Field(foreign_key="airports.id", index=True)

    name: str = Field(max_length=10)          # A, B1, B2, C, D1, E1, F2, G, etc.

    # Physical characteristics
    width_m: Optional[float] = Field(default=None)    # 35, 30, 23
    surface: Optional[str] = Field(default=None, max_length=50)
    pcn: Optional[str] = Field(default=None, max_length=50)

    # Type
    taxiway_type: str = Field(default="standard", max_length=30)  # standard, rapid_exit, apron

    # For centerline lights
    has_centerline_lights: bool = Field(default=True)
    has_edge_lights: bool = Field(default=True)

    is_active: bool = Field(default=True)
    created_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()")
    )

    # Relationships
    airport: Optional[Airport] = Relationship(back_populates="taxiways")


class HoldingPoint(SQLModel, table=True):
    """Runway holding points at taxiway-runway intersections"""
    __tablename__ = "holding_points"

    id: Optional[int] = Field(default=None, primary_key=True)
    runway_id: int = Field(foreign_key="runways.id", index=True)

    name: str = Field(max_length=20)           # A1, B2, C1, etc.
    taxiway_name: str = Field(max_length=10)   # Reference taxiway name

    # For intersection takeoffs
    available_tora: Optional[int] = Field(default=None)  # TORA from this point
    available_toda: Optional[int] = Field(default=None)

    # Location
    latitude: Optional[float] = Field(default=None)
    longitude: Optional[float] = Field(default=None)

    # ILS sensitive area
    ils_critical_area: bool = Field(default=False)

    has_stop_bar: bool = Field(default=True)

    created_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()")
    )

    # Relationships
    runway: Optional[Runway] = Relationship(back_populates="holding_points")


class ParkingStand(SQLModel, table=True):
    """Aircraft parking stand/gate information"""
    __tablename__ = "parking_stands"

    id: Optional[int] = Field(default=None, primary_key=True)
    airport_id: int = Field(foreign_key="airports.id", index=True)

    name: str = Field(max_length=20)           # 1, 2, 3A, 101, etc.
    apron_name: Optional[str] = Field(default=None, max_length=50)  # Main Apron, Cargo Apron

    # Location
    latitude: Optional[float] = Field(default=None)
    longitude: Optional[float] = Field(default=None)
    heading: Optional[float] = Field(default=None)  # Parking heading

    # Characteristics
    stand_type: str = Field(default="contact", max_length=30)  # contact, remote, cargo
    max_wingspan_m: Optional[float] = Field(default=None)
    max_length_m: Optional[float] = Field(default=None)
    max_aircraft_code: Optional[str] = Field(default=None, max_length=2)  # A, B, C, D, E, F

    # Services
    has_jetbridge: bool = Field(default=False)
    has_gpu: bool = Field(default=True)       # Ground Power Unit
    has_fuel_hydrant: bool = Field(default=False)

    # Terminal association
    terminal: Optional[str] = Field(default=None, max_length=50)  # T1, T2, Cargo

    is_active: bool = Field(default=True)
    created_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()")
    )

    # Relationships
    airport: Optional[Airport] = Relationship(back_populates="parking_stands")


class TaxiRoute(SQLModel, table=True):
    """Standard taxi routes from parking stands to runways"""
    __tablename__ = "taxi_routes"

    id: Optional[int] = Field(default=None, primary_key=True)
    airport_id: int = Field(foreign_key="airports.id", index=True)

    # Route definition
    name: Optional[str] = Field(default=None, max_length=50)  # Optional route name

    from_stand: Optional[str] = Field(default=None, max_length=20)  # Stand name
    from_taxiway: Optional[str] = Field(default=None, max_length=10)  # Or taxiway

    to_runway: str = Field(max_length=4)       # Target runway
    to_holding_point: str = Field(max_length=20)  # Holding point name

    # The actual route as ordered list of taxiways
    # Stored as JSON: ["A", "B1", "C", "D2"]
    route_taxiways: str = Field(sa_column=Column(Text))  # JSON array

    # Distance and time estimates
    distance_m: Optional[int] = Field(default=None)
    estimated_time_min: Optional[float] = Field(default=None)

    # Usage
    route_type: str = Field(default="departure", max_length=20)  # departure, arrival
    preferred: bool = Field(default=False)     # Is this a preferred/standard route?

    remarks: Optional[str] = Field(default=None, sa_column=Column(Text))

    is_active: bool = Field(default=True)
    created_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()")
    )

    @property
    def taxiways(self) -> List[str]:
        """Parse route_taxiways JSON to list"""
        try:
            return json.loads(self.route_taxiways) if self.route_taxiways else []
        except:
            return []

    @taxiways.setter
    def taxiways(self, value: List[str]):
        """Set route_taxiways from list"""
        self.route_taxiways = json.dumps(value)


class RadioFrequency(SQLModel, table=True):
    """ATC radio frequencies for the airport"""
    __tablename__ = "radio_frequencies"

    id: Optional[int] = Field(default=None, primary_key=True)
    airport_id: int = Field(foreign_key="airports.id", index=True)

    facility_type: str = Field(max_length=20)  # TWR, GND, APP, DEP, ATIS, CLR
    callsign: str = Field(max_length=50)       # Gimpo Tower, Seoul Approach
    frequency: str = Field(max_length=20)      # 118.1MHz
    frequency_mhz: float                       # 118.1 (for programmatic use)

    # Alternate frequencies
    secondary_frequency: Optional[str] = Field(default=None, max_length=20)

    # Service hours
    hours: str = Field(default="H24", max_length=50)  # H24, HO, etc.

    remarks: Optional[str] = Field(default=None, sa_column=Column(Text))

    is_active: bool = Field(default=True)
    created_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(UtcDateTime(timezone=True), server_default="now()")
    )

    # Relationships
    airport: Optional[Airport] = Relationship(back_populates="radio_frequencies")
