"""
ATC Phraseology API Endpoints

CRUD operations for ATC phraseology management.
"""
from typing import Annotated
from fastapi import APIRouter, status, Query
from sqlmodel import select, func, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.exc import IntegrityError

from appserver.apps.account.deps import CurrentUserDep
from appserver.db import DbSessionDep

from .models import ATCFacility, ATCCategory, ATCPhrase, ATCPhraseContext, ATCPhraseSelection
from .schemas import (
    FacilityCreateIn, FacilityUpdateIn, FacilityOut, FacilityDetailOut,
    CategoryCreateIn, CategoryUpdateIn, CategoryOut, CategoryDetailOut,
    PhraseCreateIn, PhraseUpdateIn, PhraseOut, PhraseDetailOut, PaginatedPhraseOut,
    PhraseContextCreateIn, PhraseContextOut,
    SelectionCreateIn, SelectionOut, SelectionDetailOut,
    GeminiContextResponse,
)
from .exceptions import (
    FacilityNotFoundError, FacilityCodeExistsError,
    CategoryNotFoundError, PhraseNotFoundError,
    PhraseContextNotFoundError, SelectionNotFoundError,
    InstructorPermissionError,
)
from .gemini_context import ATCPhraseologyContextBuilder


router = APIRouter(prefix="/atc", tags=["ATC Phraseology"])


# ========== Facility Endpoints ==========

@router.get("/facilities", status_code=status.HTTP_200_OK)
async def list_facilities(
    session: DbSessionDep,
    include_inactive: bool = Query(False, description="비활성 시설 포함 여부"),
) -> list[FacilityOut]:
    """ATC 시설 목록 조회"""
    stmt = select(ATCFacility).order_by(ATCFacility.display_order, ATCFacility.id)
    if not include_inactive:
        stmt = stmt.where(ATCFacility.is_active == True)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/facilities/{facility_id}", status_code=status.HTTP_200_OK)
async def get_facility(
    facility_id: int,
    session: DbSessionDep,
) -> FacilityDetailOut:
    """ATC 시설 상세 조회 (카테고리 포함)"""
    stmt = (
        select(ATCFacility)
        .options(selectinload(ATCFacility.categories))
        .where(ATCFacility.id == facility_id)
    )
    result = await session.execute(stmt)
    facility = result.scalar_one_or_none()
    if not facility:
        raise FacilityNotFoundError()
    return facility


@router.get("/facilities/{facility_id}/categories", status_code=status.HTTP_200_OK)
async def list_facility_categories(
    facility_id: int,
    session: DbSessionDep,
    flight_phase: str | None = Query(None, description="비행 단계 필터"),
) -> list[CategoryOut]:
    """시설의 카테고리 목록 조회"""
    # Check facility exists
    facility = await session.get(ATCFacility, facility_id)
    if not facility:
        raise FacilityNotFoundError()

    stmt = (
        select(ATCCategory)
        .where(ATCCategory.facility_id == facility_id)
        .where(ATCCategory.is_active == True)
        .order_by(ATCCategory.display_order, ATCCategory.id)
    )
    if flight_phase:
        stmt = stmt.where(ATCCategory.flight_phase == flight_phase.lower())
    result = await session.execute(stmt)
    return result.scalars().all()


@router.post("/facilities", status_code=status.HTTP_201_CREATED)
async def create_facility(
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: FacilityCreateIn,
) -> FacilityOut:
    """ATC 시설 생성 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    facility = ATCFacility(**payload.model_dump())
    session.add(facility)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise FacilityCodeExistsError(payload.code)
    await session.refresh(facility)
    return facility


@router.patch("/facilities/{facility_id}", status_code=status.HTTP_200_OK)
async def update_facility(
    facility_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: FacilityUpdateIn,
) -> FacilityOut:
    """ATC 시설 수정 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    facility = await session.get(ATCFacility, facility_id)
    if not facility:
        raise FacilityNotFoundError()

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(facility, key, value)

    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise FacilityCodeExistsError(payload.code)
    await session.refresh(facility)
    return facility


