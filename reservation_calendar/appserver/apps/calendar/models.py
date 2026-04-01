from typing import TYPE_CHECKING, Optional
from datetime import date, time, timezone, datetime

from fastapi_storages import FileSystemStorage
from fastapi_storages import StorageFile
from fastapi_storages.integrations.sqlalchemy import FileType
from sqlalchemy.dialects.postgresql import JSONB
from pydantic import AwareDatetime, computed_field
from sqlalchemy_utc import UtcDateTime
from sqlmodel import SQLModel, Field, Relationship, Text, JSON, func, String, Column
from sqlmodel.main import SQLModelConfig
import json
from sqlalchemy.types import TypeDecorator

class JSONText(TypeDecorator):
    """
    TypeDecorator to automatically serialize/deserialize JSON for TEXT columns.
    Used for MySQL/MariaDB compatibility where Native JSON type might be missing or limited.
    """
    impl = Text
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return json.dumps(value)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            # Fallback if DB contains raw string not formatted as JSON
            return value

from .enums import AttendanceStatus

if TYPE_CHECKING:
    from appserver.apps.account.models import User


class SimRegist(SQLModel, table=True):
    """
    시뮬레이터 등록 테이블 (기존 DB 테이블 매핑)
    """
    __tablename__ = "simRegist"
    
    id: int = Field(default=None, primary_key=True)
    comCode: str | None = Field(default=None, max_length=50, description="기관 코드")
    buseoCode: str | None = Field(default=None, max_length=50, description="부서 코드")
    sim_category: str | None = Field(default=None, max_length=50, description="시뮬레이터 분류")
    sim_format: str | None = Field(default=None, max_length=100, description="시뮬레이터 형식")
    sim_class: str | None = Field(default=None, max_length=50, description="시뮬레이터 등급")
    sim_grade: str | None = Field(default=None, max_length=50, description="시뮬레이터 급수")
    intro_date: str | None = Field(default=None, max_length=20, description="도입일")
    cert_date: str | None = Field(default=None, max_length=20, description="인증일")
    user_id: str | None = Field(default=None, max_length=50, description="담당자 ID")
    reg_date: datetime | None = Field(default=None, description="등록일")
    sim_status: str | None = Field(default="운용", max_length=20, description="상태")
    
    # Relationship to Calendar
    calendar: Optional["Calendar"] = Relationship(
        back_populates="simulator",
        sa_relationship_kwargs={"uselist": False, "lazy": "joined"},
    )


class Calendar(SQLModel, table=True):
    __tablename__ = "calendars"

    id: int = Field(default=None, primary_key=True)
    topics: list[str] = Field(
        sa_column=Column(JSONText),
        description="게스트와 나눌 주제들"
    )
    description: str = Field(sa_type=Text, description="게스트에게 보여줄 설명")
    
    # Google Calendar 동기화는 현재 미사용
    google_calendar_id: str | None = Field(
        default=None,
        max_length=1024,
        nullable=True,
        description="Google Calendar ID (현재 미사용)"
    )

    # aqupMember 테이블과의 FK 호환성 문제(3780)로 인해 DB 제약조건 제거.
    # 데이터 무결성은 애플리케이션 로직(endpoints.py)에서 검증함. 
    host_id: str = Field(max_length=20, unique=False)  # Changed unique to False for sim-based calendars
    host: "User" = Relationship(
        back_populates="calendar",
        sa_relationship_kwargs={
            "uselist": False, 
            "single_parent": True, 
            "lazy": "joined",
            "primaryjoin": "Calendar.host_id==User.username",
            "foreign_keys": "[Calendar.host_id]"
        },
    )
    
    # Simulator reference (optional, null for legacy host-only calendars)
    sim_id: int | None = Field(default=None, foreign_key="simRegist.id", nullable=True)
    simulator: Optional["SimRegist"] = Relationship(
        back_populates="calendar",
        sa_relationship_kwargs={"uselist": False, "lazy": "joined"},
    )

    time_slots: list["TimeSlot"] = Relationship(
        back_populates="calendar",
        sa_relationship_kwargs={"lazy": "noload"},
    )

    created_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={
            "server_default": func.now(),
        },
    )
    updated_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={
            "server_default": func.now(),
            "onupdate": lambda: datetime.now(timezone.utc),
        },
    )

    def __str__(self):
        return f"{self.host} 캘린더"


