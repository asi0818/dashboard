"""
ATC Phraseology Pydantic Schemas

Input/output validation schemas for API endpoints.
"""
from pydantic import AwareDatetime, Field, field_validator
from sqlmodel import SQLModel


# ========== Facility Schemas ==========

class FacilityBase(SQLModel):
    code: str = Field(min_length=2, max_length=20, description="시설 코드")
    name: str = Field(min_length=1, max_length=100, description="시설 이름 (영어)")
    name_ko: str = Field(min_length=1, max_length=100, description="시설 이름 (한국어)")
    description: str | None = Field(default=None, description="시설 설명")
    display_order: int = Field(default=0, description="표시 순서")
    is_active: bool = Field(default=True, description="활성 상태")


class FacilityCreateIn(FacilityBase):
    pass


class FacilityUpdateIn(SQLModel):
    code: str | None = Field(default=None, min_length=2, max_length=20)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    name_ko: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    display_order: int | None = None
    is_active: bool | None = None


class FacilityOut(FacilityBase):
    id: int
    created_at: AwareDatetime
    updated_at: AwareDatetime


class CategoryOutBrief(SQLModel):
    """Category output without facility (to avoid circular reference)"""
    id: int
    code: str
    name: str
    name_ko: str
    flight_phase: str | None
    display_order: int
    is_active: bool


class FacilityDetailOut(FacilityOut):
    categories: list[CategoryOutBrief] = []


# ========== Category Schemas ==========

class CategoryBase(SQLModel):
    facility_id: int = Field(description="시설 ID")
    code: str = Field(min_length=1, max_length=50, description="카테고리 코드")
    name: str = Field(min_length=1, max_length=100, description="카테고리 이름 (영어)")
    name_ko: str = Field(min_length=1, max_length=100, description="카테고리 이름 (한국어)")
    description: str | None = Field(default=None, description="카테고리 설명")
    flight_phase: str | None = Field(default=None, max_length=50, description="비행 단계")
    display_order: int = Field(default=0, description="표시 순서")
    is_active: bool = Field(default=True, description="활성 상태")

    @field_validator("flight_phase")
    @classmethod
    def validate_flight_phase(cls, v: str | None) -> str | None:
        if v is None:
            return None
        valid_phases = [
            "preflight", "taxi", "takeoff", "climb", "cruise",
            "descent", "approach", "landing", "parking"
        ]
        if v.lower() not in valid_phases:
            raise ValueError(f"유효하지 않은 비행 단계입니다. 가능한 값: {', '.join(valid_phases)}")
        return v.lower()


class CategoryCreateIn(CategoryBase):
    pass


class CategoryUpdateIn(SQLModel):
    facility_id: int | None = None
    code: str | None = Field(default=None, min_length=1, max_length=50)
    name: str | None = Field(default=None, min_length=1, max_length=100)
    name_ko: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None
    flight_phase: str | None = None
    display_order: int | None = None
    is_active: bool | None = None


class CategoryOut(CategoryBase):
    id: int
    created_at: AwareDatetime
    updated_at: AwareDatetime


class FacilityOutBrief(SQLModel):
    """Facility output without categories (to avoid circular reference)"""
    id: int
    code: str
    name: str
    name_ko: str


class CategoryDetailOut(CategoryOut):
    facility: FacilityOutBrief


# ========== Phrase Schemas ==========

class PhraseBase(SQLModel):
    category_id: int = Field(description="카테고리 ID")
    role: str = Field(max_length=20, description="발화자 역할 (atc, pilot)")
    phrase: str = Field(min_length=1, description="영어 문구")
    phrase_ko: str | None = Field(default=None, description="한국어 번역")
    meaning: str | None = Field(default=None, description="문구 의미 설명")
    meaning_ko: str | None = Field(default=None, description="의미 설명 (한국어)")
    readback_required: bool = Field(default=False, description="복창 필수 여부")
    pilot_readback_template: str | None = Field(default=None, description="조종사 복창 템플릿")
    tags: list[str] = Field(default_factory=list, description="검색용 태그")
    context_conditions: dict | None = Field(default=None, description="컨텍스트 조건")
    icao_standard: bool = Field(default=True, description="ICAO 표준 여부")
    faa_standard: bool = Field(default=True, description="FAA 표준 여부")
    priority: int = Field(default=0, description="우선순위")
    display_order: int = Field(default=0, description="표시 순서")
    is_active: bool = Field(default=True, description="활성 상태")
    source_document: str | None = Field(default=None, max_length=255, description="출처 문서")

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        valid_roles = ["atc", "pilot", "atc_clearance", "atc_instruction", "atc_information",
                       "pilot_request", "pilot_report"]
        # Allow role to start with valid prefixes
        if v.lower() not in valid_roles and not any(v.lower().startswith(r) for r in ["atc", "pilot"]):
            raise ValueError(f"유효하지 않은 역할입니다. 'atc' 또는 'pilot'로 시작해야 합니다.")
        return v.lower()


