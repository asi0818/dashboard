"""
ATC Phraseology Database Models

SQLModel table definitions for ATC phraseology management.
Follows the same patterns as calendar/models.py
"""
from typing import TYPE_CHECKING, Optional
from datetime import datetime, timezone
import json

from pydantic import AwareDatetime
from sqlalchemy_utc import UtcDateTime
from sqlmodel import SQLModel, Field, Relationship, Text, func, Column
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
        return json.dumps(value, ensure_ascii=False)

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        try:
            return json.loads(value)
        except (ValueError, TypeError):
            return value


class ATCFacility(SQLModel, table=True):
    """
    ATC 시설 유형 (Tower, Ground, Approach 등)
    """
    __tablename__ = "atc_facilities"

    id: int = Field(default=None, primary_key=True)
    code: str = Field(max_length=20, unique=True, description="시설 코드 (TWR, GND, APP)")
    name: str = Field(max_length=100, description="시설 이름 (영어)")
    name_ko: str = Field(max_length=100, description="시설 이름 (한국어)")
    description: str | None = Field(default=None, sa_type=Text, description="시설 설명")
    display_order: int = Field(default=0, description="표시 순서")
    is_active: bool = Field(default=True, description="활성 상태")

    # Relationships
    categories: list["ATCCategory"] = Relationship(
        back_populates="facility",
        sa_relationship_kwargs={"lazy": "noload", "cascade": "all, delete-orphan"}
    )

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

    def __str__(self):
        return f"{self.code} - {self.name}"


class ATCCategory(SQLModel, table=True):
    """
    ATC 문구 카테고리 (시설 내 분류)
    """
    __tablename__ = "atc_categories"

    id: int = Field(default=None, primary_key=True)
    facility_id: int = Field(foreign_key="atc_facilities.id")
    code: str = Field(max_length=50, description="카테고리 코드")
    name: str = Field(max_length=100, description="카테고리 이름 (영어)")
    name_ko: str = Field(max_length=100, description="카테고리 이름 (한국어)")
    description: str | None = Field(default=None, sa_type=Text, description="카테고리 설명")

    # Flight phase mapping for Gemini context
    flight_phase: str | None = Field(
        default=None,
        max_length=50,
        description="비행 단계 (preflight, taxi, takeoff, climb, cruise, descent, approach, landing, parking)"
    )
    display_order: int = Field(default=0, description="표시 순서")
    is_active: bool = Field(default=True, description="활성 상태")

    # Relationships
    facility: ATCFacility = Relationship(
        back_populates="categories",
        sa_relationship_kwargs={"lazy": "joined"}
    )
    phrases: list["ATCPhrase"] = Relationship(
        back_populates="category",
        sa_relationship_kwargs={"lazy": "noload", "cascade": "all, delete-orphan"}
    )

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

    def __str__(self):
        return f"{self.facility.code}/{self.code} - {self.name}"


class ATCPhrase(SQLModel, table=True):
    """
    ATC 문구 개별 항목
    """
    __tablename__ = "atc_phrases"

    id: int = Field(default=None, primary_key=True)
    category_id: int = Field(foreign_key="atc_categories.id")

    # Role: ATC or Pilot
    role: str = Field(max_length=20, description="발화자 역할 (atc, pilot)")

    # Phrase content
    phrase: str = Field(sa_type=Text, description="영어 문구")
    phrase_ko: str | None = Field(default=None, sa_type=Text, description="한국어 번역")
    meaning: str | None = Field(default=None, sa_type=Text, description="문구 의미 설명 (영어)")
    meaning_ko: str | None = Field(default=None, sa_type=Text, description="의미 설명 (한국어)")

    # Readback requirements
    readback_required: bool = Field(default=False, description="복창 필수 여부")
    pilot_readback_template: str | None = Field(
        default=None,
        sa_type=Text,
        description="조종사 복창 템플릿"
    )

    # Searchable tags (JSON array)
    tags: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSONText),
        description="검색용 태그"
    )

    # Context conditions for Gemini matching (JSON)
    context_conditions: dict | None = Field(
        default=None,
        sa_column=Column(JSONText),
        description="컨텍스트 조건 (Gemini 매칭용)"
    )

    # Standard compliance
    icao_standard: bool = Field(default=True, description="ICAO 표준 여부")
    faa_standard: bool = Field(default=True, description="FAA 표준 여부")

    # Priority and ordering
    priority: int = Field(default=0, description="우선순위 (높을수록 중요)")
    display_order: int = Field(default=0, description="표시 순서")
    is_active: bool = Field(default=True, description="활성 상태")

    # Source tracking
    source_document: str | None = Field(default=None, max_length=255, description="출처 문서")

    # Relationships
    category: ATCCategory = Relationship(
        back_populates="phrases",
        sa_relationship_kwargs={"lazy": "joined"}
    )
    contexts: list["ATCPhraseContext"] = Relationship(
        back_populates="phrase",
        sa_relationship_kwargs={"lazy": "noload", "cascade": "all, delete-orphan"}
    )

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

    def __str__(self):
        return f"[{self.role}] {self.phrase[:50]}..."