class TimeSlot(SQLModel, table=True):
    __tablename__ = "time_slots"

    id: int = Field(default=None, primary_key=True)
    start_time: time
    end_time: time
    weekdays: list[int] = Field(
        sa_column=Column(JSONText),
        description="예약 가능한 요일들"
    )

    calendar_id: int = Field(foreign_key="calendars.id")
    calendar: Calendar = Relationship(
        back_populates="time_slots",
        sa_relationship_kwargs={"lazy": "joined"},
    )

    bookings: list["Booking"] = Relationship(
        back_populates="time_slot",
        sa_relationship_kwargs={"lazy": "noload"},
    )

    created_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={
            "server_default": func.now(),
        },
    )
    updated_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={
            "server_default": func.now(),
            "onupdate": lambda: datetime.now(timezone.utc),
        },
    )

    def __str__(self):
        return f"{self.calendar}. {self.start_time} - {self.end_time} {self.weekdays}"



class Booking(SQLModel, table=True):
    __tablename__ = "bookings"

    id: int = Field(default=None, primary_key=True)
    when: date
    topic: str
    description: str = Field(sa_type=Text, description="예약 설명")
    # 참석 상태 종류
    attendance_status: AttendanceStatus = Field(
        default=AttendanceStatus.SCHEDULED,
        description="참석 상태",
    )

    sim_id: int | None = Field(default=None, description="시뮬레이터 ID")

    time_slot_id: int = Field(foreign_key="time_slots.id")
    time_slot: TimeSlot = Relationship(
        back_populates="bookings",
        sa_relationship_kwargs={"lazy": "joined"},
    )

    guest_id: str = Field(max_length=20)
    guest: "User" = Relationship(
        back_populates="bookings",
        sa_relationship_kwargs={
            "lazy": "joined",
            "primaryjoin": "Booking.guest_id==User.username",
            "foreign_keys": "[Booking.guest_id]"
        },
    )

    files: list["BookingFile"] = Relationship(
        back_populates="booking",
        sa_relationship_kwargs={"lazy": "joined"},
    )

    google_event_id: str | None = Field(
        max_length=64,
        default=None,
        nullable=True,
        description="Google Calendar Event ID",
        sa_type=String(64),
    )

    created_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={
            "server_default": func.now(),
        },
    )
    updated_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={
            "server_default": func.now(),
            "onupdate": lambda: datetime.now(timezone.utc),
        },
    )

    def __str__(self):
        return f"{self.when} {self.time_slot.start_time} - {self.time_slot.end_time}"

    @computed_field
    @property
    def host(self) -> "User":
        return self.time_slot.calendar.host


class BookingFile(SQLModel, table=True):
    __tablename__ = "booking_files"

    id: int = Field(default=None, primary_key=True)
    booking_id: int = Field(foreign_key="bookings.id")
    booking: Booking = Relationship(
        back_populates="files",
        sa_relationship_kwargs={"lazy": "noload"},
    )
    file: StorageFile = Field(
        exclude=True,
        sa_column=Column(
            FileType(storage=FileSystemStorage(path="uploads/bookings"), length=255),
            nullable=False,
        ),
    )

    model_config = SQLModelConfig(
        arbitrary_types_allowed=True,
    )

    def __str__(self):
        return self.file.name


class CalendlyBooking(SQLModel, table=True):
    __tablename__ = "calendly_bookings"

    id: int = Field(default=None, primary_key=True)
    
    calendly_event_id: str = Field(index=True, unique=True, description="Calendly Event URI/UUID")
    aircraft_model: str = Field(max_length=50, description="기종")
    
    start_time: AwareDatetime = Field(sa_type=UtcDateTime)
    end_time: AwareDatetime = Field(sa_type=UtcDateTime)
    
    status: str = Field(default="confirmed", max_length=20, description="예약 상태")
    
    guest_email: str = Field(max_length=128)
    guest_name: str = Field(max_length=128)
    
    created_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={"server_default": func.now()},
    )
    
    updated_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={
            "server_default": func.now(),
            "onupdate": lambda: datetime.now(timezone.utc),
        },
    )