@router.delete("/facilities/{facility_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_facility(
    facility_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> None:
    """ATC 시설 삭제 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    facility = await session.get(ATCFacility, facility_id)
    if not facility:
        raise FacilityNotFoundError()

    await session.delete(facility)
    await session.commit()


# ========== Category Endpoints ==========

@router.get("/categories", status_code=status.HTTP_200_OK)
async def list_categories(
    session: DbSessionDep,
    facility_id: int | None = Query(None, description="시설 ID 필터"),
    flight_phase: str | None = Query(None, description="비행 단계 필터"),
) -> list[CategoryDetailOut]:
    """ATC 카테고리 목록 조회"""
    stmt = (
        select(ATCCategory)
        .options(selectinload(ATCCategory.facility))
        .where(ATCCategory.is_active == True)
        .order_by(ATCCategory.display_order, ATCCategory.id)
    )
    if facility_id:
        stmt = stmt.where(ATCCategory.facility_id == facility_id)
    if flight_phase:
        stmt = stmt.where(ATCCategory.flight_phase == flight_phase.lower())
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/categories/{category_id}", status_code=status.HTTP_200_OK)
async def get_category(
    category_id: int,
    session: DbSessionDep,
) -> CategoryDetailOut:
    """ATC 카테고리 상세 조회"""
    stmt = (
        select(ATCCategory)
        .options(selectinload(ATCCategory.facility))
        .where(ATCCategory.id == category_id)
    )
    result = await session.execute(stmt)
    category = result.scalar_one_or_none()
    if not category:
        raise CategoryNotFoundError()
    return category


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_category(
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: CategoryCreateIn,
) -> CategoryOut:
    """ATC 카테고리 생성 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    # Check facility exists
    facility = await session.get(ATCFacility, payload.facility_id)
    if not facility:
        raise FacilityNotFoundError()

    category = ATCCategory(**payload.model_dump())
    session.add(category)
    await session.commit()
    await session.refresh(category)
    return category


@router.patch("/categories/{category_id}", status_code=status.HTTP_200_OK)
async def update_category(
    category_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: CategoryUpdateIn,
) -> CategoryOut:
    """ATC 카테고리 수정 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    category = await session.get(ATCCategory, category_id)
    if not category:
        raise CategoryNotFoundError()

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(category, key, value)

    await session.commit()
    await session.refresh(category)
    return category


@router.delete("/categories/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_category(
    category_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> None:
    """ATC 카테고리 삭제 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    category = await session.get(ATCCategory, category_id)
    if not category:
        raise CategoryNotFoundError()

    await session.delete(category)
    await session.commit()


# ========== Phrase Endpoints ==========

@router.get("/phrases", status_code=status.HTTP_200_OK)
async def list_phrases(
    session: DbSessionDep,
    facility_id: int | None = Query(None, description="시설 ID 필터"),
    category_id: int | None = Query(None, description="카테고리 ID 필터"),
    role: str | None = Query(None, description="역할 필터 (atc, pilot)"),
    flight_phase: str | None = Query(None, description="비행 단계 필터"),
    tags: list[str] | None = Query(None, description="태그 필터"),
    search: str | None = Query(None, description="검색어 (문구, 의미)"),
    page: int = Query(1, ge=1, description="페이지 번호"),
    page_size: int = Query(20, ge=1, le=100, description="페이지 크기"),
) -> PaginatedPhraseOut:
    """ATC 문구 검색/목록 조회"""
    # Base query
    stmt = (
        select(ATCPhrase)
        .join(ATCCategory)
        .join(ATCFacility)
        .where(ATCPhrase.is_active == True)
    )

    # Apply filters
    if facility_id:
        stmt = stmt.where(ATCFacility.id == facility_id)
    if category_id:
        stmt = stmt.where(ATCPhrase.category_id == category_id)
    if role:
        stmt = stmt.where(ATCPhrase.role.startswith(role.lower()))
    if flight_phase:
        stmt = stmt.where(ATCCategory.flight_phase == flight_phase.lower())
    if search:
        search_term = f"%{search}%"
        stmt = stmt.where(
            or_(
                ATCPhrase.phrase.ilike(search_term),
                ATCPhrase.phrase_ko.ilike(search_term),
                ATCPhrase.meaning.ilike(search_term),
                ATCPhrase.meaning_ko.ilike(search_term),
            )
        )

    # Count total
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total_result = await session.execute(count_stmt)
    total_count = total_result.scalar()

    # Paginate
    stmt = (
        stmt
        .order_by(ATCPhrase.priority.desc(), ATCPhrase.display_order, ATCPhrase.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await session.execute(stmt)
    phrases = result.scalars().all()

    return PaginatedPhraseOut(
        phrases=phrases,
        total_count=total_count,
        page=page,
        page_size=page_size,
    )


@router.get("/phrases/context", status_code=status.HTTP_200_OK)
async def get_phrases_by_context(
    session: DbSessionDep,
    flight_phase: str = Query(..., description="비행 단계"),
    facility_code: str | None = Query(None, description="시설 코드"),
    altitude: int | None = Query(None, description="현재 고도 (ft)"),
    speed: int | None = Query(None, description="현재 속도 (kts)"),
    position_type: str | None = Query(None, description="위치 유형"),
    situation_type: str | None = Query(None, description="상황 유형"),
    limit: int = Query(20, ge=1, le=50, description="최대 반환 개수"),
) -> GeminiContextResponse:
    """컨텍스트 기반 문구 조회 (Gemini 용)"""
    builder = ATCPhraseologyContextBuilder(session)
    context = await builder.build_context(
        flight_phase=flight_phase,
        facility_code=facility_code,
        altitude=altitude,
        speed=speed,
        position_type=position_type,
        situation_type=situation_type,
        limit=limit,
    )
    formatted_prompt = builder.format_for_gemini_prompt(context)
    return GeminiContextResponse(
        **context,
        formatted_prompt=formatted_prompt,
    )


@router.get("/phrases/{phrase_id}", status_code=status.HTTP_200_OK)
async def get_phrase(
    phrase_id: int,
    session: DbSessionDep,
) -> PhraseDetailOut:
    """ATC 문구 상세 조회"""
    stmt = (
        select(ATCPhrase)
        .options(
            selectinload(ATCPhrase.category).selectinload(ATCCategory.facility),
            selectinload(ATCPhrase.contexts),
        )
        .where(ATCPhrase.id == phrase_id)
    )
    result = await session.execute(stmt)
    phrase = result.scalar_one_or_none()
    if not phrase:
        raise PhraseNotFoundError()
    return phrase


@router.post("/phrases", status_code=status.HTTP_201_CREATED)
async def create_phrase(
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: PhraseCreateIn,
) -> PhraseOut:
    """ATC 문구 생성 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    # Check category exists
    category = await session.get(ATCCategory, payload.category_id)
    if not category:
        raise CategoryNotFoundError()

    phrase = ATCPhrase(**payload.model_dump())
    session.add(phrase)
    await session.commit()
    await session.refresh(phrase)
    return phrase


@router.patch("/phrases/{phrase_id}", status_code=status.HTTP_200_OK)
async def update_phrase(
    phrase_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: PhraseUpdateIn,
) -> PhraseOut:
    """ATC 문구 수정 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    phrase = await session.get(ATCPhrase, phrase_id)
    if not phrase:
        raise PhraseNotFoundError()

    update_data = payload.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(phrase, key, value)

    await session.commit()
    await session.refresh(phrase)
    return phrase


@router.delete("/phrases/{phrase_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_phrase(
    phrase_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> None:
    """ATC 문구 삭제 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    phrase = await session.get(ATCPhrase, phrase_id)
    if not phrase:
        raise PhraseNotFoundError()

    await session.delete(phrase)
    await session.commit()


# ========== Context Endpoints ==========

@router.post("/phrases/{phrase_id}/contexts", status_code=status.HTTP_201_CREATED)
async def add_phrase_context(
    phrase_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: PhraseContextCreateIn,
) -> PhraseContextOut:
    """문구에 컨텍스트 조건 추가 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    # Check phrase exists
    phrase = await session.get(ATCPhrase, phrase_id)
    if not phrase:
        raise PhraseNotFoundError()

    context = ATCPhraseContext(phrase_id=phrase_id, **payload.model_dump())
    session.add(context)
    await session.commit()
    await session.refresh(context)
    return context


@router.delete("/contexts/{context_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_phrase_context(
    context_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> None:
    """문구 컨텍스트 삭제 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    context = await session.get(ATCPhraseContext, context_id)
    if not context:
        raise PhraseContextNotFoundError()

    await session.delete(context)
    await session.commit()


# ========== Selection Endpoints ==========

@router.post("/selections", status_code=status.HTTP_201_CREATED)
async def create_selection(
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: SelectionCreateIn,
) -> SelectionOut:
    """문구 선택 기록 (교관 전용)"""
    if not user.is_host:
        raise InstructorPermissionError()

    # Check phrase exists
    phrase = await session.get(ATCPhrase, payload.phrase_id)
    if not phrase:
        raise PhraseNotFoundError()

    selection = ATCPhraseSelection(
        instructor_id=user.username,
        **payload.model_dump(),
    )
    session.add(selection)
    await session.commit()
    await session.refresh(selection)
    return selection


@router.get("/selections", status_code=status.HTTP_200_OK)
async def list_my_selections(
    user: CurrentUserDep,
    session: DbSessionDep,
    training_session_id: str | None = Query(None, description="훈련 세션 ID 필터"),
) -> list[SelectionDetailOut]:
    """내 선택 기록 조회"""
    stmt = (
        select(ATCPhraseSelection)
        .options(selectinload(ATCPhraseSelection.phrase))
        .where(ATCPhraseSelection.instructor_id == user.username)
        .order_by(ATCPhraseSelection.created_at.desc())
    )
    if training_session_id:
        stmt = stmt.where(ATCPhraseSelection.training_session_id == training_session_id)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.delete("/selections/{selection_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_selection(
    selection_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
) -> None:
    """선택 기록 삭제"""
    selection = await session.get(ATCPhraseSelection, selection_id)
    if not selection:
        raise SelectionNotFoundError()

    # Only the instructor who created it can delete
    if selection.instructor_id != user.username:
        raise InstructorPermissionError()

    await session.delete(selection)
    await session.commit()