class ATCPhraseContext(SQLModel, table=True):
    """
    ATC 문구 컨텍스트 조건 (Gemini 매칭용)
    """
    __tablename__ = "atc_phrase_contexts"

    id: int = Field(default=None, primary_key=True)
    phrase_id: int = Field(foreign_key="atc_phrases.id")

    # Flight conditions
    altitude_min: int | None = Field(default=None, description="최소 고도 (ft)")
    altitude_max: int | None = Field(default=None, description="최대 고도 (ft)")
    speed_min: int | None = Field(default=None, description="최소 속도 (kts)")
    speed_max: int | None = Field(default=None, description="최대 속도 (kts)")

    # Position context
    position_type: str | None = Field(
        default=None,
        max_length=50,
        description="위치 유형 (runway, taxiway, holding_point, final, base, downwind 등)"
    )
    distance_from_airport: str | None = Field(
        default=None,
        max_length=50,
        description="공항으로부터 거리 범위 (예: '0-5nm', '5-20nm')"
    )

    # Weather conditions (JSON array)
    weather_conditions: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSONText),
        description="기상 조건 (VMC, IMC 등)"
    )

    # Situation type
    situation_type: str | None = Field(
        default=None,
        max_length=100,
        description="상황 유형 (normal, emergency, go_around, hold 등)"
    )

    # Priority weight for matching
    match_weight: float = Field(default=1.0, description="매칭 가중치")

    # Relationship
    phrase: ATCPhrase = Relationship(
        back_populates="contexts",
        sa_relationship_kwargs={"lazy": "joined"}
    )

    created_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={"server_default": func.now()},
    )

    def __str__(self):
        conditions = []
        if self.altitude_min or self.altitude_max:
            conditions.append(f"ALT:{self.altitude_min}-{self.altitude_max}")
        if self.position_type:
            conditions.append(f"POS:{self.position_type}")
        if self.situation_type:
            conditions.append(f"SIT:{self.situation_type}")
        return f"Context({', '.join(conditions)})"


class ATCPhraseSelection(SQLModel, table=True):
    """
    교관의 ATC 문구 선택 기록
    """
    __tablename__ = "atc_phrase_selections"

    id: int = Field(default=None, primary_key=True)
    instructor_id: str = Field(max_length=20, description="교관 ID")
    phrase_id: int = Field(foreign_key="atc_phrases.id")

    # Selection context
    training_session_id: str | None = Field(
        default=None,
        max_length=100,
        description="훈련 세션 ID"
    )
    notes: str | None = Field(default=None, sa_type=Text, description="메모")

    # Relationship
    phrase: ATCPhrase = Relationship(
        sa_relationship_kwargs={"lazy": "joined"}
    )

    created_at: AwareDatetime = Field(
        default=None,
        nullable=False,
        sa_type=UtcDateTime,
        sa_column_kwargs={"server_default": func.now()},
    )

    def __str__(self):
        return f"Selection by {self.instructor_id}: {self.phrase_id}"