class PhraseCreateIn(PhraseBase):
    pass


class PhraseUpdateIn(SQLModel):
    category_id: int | None = None
    role: str | None = None
    phrase: str | None = None
    phrase_ko: str | None = None
    meaning: str | None = None
    meaning_ko: str | None = None
    readback_required: bool | None = None
    pilot_readback_template: str | None = None
    tags: list[str] | None = None
    context_conditions: dict | None = None
    icao_standard: bool | None = None
    faa_standard: bool | None = None
    priority: int | None = None
    display_order: int | None = None
    is_active: bool | None = None
    source_document: str | None = None


class PhraseOut(SQLModel):
    id: int
    category_id: int
    role: str
    phrase: str
    phrase_ko: str | None
    meaning: str | None
    meaning_ko: str | None
    readback_required: bool
    pilot_readback_template: str | None
    tags: list[str]
    context_conditions: dict | None
    icao_standard: bool
    faa_standard: bool
    priority: int
    display_order: int
    is_active: bool
    source_document: str | None
    created_at: AwareDatetime
    updated_at: AwareDatetime


class PhraseDetailOut(PhraseOut):
    category: CategoryDetailOut
    contexts: list["PhraseContextOut"] = []


class PaginatedPhraseOut(SQLModel):
    phrases: list[PhraseOut]
    total_count: int
    page: int
    page_size: int


# ========== Context Schemas ==========

class PhraseContextBase(SQLModel):
    altitude_min: int | None = Field(default=None, description="최소 고도 (ft)")
    altitude_max: int | None = Field(default=None, description="최대 고도 (ft)")
    speed_min: int | None = Field(default=None, description="최소 속도 (kts)")
    speed_max: int | None = Field(default=None, description="최대 속도 (kts)")
    position_type: str | None = Field(default=None, max_length=50, description="위치 유형")
    distance_from_airport: str | None = Field(default=None, max_length=50, description="공항으로부터 거리")
    weather_conditions: list[str] = Field(default_factory=list, description="기상 조건")
    situation_type: str | None = Field(default=None, max_length=100, description="상황 유형")
    match_weight: float = Field(default=1.0, ge=0.0, le=10.0, description="매칭 가중치")


class PhraseContextCreateIn(PhraseContextBase):
    pass


class PhraseContextOut(PhraseContextBase):
    id: int
    phrase_id: int
    created_at: AwareDatetime


class PhraseContextDetailOut(PhraseContextOut):
    phrase: PhraseOut


# ========== Selection Schemas ==========

class SelectionCreateIn(SQLModel):
    phrase_id: int = Field(description="문구 ID")
    training_session_id: str | None = Field(default=None, max_length=100, description="훈련 세션 ID")
    notes: str | None = Field(default=None, description="메모")


class SelectionOut(SQLModel):
    id: int
    instructor_id: str
    phrase_id: int
    training_session_id: str | None
    notes: str | None
    created_at: AwareDatetime


class SelectionDetailOut(SelectionOut):
    phrase: PhraseOut


# ========== Gemini Context Schemas ==========

class GeminiContextRequest(SQLModel):
    """Gemini 컨텍스트 요청"""
    flight_phase: str = Field(description="비행 단계")
    facility_code: str | None = Field(default=None, description="시설 코드")
    altitude: int | None = Field(default=None, description="현재 고도 (ft)")
    speed: int | None = Field(default=None, description="현재 속도 (kts)")
    position_type: str | None = Field(default=None, description="위치 유형")
    situation_type: str | None = Field(default=None, description="상황 유형")
    limit: int = Field(default=20, ge=1, le=50, description="최대 반환 개수")


class GeminiPhraseItem(SQLModel):
    """Gemini 응답용 문구 항목"""
    role: str
    phrase: str
    phrase_ko: str | None
    meaning: str | None
    readback_required: bool
    pilot_readback_template: str | None
    tags: list[str]
    relevance_score: float


class GeminiContextResponse(SQLModel):
    """Gemini 컨텍스트 응답"""
    flight_phase: str
    facility: str | None
    altitude_context: str | None
    speed_context: str | None
    phrases: list[GeminiPhraseItem]
    usage_guidelines: str
    formatted_prompt: str  # Gemini 프롬프트용 포맷팅된 텍스트
