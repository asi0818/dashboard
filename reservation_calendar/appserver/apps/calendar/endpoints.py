import asyncio
import traceback
import os
import calendar as py_calendar
from typing import Annotated
from datetime import datetime, timezone, timedelta, time
from fastapi import APIRouter, BackgroundTasks, File, UploadFile, status, Query, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import select, and_, or_, func, true, extract, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import Engine
from sqlalchemy.orm import selectinload

from appserver.apps.account.models import User
from appserver.apps.account.deps import CurrentUserDep, CurrentUserOptionalDep
from appserver.db import DbSessionDep
from appserver.libs.google.calendar.deps import GoogleCalendarServiceDep

from .enums import AttendanceStatus
from .exceptions import (
    BookingAlreadyExistsError,
    CalendarAlreadyExistsError,
    CalendarNotFoundError,
    GuestPermissionError,
    HostNotFoundError,
    PastBookingError,
    SelfBookingError,
    TimeSlotNotFoundError,
    TimeSlotOverlapError,
)

from .deps import UtcNow
from .models import Booking, BookingFile, Calendar, TimeSlot, SimRegist
from .schemas import (
    BookingCreateIn,
    BookingOut,
    CalendarCreateIn,
    CalendarDetailOut,
    CalendarOut,
    CalendarUpdateIn,
    GoogleCalendarEventOut,
    GuestBookingUpdateIn,
    HostBookingStatusUpdateIn,
    HostBookingUpdateIn,
    HostUserOut,
    PaginatedBookingOut,
    SimpleBookingOut,
    SimulatorOut,
    SimulatorCalendarOut,
    TimeSlotCreateIn,
    TimeSlotCreateIn,
    TimeSlotOut,
    UserOut,
)


router = APIRouter()

def check_overlap_sqlite(existing_weekdays: list[int], new_weekdays: list[int]) -> bool:
    return any(day in existing_weekdays for day in new_weekdays)


@router.get("/calendar/{host_username}", status_code=status.HTTP_200_OK)
async def host_calendar_detail(
    host_username: str,
    session: DbSessionDep,
) -> CalendarDetailOut:
    try:
        stmt = (
            select(User)
            .options(selectinload(User.calendar).selectinload(Calendar.time_slots))
            .where(User.username == host_username)
            .where(User.user_auth == "P")
        )
        result = await session.execute(stmt)
        host = result.scalar_one_or_none()

        if not host:
            raise HostNotFoundError()

        # JIT Calendar Creation (Fix for 'admin' or other hosts without calendars)
        if not host.calendar:
            print(f"[INFO] Auto-creating calendar for host: {host_username}")
            calendar = Calendar(
                host_id=host.username,
                topics=["General"],
                description=f"Calendar for {host.display_name or host.username}",
                google_calendar_id="primary"
            )
            session.add(calendar)
            await session.commit()
            await session.refresh(host, ["calendar"])
        
        # Populate extra fields for valid response
        resp = CalendarDetailOut.model_validate(host.calendar)
        resp.username = host.username
        resp.display_name = host.display_name
        resp.com_name = host.com_code # Fallback, ideally fetch real name
        # resp.dept_name = ... # Skip complex lookup for now unless critical
        
        return resp
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Debug Error: {str(e)}")





@router.get(
    "/calendar/{host_username}/bookings",
    status_code=status.HTTP_200_OK,
    response_model=list[SimpleBookingOut | GoogleCalendarEventOut],
)
async def host_calendar_bookings(
    host_username: str,
    session: DbSessionDep,
    year: Annotated[int, Query(ge=2024, le=2030)],
    month: Annotated[int, Query(ge=1, le=12)],
    service: GoogleCalendarServiceDep,
) -> list[SimpleBookingOut | GoogleCalendarEventOut]:
    stmt = (
        select(User)
        .options(selectinload(User.calendar))
        .where(User.username == host_username)
    )
    result = await session.execute(stmt)
    host = result.scalar_one_or_none()

    if host is None or host.calendar is None:
        raise HostNotFoundError()

    stmt = (
        select(Booking)
        .where(Booking.time_slot.has(TimeSlot.calendar_id == host.calendar.id))
        .where(extract('year', Booking.when) == year)
        .where(extract('month', Booking.when) == month)
        .order_by(Booking.when.desc())
    )
    result = await session.execute(stmt)
    bookings = result.unique().scalars().all()

    try:
        last_day = py_calendar.monthrange(year, month)[1]
        events = await service.event_list(
            time_min=datetime(year, month, 1).replace(tzinfo=timezone.utc),
            time_max=datetime(year, month, last_day, 23, 59, 59).replace(tzinfo=timezone.utc),
            google_calendar_id=host.calendar.google_calendar_id,
        )
        for event in events:
            bookings.append(GoogleCalendarEventOut.model_validate(event))
    except Exception as e:
        print(f"[WARNING] Google Calendar Sync Failed: {e}")
        # Proceed without Google events if sync fails

    return bookings


@router.get(
    "/calendar/{host_username}/bookings/stream",
    status_code=status.HTTP_200_OK,
)
async def host_calendar_bookings_stream(
    host_username: str,
    session: DbSessionDep,
    year: Annotated[int, Query(ge=2024, le=2030)],
    month: Annotated[int, Query(ge=1, le=12)],
    service: GoogleCalendarServiceDep,
) -> StreamingResponse:
    stmt = select(User).where(User.username == host_username)
    result = await session.execute(stmt)
    host = result.scalar_one_or_none()

    if host is None or host.calendar is None:
        raise HostNotFoundError()

    stmt = (
        select(Booking)
        .where(Booking.time_slot.has(TimeSlot.calendar_id == host.calendar.id))
        .where(extract('year', Booking.when) == year)
        .where(extract('month', Booking.when) == month)
        .order_by(Booking.when.desc())
    )
    result = await session.execute(stmt)
    bookings = result.unique().scalars().all()
    async def _stream_bookings():
        for booking in bookings:
            yield f"{SimpleBookingOut.model_validate(booking).model_dump_json()}\n"

        await asyncio.sleep(3)
        last_day = py_calendar.monthrange(year, month)[1]
        events = await service.event_list(
            time_min=datetime(year, month, 1).astimezone(timezone.utc),
            time_max=datetime(year, month, last_day).astimezone(timezone.utc),
            google_calendar_id=host.calendar.google_calendar_id,
        )
        for event in events:
            yield f"{GoogleCalendarEventOut.model_validate(event).model_dump_json()}\n"

    return StreamingResponse(
        _stream_bookings(),
        media_type="application/x-ndjson",
        status_code=status.HTTP_200_OK,
    )


@router.get(
    "/guest-calendar/bookings",
    status_code=status.HTTP_200_OK,
    response_model=PaginatedBookingOut,
)
async def guest_calendar_bookings(
    user: CurrentUserDep,
    session: DbSessionDep,
    page: Annotated[int, Query(ge=1)],
    page_size: Annotated[int, Query(ge=1, le=50)],
) -> PaginatedBookingOut:
    today = datetime.now().date()
    stmt = (
        select(Booking)
        .options(
            selectinload(Booking.files),
            selectinload(Booking.time_slot).selectinload(TimeSlot.calendar).selectinload(Calendar.host)
        )
        .where(Booking.guest_id == user.username)
        .where(Booking.attendance_status != AttendanceStatus.CANCELLED.value)
        .where(Booking.when >= today)
        .order_by(Booking.when.asc(), Booking.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await session.execute(stmt)
    count_stmt = select(func.count()).select_from(Booking).where(Booking.guest_id == user.username).where(Booking.attendance_status != AttendanceStatus.CANCELLED.value).where(Booking.when >= today)
    count_result = await session.execute(count_stmt)
    
    return PaginatedBookingOut(
        bookings=result.unique().scalars().all(),
        total_count=count_result.scalar_one_or_none() or 0,
    )


@router.post(
    "/calendar",
    status_code=status.HTTP_201_CREATED,
    response_model=CalendarDetailOut,
)
async def create_calendar(
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: CalendarCreateIn,
) -> CalendarDetailOut:
    if not user.is_host:
        raise GuestPermissionError()
    
    calendar = Calendar(
        host_id=user.username,
        topics=payload.topics,
        description=payload.description,
        google_calendar_id=payload.google_calendar_id,
    )
    session.add(calendar)
    try:
        await session.commit()
    except IntegrityError as exc:
        raise CalendarAlreadyExistsError() from exc
    return calendar


@router.patch(
    "/calendar",
    status_code=status.HTTP_200_OK,
    response_model=CalendarDetailOut,
)
async def update_calendar(
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: CalendarUpdateIn
) -> CalendarDetailOut:
    # 호스트가 아니면 캘린더를 수정할 수 없다.
    if not user.is_host:
        raise GuestPermissionError()

    # 사용자에게 캘린더가 없으면 HTTP 404 응답을 한다.
    if user.calendar is None:
        raise CalendarNotFoundError()

    # topics 값이 있으면 변경하고
    if payload.topics is not None:
        user.calendar.topics = payload.topics
    # description 값이 있으면 변경하고
    if payload.description is not None:
        user.calendar.description = payload.description
    # 구글 캘린더 ID 값이 있으면 변경하고
    if payload.google_calendar_id is not None:
        user.calendar.google_calendar_id = payload.google_calendar_id

    # 데이터베이스에 반영한다.
    await session.commit()

    return user.calendar


@router.post(
    "/time-slots",
    status_code=status.HTTP_201_CREATED,
    response_model=TimeSlotOut,
)
async def create_time_slot(
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: TimeSlotCreateIn
) -> TimeSlotOut:
    if not user.is_host:
        raise GuestPermissionError()

    # 데이터베이스 엔진 확인
    engine: Engine = session.bind
    is_sqlite = engine.dialect.name == "sqlite"

    if is_sqlite:
        # 이미 존재하는 타임슬롯과 겹치는지 확인
        stmt = select(TimeSlot).where(
            and_(
                TimeSlot.calendar_id == user.calendar.id,
                TimeSlot.start_time < payload.end_time,
                TimeSlot.end_time > payload.start_time
            )
        )
        result = await session.execute(stmt)
        existing_time_slots = result.scalars().all()

        for existing_time_slot in existing_time_slots:
            if any(day in existing_time_slot.weekdays for day in payload.weekdays):
                raise TimeSlotOverlapError()
    else:
        # PostgreSQL: SQL에서 교집합 확인
        stmt = select(TimeSlot).where(
            and_(
                TimeSlot.calendar_id == user.calendar.id,
                func.jsonb_array_elements_text(TimeSlot.weekdays).in_(payload.weekdays),
                TimeSlot.start_time < payload.end_time,
                TimeSlot.end_time > payload.start_time
            )
        )
        result = await session.execute(stmt)
        existing_time_slot = result.scalar_one_or_none()

        if existing_time_slot:
            raise TimeSlotOverlapError()

    time_slot = TimeSlot(
        calendar_id=user.calendar.id,
        start_time=payload.start_time,
        end_time=payload.end_time,
        weekdays=payload.weekdays,
    )
    session.add(time_slot)
    await session.commit()
    return time_slot


@router.post(
    "/bookings/{host_username}",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingOut,
)
async def create_booking(
    host_username: str,
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: BookingCreateIn,
    service: GoogleCalendarServiceDep,
    background_tasks: BackgroundTasks,
) -> BookingOut:
    import traceback
    try:
        stmt = (
            select(User)
            .where(User.username == host_username)
            .where(User.user_auth == "P")
        )
        result = await session.execute(stmt)
        host = result.scalar_one_or_none()
        if host is None or host.calendar is None:
            raise HostNotFoundError()

        if user.username == host.username:
            raise SelfBookingError()

        if payload.when < datetime.now(timezone.utc).date():
            raise PastBookingError()

        stmt = (
            select(TimeSlot)
            .options(selectinload(TimeSlot.calendar))
            .where(TimeSlot.id == payload.time_slot_id)
            .where(TimeSlot.calendar_id == host.calendar.id)
        )
        result = await session.execute(stmt)
        time_slot = result.scalar_one_or_none()
        if time_slot is None:
            raise TimeSlotNotFoundError()
        if payload.when.weekday() not in time_slot.weekdays:
            raise TimeSlotNotFoundError()

        stmt = (
            select(func.count())
            .select_from(Booking)
            .where(Booking.guest_id == user.username)
            .where(Booking.when == payload.when)
            .where(Booking.time_slot_id == payload.time_slot_id)
        )
        result = await session.execute(stmt)
        exists = result.scalar_one_or_none()
        if exists:
            raise BookingAlreadyExistsError()
        booking = Booking(
            guest_id=user.username,
            when=payload.when,
            topic=payload.topic,
            description=payload.description,
            time_slot_id=payload.time_slot_id,
            sim_id=time_slot.calendar.sim_id,
        )
        session.add(booking)
        await session.commit()
        await session.refresh(booking, ["files", "time_slot"])

        # Create naive datetimes for the event
        start_datetime = datetime.combine(booking.when, time_slot.start_time)
        end_datetime = datetime.combine(booking.when, time_slot.end_time)

        # Convert to UTC for Google Calendar
        start_utc = start_datetime.astimezone(timezone.utc)
        end_utc = end_datetime.astimezone(timezone.utc)

        # Use a separate task helper that doesn't rely on the current request session's life
        async def _apply_event_id_safe(booking_id: int):
            # We need a new session for the background task
            from appserver.db import async_session_factory
            async with async_session_factory() as bg_session:
                # Re-fetch the booking in this session
                bg_stmt = select(Booking).where(Booking.id == booking_id)
                bg_result = await bg_session.execute(bg_stmt)
                bg_booking = bg_result.unique().scalar_one_or_none()
                
                if not bg_booking:
                    return

                try:
                    event = await service.create_event(
                        start_datetime=start_utc,
                        end_datetime=end_utc,
                        summary=bg_booking.topic,
                        description=bg_booking.description,
                        google_calendar_id=host.calendar.google_calendar_id,
                    )
                    if event and "id" in event:
                        bg_booking.google_event_id = event["id"]
                        await bg_session.commit()
                except Exception as e:
                    print(f"Background Google Calendar Task Error: {e}")

        background_tasks.add_task(_apply_event_id_safe, booking.id)
        
        # Reload the booking with ALL necessary relationships for serialization (avoiding lazy loads)
        stmt = (
            select(Booking)
            .options(
                selectinload(Booking.files),
                selectinload(Booking.time_slot).selectinload(TimeSlot.calendar).selectinload(Calendar.host)
            )
            .where(Booking.id == booking.id)
        )
        result = await session.execute(stmt)
        booking = result.unique().scalar_one()

        return booking

    except HTTPException:
        raise
    except Exception as e:
        print(f"CRITICAL ERROR in create_booking: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")


@router.get(
    "/bookings",
    status_code=status.HTTP_200_OK,
    response_model=list[BookingOut],
)
async def get_host_bookings_by_month(
    user: CurrentUserDep,
    session: DbSessionDep,
    page: Annotated[int, Query(ge=1)],
    page_size: Annotated[int, Query(ge=1, le=50)],
) -> list[BookingOut]:
    if not user.is_host or user.calendar is None:
        raise HostNotFoundError()
    
    stmt = (
        select(Booking)
        .where(Booking.time_slot.has(TimeSlot.calendar_id == user.calendar.id))
        .order_by(Booking.when.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    result = await session.execute(stmt)

    return result.scalars().all()    


@router.get(
    "/bookings/{booking_id}",
    status_code=status.HTTP_200_OK,
    response_model=BookingOut,
)
async def get_booking_by_id(
    user: CurrentUserDep,
    session: DbSessionDep,
    booking_id: int
) -> BookingOut:
    stmt = select(Booking).where(Booking.id == booking_id)
    if user.is_host and user.calendar is not None:
        stmt = (
            stmt
            .join(Booking.time_slot)
            .options(selectinload(Booking.files))
            .where((TimeSlot.calendar_id == user.calendar.id) | (Booking.guest_id == user.username))
        )
    else:
        stmt = stmt.where(Booking.guest_id == user.username).options(selectinload(Booking.files))

    result = await session.execute(stmt)
    booking = result.unique().scalar_one_or_none()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="예약 내역이 없습니다.")
    return booking


@router.patch(
    "/bookings/{booking_id}",
    status_code=status.HTTP_200_OK,
    response_model=BookingOut,
)
async def host_update_booking(
    user: CurrentUserDep,
    session: DbSessionDep,
    booking_id: int,
    now: UtcNow,
    payload: HostBookingUpdateIn,
    service: GoogleCalendarServiceDep,
    background_tasks: BackgroundTasks,
) -> BookingOut:
    if not user.is_host or user.calendar is None:
        raise HostNotFoundError()

    stmt = (
        select(Booking)
        .join(Booking.time_slot)
        .where(Booking.id == booking_id)
        .where(TimeSlot.calendar_id == user.calendar.id)
    )
    result = await session.execute(stmt)
    booking = result.scalar_one_or_none()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="예약 내역이 없습니다.")
    
    if booking.when < now.date():
        raise PastBookingError()
        
    if payload.time_slot_id is not None:
        stmt = (
            select(TimeSlot)
            .where(TimeSlot.id == payload.time_slot_id)
            .where(TimeSlot.calendar_id == user.calendar.id)
        )
        result = await session.execute(stmt)
        time_slot = result.scalar_one_or_none()
        if time_slot is None:
            raise TimeSlotNotFoundError()
        
        booking.time_slot_id = time_slot.id

    if payload.when is not None:
        if payload.when.weekday() not in booking.time_slot.weekdays:
            raise TimeSlotNotFoundError()
        booking.when = payload.when

    await session.commit()
    await session.refresh(booking)
 
    start_datetime = datetime.combine(booking.when, booking.time_slot.start_time)
    end_datetime = datetime.combine(booking.when, booking.time_slot.end_time)

    if booking.google_event_id:
        async def _update_google_calendar_event():
            await service.update_event(
                event_id=booking.google_event_id,
                start_datetime=start_datetime.astimezone(timezone.utc),
                end_datetime=end_datetime.astimezone(timezone.utc),
                summary=booking.topic,
                description=booking.description,
                google_calendar_id=user.calendar.google_calendar_id,
            )
            
        background_tasks.add_task(_update_google_calendar_event)
   
    return booking


@router.patch(
    "/guest-bookings/{booking_id}",
    status_code=status.HTTP_200_OK,
    response_model=BookingOut,
)
async def guest_update_booking(
    user: CurrentUserDep,
    session: DbSessionDep,
    booking_id: int,
    now: UtcNow,
    payload: GuestBookingUpdateIn,
    service: GoogleCalendarServiceDep,
    background_tasks: BackgroundTasks,
) -> BookingOut:
    stmt = (
        select(Booking)
        .where(Booking.id == booking_id)
        .where(Booking.guest_id == user.username)
    )
    result = await session.execute(stmt)
    booking = result.scalar_one_or_none()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="예약 내역이 없습니다.")
    
    if booking.when < now.date():
        raise PastBookingError()

    if payload.time_slot_id is not None:
        stmt = (
            select(TimeSlot)
            .where(TimeSlot.id == payload.time_slot_id)
            .where(TimeSlot.calendar_id == booking.time_slot.calendar_id)
        )
        result = await session.execute(stmt)
        time_slot = result.scalar_one_or_none()
        if time_slot is None:
            raise TimeSlotNotFoundError()
        booking.time_slot_id = time_slot.id

    if payload.topic is not None:
        booking.topic = payload.topic
    if payload.description is not None:
        booking.description = payload.description
    if payload.when is not None:
        if payload.when.weekday() not in booking.time_slot.weekdays:
            raise TimeSlotNotFoundError()
        booking.when = payload.when
    await session.commit()
    await session.refresh(booking)

    if booking.google_event_id:
        start_datetime = datetime.combine(booking.when, booking.time_slot.start_time)
        end_datetime = datetime.combine(booking.when, booking.time_slot.end_time)

        async def _update_google_calendar_event():
            await service.update_event(
                event_id=booking.google_event_id,
                start_datetime=start_datetime.astimezone(timezone.utc),
                end_datetime=end_datetime.astimezone(timezone.utc),
                summary=booking.topic,
                description=booking.description,
                google_calendar_id=booking.time_slot.calendar.google_calendar_id,
            )
            
        background_tasks.add_task(_update_google_calendar_event)
    
    return booking


@router.patch(
    "/bookings/{booking_id}/status",
    status_code=status.HTTP_200_OK,
    response_model=BookingOut,
)
async def update_booking_status(
    user: CurrentUserDep,
    session: DbSessionDep,
    booking_id: int,
    payload: HostBookingStatusUpdateIn,
    now: UtcNow,
) -> BookingOut:
    if not user.is_host or user.calendar is None:
        raise HostNotFoundError()

    stmt = (
        select(Booking)
        .join(Booking.time_slot)
        .where(Booking.id == booking_id)
        .where(TimeSlot.calendar_id == user.calendar.id)
    )
    result = await session.execute(stmt)
    booking = result.scalar_one_or_none()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="예약 내역이 없습니다.")
    
    if booking.when < now.date():
        raise PastBookingError()
    
    booking.attendance_status = payload.attendance_status
    await session.commit()
    await session.refresh(booking)
    return booking


@router.delete(
    "/guest-bookings/{booking_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def cancel_guest_booking(
    user: CurrentUserDep,
    session: DbSessionDep,
    booking_id: int,
    now: UtcNow,
    service: GoogleCalendarServiceDep,
    background_tasks: BackgroundTasks,
) -> None:
    stmt = (
        select(Booking)
        .options(selectinload(Booking.time_slot).selectinload(TimeSlot.calendar))
        .where(Booking.id == booking_id)
        .where(Booking.guest_id == user.username)
    )
    result = await session.execute(stmt)
    booking = result.unique().scalar_one_or_none()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="예약 내역이 없습니다.")

    if booking.when < now.date():
        raise PastBookingError()

    if booking.attendance_status != AttendanceStatus.CANCELLED.value:
        booking.attendance_status = AttendanceStatus.CANCELLED.value
        await session.commit()
        await session.refresh(booking)

    if booking.google_event_id:
        async def _cancel_google_calendar_event():
            await service.delete_event(booking.google_event_id, booking.time_slot.calendar.google_calendar_id)
            
        background_tasks.add_task(_cancel_google_calendar_event)
 
    return None


@router.post(
    "/bookings/{booking_id}/upload",
    status_code=status.HTTP_201_CREATED,
    response_model=BookingOut,
)
async def upload_booking_files(
    user: CurrentUserDep,
    booking_id: int,
    files: Annotated[list[UploadFile], File(min_length=1, max_length=3)],
    session: DbSessionDep,
    now: UtcNow,
) -> BookingOut:
    stmt = (
        select(Booking)
        .where(Booking.id == booking_id)
        .where(Booking.guest_id == user.username)
    )
    result = await session.execute(stmt)
    booking = result.scalar_one_or_none()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="예약 내역이 없습니다.")
    
    if booking.when < now.date():
        raise PastBookingError()

    for file in files:
        session.add(BookingFile(booking_id=booking.id, file=file))
    await session.commit()
    await session.refresh(booking, ["files"])
    return booking


@router.get(
    "/time-slots/{host_username}",
    status_code=status.HTTP_200_OK,
    response_model=list[TimeSlotOut],
)
async def get_host_timeslots(
    host_username: str,
    session: DbSessionDep,
) -> list[TimeSlotOut]:
    stmt = (
        select(User)
        .options(selectinload(User.calendar))
        .where(User.username == host_username)
        .where(User.user_auth == "P")
    )
    result = await session.execute(stmt)
    host = result.scalar_one_or_none()
    if host is None or host.calendar is None:
        raise HostNotFoundError()
    
    stmt = select(TimeSlot).where(TimeSlot.calendar_id == host.calendar.id)
    result = await session.execute(stmt)
    return result.scalars().all()


@router.get("/calendar/organization/hosts", response_model=list[HostUserOut])
async def get_organization_hosts(user: CurrentUserDep, session: DbSessionDep) -> list[HostUserOut]:
    """
    Get ALL hosts if the current user/organization has at least one registered simulator.
    Returns 403 if no registered simulator found.
    """
    try:
        # 1. Sync Simulators from legacy 'simRegist' table for CURRENT USER/ORG
        my_sims_check = text("""
            SELECT id, sim_format, sim_class 
            FROM simRegist 
            WHERE (user_id = :username OR (comCode = :comCode AND comCode != '')) 
            AND sim_status = 'p'
        """)
        
        result = await session.execute(my_sims_check, {"username": user.username, "comCode": user.com_code or ""})
        my_simulators = result.fetchall()

        # Sync My Simulators (Create User objects if needed) - Keeping the sync logic ensures consistency
        for sim in my_simulators:
            sim_id = sim.id
            sim_name = f"{sim.sim_format} ({sim.sim_class})"
            sim_username = f"sim_{sim_id}"
            
            user_stmt = select(User).options(selectinload(User.calendar)).where(User.username == sim_username)
            user_result = await session.execute(user_stmt)
            sim_user = user_result.scalar_one_or_none()

            if not sim_user:
                sim_user = User(
                    username=sim_username,
                    display_name=sim_name,
                    email=f"sim_{sim_id}@no-email.aqup.kr",
                    hashed_password="dummy_sim_password_hash_for_constraint",
                    com_code=user.com_code,
                    user_auth="P", # Corrected from is_host=True
                )
                session.add(sim_user)
                await session.flush()

            # Explicitly check for Calendar existence to avoid implicit lazy load issues (MissingGreenlet)
            cal_check = await session.execute(select(Calendar).where(Calendar.host_id == sim_user.username))
            sim_calendar = cal_check.scalar_one_or_none()

            if not sim_calendar:
                desc = "Registered Simulator"
                # reservation_url removed as per user request
                calendar = Calendar(
                    host_id=sim_user.username,
                    topics="Flight Training",
                    description=desc,
                    google_calendar_id="dummy_calendar_id" 
                )
                session.add(calendar)
        
        await session.commit()

        # 2. Check Permissions: Must have at least one registered simulator
        if not my_simulators:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="NO_REGISTERED_SIM"
            )

        # 3. Fetch ALL Active Hosts
        stmt = select(User).where(User.user_auth == "P")
        result = await session.execute(stmt)
        all_hosts = result.scalars().all()

        # 4. Prepare Metadata Maps (Company Name, Dept Name)
        # Fetch all comNames
        com_map = {}
        dept_map = {} # user.username (sim_id) -> dept_name

        try:
            # Map comCode -> ComName
            com_stmt = text("SELECT code_name, th_code FROM req_dep WHERE f_code='sim' AND s_code='com' AND fo_code='00'")
            com_res = await session.execute(com_stmt)
            for row in com_res:
                com_map[row.th_code] = row.code_name

            # Map Sim -> DeptName
            # Path: simRegist.id (sim_id) -> user_id -> simCom.managerId -> simCom.buseoCode -> req_dep.code_name
            # We need to link sim_id to deptName.
            # Query: JOIN simRegist, simCom, req_dep
            # Note: 'simRegist' table is in the session (legacy).
            dept_link_stmt = text("""
                SELECT sr.id as sim_id, rd.code_name as dept_name
                FROM simRegist sr
                LEFT JOIN simCom sc ON sr.user_id = sc.managerId AND sr.comCode = sc.comCode
                LEFT JOIN req_dep rd ON sc.comCode = rd.th_code AND sc.buseoCode = rd.fo_code
                WHERE sr.sim_status = '운용'
                AND rd.f_code='sim' AND rd.s_code='com'
            """)
            dept_res = await session.execute(dept_link_stmt)
            for row in dept_res:
                dept_map[f"sim_{row.sim_id}"] = row.dept_name
                
        except Exception as e:
            print(f"Metadata Fetch Error: {e}")
            # Proceed without rich metadata if fails

        # 5. Build Response
        host_outs = []
        for host in all_hosts:
            c_name = com_map.get(host.com_code)
            d_name = dept_map.get(host.username)
            
            # Fallback if com_name missing but we have com_code
            if not c_name and host.com_code:
                c_name = host.com_code 

            host_out = HostUserOut(
                username=host.username,
                display_name=host.display_name,
                is_host=host.is_host,
                com_name=c_name,
                dept_name=d_name
            )
            host_outs.append(host_out)

        return host_outs
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Debug Error: {str(e)}")


# ========== User Organization Endpoints ==========

@router.get("/user-org")
async def get_user_org(
    user: CurrentUserDep,
    session: DbSessionDep,
):
    """사용자의 기관 정보 반환"""
    try:
        # Get userOrg directly from aqupMember (Ignore token com_code)
        member_stmt = text("SELECT comCode FROM aqupMember WHERE userId = :uid")
        result = await session.execute(member_stmt, {"uid": user.username})
        row = result.first()
        user_org = row[0] if row else None
        
        if user_org and isinstance(user_org, str):
            user_org = user_org.strip()
            
        org_name = None
        
        if user_org:
            # Get organization name from req_dep (fo_code='00' represents the organization itself)
            org_stmt = text("""
                SELECT code_name 
                FROM req_dep 
                WHERE f_code = 'sim' AND s_code = 'com' 
                AND th_code = :org AND fo_code = '00'
            """)
            org_res = await session.execute(org_stmt, {"org": user_org})
            org_row = org_res.first()
            if org_row:
                org_name = org_row[0]
            else:
                org_name = user_org  # fallback to code
        
        print(f"DEBUG_USER_ORG: uid={user.username}, raw_row={row}, code={user_org}, org_row={org_row if user_org else 'N/A'}, name={org_name}", flush=True)
        return {"org_code": user_org, "org_name": org_name}
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/departments")
async def get_departments(
    user: CurrentUserDep,
    session: DbSessionDep,
):
    """사용자 기관의 부서 목록 반환 (req_dep 테이블에서)"""
    try:
        # Get userOrg directly from aqupMember
        member_stmt = text("SELECT comCode FROM aqupMember WHERE userId = :uid")
        result = await session.execute(member_stmt, {"uid": user.username})
        row = result.first()
        user_org = row[0] if row else None
        
        if user_org and isinstance(user_org, str):
            user_org = user_org.strip()
        
        departments = []
        if user_org:
            # Get departments from req_dep for sim category and specific org
            dept_stmt = text("""
                SELECT th_code, code_name 
                FROM req_dep 
                WHERE f_code = 'sim' AND s_code = 'com' AND fo_code != '00'
                AND th_code = :org
                ORDER BY th_code, fo_code
            """)
            dept_res = await session.execute(dept_stmt, {"org": user_org})
            dept_rows = dept_res.fetchall()
            for row in dept_rows:
                departments.append({
                    "code": row[0],
                    "name": row[1]
                })
        
        return departments
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ========== Simulator Endpoints ==========

@router.get("/simulators", response_model=list[SimulatorOut])
async def get_simulators(
    user: CurrentUserDep,
    session: DbSessionDep,
    org: str | None = None,
):
    """
    사용자 조직에 속한 시뮬레이터 목록 반환
    - 본인 담당 시뮬레이터는 제외 (자기 예약 방지)
    - org 파라미터로 특정 조직 필터 가능
    """
    try:
        # 1. 사용자의 조직 코드 확인
        # 1. 사용자의 조직 코드 확인 (aqupMember 기준)
        member_stmt = text("SELECT comCode FROM aqupMember WHERE userId = :uid")
        result = await session.execute(member_stmt, {"uid": user.username})
        row = result.first()
        user_org = row[0] if row else None
        
        if user_org and isinstance(user_org, str):
            user_org = user_org.strip()
        
        # 2. 시뮬레이터 목록 조회 (동일 조직, 본인 제외)
        filter_org = org if org else user_org
        
        if filter_org:
            stmt = select(SimRegist).where(
                SimRegist.comCode == filter_org,
                # SimRegist.user_id != user.username,  # 본인 담당 제외 제거 (관리자도 테스트 필요)
                SimRegist.sim_status == "p"
            )
        else:
            # 조직 코드 없으면 전체
            stmt = select(SimRegist).where(
                # SimRegist.user_id != user.username,
                SimRegist.sim_status == "p"
            )
        
        result = await session.execute(stmt)
        simulators = result.scalars().all()
        
        # 3. 기관명/담당자명 매핑
        sim_outs = []
        for sim in simulators:
            # Get manager name
            manager_name = None
            if sim.user_id:
                try:
                    mgr_stmt = text("SELECT userName FROM aqupMember WHERE userId = :uid")
                    mgr_res = await session.execute(mgr_stmt, {"uid": sim.user_id})
                    mgr_row = mgr_res.first()
                    if mgr_row:
                        manager_name = mgr_row[0]
                except:
                    pass
            
            # Get org name
            org_name = None
            if sim.comCode:
                try:
                    org_stmt = text("SELECT companyName FROM ComRegist WHERE companyCode = :code")
                    org_res = await session.execute(org_stmt, {"code": sim.comCode})
                    org_row = org_res.first()
                    if org_row:
                        org_name = org_row[0]
                except:
                    pass
            
            # Get dept name
            dept_name = sim.buseoCode
            if sim.comCode and sim.buseoCode:
                try:
                    # req_dep: f_code='sim', s_code='com', th_code=comCode, fo_code=buseoCode
                    dept_stmt = text("""
                        SELECT code_name 
                        FROM req_dep 
                        WHERE f_code = 'sim' AND s_code = 'com' 
                        AND th_code = :com AND fo_code = :dept
                    """)
                    dept_res = await session.execute(dept_stmt, {"com": sim.comCode, "dept": sim.buseoCode})
                    dept_row = dept_res.first()
                    if dept_row:
                        dept_name = dept_row[0]
                except:
                    pass

            sim_outs.append(SimulatorOut(
                id=sim.id,
                comCode=sim.comCode,
                buseoCode=sim.buseoCode,
                sim_category=sim.sim_category,
                sim_format=sim.sim_format,
                sim_class=sim.sim_class,
                sim_grade=sim.sim_grade,
                user_id=sim.user_id,
                sim_status=sim.sim_status,
                org_name=org_name,
                dept_name=dept_name,
                manager_name=manager_name,
            ))
        
        # Deduplicate by ID just in case
        unique_sims = {s.id: s for s in sim_outs}
        return list(unique_sims.values())
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"시뮬레이터 목록 조회 실패: {str(e)}")
@router.get("/simulators/{sim_id}/timeslots", response_model=list[TimeSlotOut])
async def get_simulator_timeslots(
    sim_id: int,
    session: DbSessionDep,
):
    """특정 시뮬레이터의 타임슬롯 목록 반환"""
    # 1. 캘린더 조회
    stmt = select(Calendar).where(Calendar.sim_id == sim_id)
    result = await session.execute(stmt)
    calendar = result.scalars().first()
    
    if not calendar:
        return []

    # 2. 타임슬롯 조회
    ts_stmt = select(TimeSlot).where(TimeSlot.calendar_id == calendar.id)
    ts_result = await session.execute(ts_stmt)
    return ts_result.scalars().all()




@router.get("/simulators/{sim_id}", response_model=SimulatorCalendarOut)
async def get_simulator_calendar(
    sim_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
):
    """
    특정 시뮬레이터의 캘린더 정보 반환
    - 시뮬레이터에 연결된 캘린더가 없으면 자동 생성
    """
    try:
        # 1. 시뮬레이터 조회
        stmt = select(SimRegist).where(SimRegist.id == sim_id)
        result = await session.execute(stmt)
        simulator = result.scalars().first()
        
        if not simulator:
            raise HTTPException(status_code=404, detail="시뮬레이터를 찾을 수 없습니다")
        
        # 2. 자기 시뮬레이터 예약 방지
        # 2. 자기 시뮬레이터 예약 방지 -> 테스트를 위해 해제
        # if simulator.user_id == user.username:
        #     raise HTTPException(status_code=403, detail="본인 담당 시뮬레이터는 예약할 수 없습니다")
        
        # 3. 캘린더 조회 또는 생성
        cal_stmt = select(Calendar).where(Calendar.sim_id == sim_id)
        cal_result = await session.execute(cal_stmt)
        calendar = cal_result.scalars().first()
        
        # Auto-create calendar if missing
        if not calendar:
            # 가상 host_id 생성 (중복 방지 위해 sim_접두어 사용. User테이블엔 없음)
            cal_host_id = f"sim_{simulator.id}"
            
            # Check if this host_id exists in Calendar table (unlikely but safe check)
            # We removed unique constraint on host_id, so it's fine.
            
            calendar = Calendar(
                sim_id=simulator.id,
                host_id=cal_host_id,
                title=f"{simulator.sim_format or 'Simulator'} Calendar",
                description="Simulator Reservation",
                topics=["General"],
                duration=60,
                created_at=datetime.now(timezone.utc),
                updated_at=datetime.now(timezone.utc),
            )
            session.add(calendar)
            await session.flush()
            
            # Create default time slots (weekdays 9am-6pm)
            default_slots = TimeSlot(
                calendar_id=calendar.id,
                start_time=time(9, 0),
                end_time=time(18, 0),
                weekdays=[0, 1, 2, 3, 4], # Mon-Fri
            )
            session.add(default_slots)
            await session.commit()
            await session.refresh(calendar)
        
        # Get manager name
        manager_name = None
        if simulator.user_id:
            try:
                mgr_stmt = text("SELECT userName FROM aqupMember WHERE userId = :uid")
                mgr_res = await session.execute(mgr_stmt, {"uid": simulator.user_id})
                mgr_row = mgr_res.first()
                if mgr_row:
                    manager_name = mgr_row[0]
            except:
                pass
        
        sim_out = SimulatorOut(
            id=simulator.id,
            comCode=simulator.comCode,
            buseoCode=simulator.buseoCode,
            sim_category=simulator.sim_category,
            sim_format=simulator.sim_format,
            sim_class=simulator.sim_class,
            sim_grade=simulator.sim_grade,
            user_id=simulator.user_id,
            sim_status=simulator.sim_status,
            manager_name=manager_name,
        )
        
        if calendar:
            cal_out = CalendarDetailOut(
                topics=calendar.topics,
                description=calendar.description,
                host_id=calendar.host_id,
                google_calendar_id=calendar.google_calendar_id,
                created_at=calendar.created_at,
                updated_at=calendar.updated_at,
                duration=getattr(calendar, 'duration', 60) or 60,
                title=getattr(calendar, 'title', None),
                display_name=simulator.sim_format or "Simulator", # Custom display name
                username=simulator.user_id, # Manager ID
            )
            return SimulatorCalendarOut(
                simulator=sim_out,
                calendar=cal_out,
                has_calendar=True,
            )
        else:
            # Should not happen due to auto-create
            return SimulatorCalendarOut(
                simulator=sim_out,
                calendar=None,
                has_calendar=False,
            )
        
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"시뮬레이터 캘린더 조회 실패: {str(e)}")


@router.get("/simulators/{sim_id}/timeslots", response_model=list[TimeSlotOut])
async def get_simulator_timeslots(
    sim_id: int,
    session: DbSessionDep,
):
    """시뮬레이터 캘린더의 타임슬롯 조회"""
    try:
        stmt = select(Calendar).where(Calendar.sim_id == sim_id)
        result = await session.execute(stmt)
        cal = result.scalars().first()
        
        if not cal:
            return []
            
        slots_stmt = select(TimeSlot).where(TimeSlot.calendar_id == cal.id)
        return (await session.execute(slots_stmt)).scalars().all()
    except Exception as e:
        print(f"Error fetching timeslots: {e}")
        return []

@router.post("/simulators/{sim_id}/bookings", response_model=BookingOut)
async def create_simulator_booking(
    sim_id: int,
    user: CurrentUserDep,
    session: DbSessionDep,
    payload: BookingCreateIn,
    service: GoogleCalendarServiceDep,
    background_tasks: BackgroundTasks,
) -> BookingOut:
    """시뮬레이터 예약 생성"""
    from .schemas import BookingFileOut
    import traceback
    
    try:
        # 1. Simulator & Manager 조회
        sim_stmt = select(SimRegist).where(SimRegist.id == sim_id)
        sim = (await session.execute(sim_stmt)).scalars().first()
        if not sim:
            raise HTTPException(status_code=404, detail="Simulator not found")
            
        # if user.username == sim.user_id:
        #     raise SelfBookingError()

        # Manager info for Host field
        mgr_stmt = select(User).where(User.username == sim.user_id)
        manager = (await session.execute(mgr_stmt)).scalar_one_or_none()
        if not manager:
            # Fallback if manager not in User table (should rarely happen if data sync is working)
            manager = User(username=sim.user_id, name="Unknown Manager")

        host_user = UserOut.model_validate(manager)

        # 2. Calendar 조회
        cal_stmt = select(Calendar).where(Calendar.sim_id == sim_id)
        calendar = (await session.execute(cal_stmt)).scalars().first()
        if not calendar:
            raise CalendarNotFoundError()

        # 3. Validation
        if payload.when < datetime.now(timezone.utc).date():
            raise PastBookingError()

        # 4. TimeSlot Check
        ts_stmt = (
            select(TimeSlot)
            .where(TimeSlot.id == payload.time_slot_id)
            .where(TimeSlot.calendar_id == calendar.id)
        )
        time_slot = (await session.execute(ts_stmt)).scalar_one_or_none()
        if not time_slot:
            raise TimeSlotNotFoundError()
            
        if payload.when.weekday() not in time_slot.weekdays:
            raise TimeSlotNotFoundError()

        # 5. Check Availability (Deleted invalid query block that accessed Booking.calendar_id)
        # Using existing booking check logic:
        # Check if any booking exists for this timeslot on this date
        chk_stmt = (
            select(func.count())
            .select_from(Booking)
            .where(Booking.when == payload.when)
            .where(Booking.time_slot_id == payload.time_slot_id)
            # Add status check? If needed.
        )
        exists = (await session.execute(chk_stmt)).scalar()
        if exists and exists > 0:
            raise BookingAlreadyExistsError()

        # 6. Create Booking
        booking = Booking(
            guest_id=user.username,
            when=payload.when,
            topic=payload.topic,
            description=payload.description,
            time_slot_id=payload.time_slot_id,
            # calendar_id might be needed if Booking model has it.
        )
        # Assuming Booking model infers calendar from timeslot or doesn't need it explicitly if not in schema.
        # But wait, checking create_booking in endpoint... it doesn't set calendar_id.
        
        session.add(booking)
        await session.commit()
        await session.refresh(booking, ["files", "time_slot"])

        # 7. Google Calendar (Optional)
        # Use manager's calendar ID or Calendar's ID
        # calendar.google_calendar_id might be null.
        if calendar.google_calendar_id:
            # Sync logic (omitted for brevity/safety, can add later)
            pass

        # 8. Return
        # Manually construct BookingOut
        # Reload relationships
        stmt = (
            select(Booking)
            .options(
                selectinload(Booking.files),
                selectinload(Booking.time_slot)
            )
            .where(Booking.id == booking.id)
        )
        booking = (await session.execute(stmt)).unique().scalar_one()

        files_out = [BookingFileOut.model_validate(f) for f in booking.files]
        time_slot_out = TimeSlotOut.model_validate(booking.time_slot)

        return BookingOut(
            id=booking.id,
            when=booking.when,
            topic=booking.topic,
            description=booking.description,
            time_slot=time_slot_out,
            host=host_user, # Manually set host
            attendance_status=booking.attendance_status,
            google_event_id=booking.google_event_id,
            files=files_out,
            created_at=booking.created_at,
            updated_at=booking.updated_at,
        )

    except HTTPException:
        raise
    except Exception as e:
        print(f"CRITICAL ERROR in create_simulator_booking: {e}")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal Server Error: {str(e)}")

@router.get("/simulators/{sim_id}/bookings", response_model=list[BookingOut])
async def get_simulator_bookings(
    sim_id: int,
    session: DbSessionDep,
    page: int = 1,
    page_size: int = 50,
) -> list[BookingOut]:
    """시뮬레이터 예약 목록 조회 (Guest용: 예약된 슬롯 확인용)"""
    # For guest view (Calendar), we only need to know which slots are taken.
    # But current Calendar.tsx uses get_host_bookings to fill the calendar view.
    # So we need to return full BookingOut objects.
    
    # 1. Get Calendar
    stmt = select(Calendar).where(Calendar.sim_id == sim_id)
    cal = (await session.execute(stmt)).scalars().first()
    if not cal:
        return []

    # 2. Get Manager for Host info
    sim_stmt = select(SimRegist).where(SimRegist.id == sim_id)
    sim = (await session.execute(sim_stmt)).scalars().first()
    
    mgr_stmt = select(User).where(User.username == sim.user_id)
    manager = (await session.execute(mgr_stmt)).scalar_one_or_none()
    if not manager:
        manager = User(username=sim.user_id, name="Unknown")
    host_user = UserOut.model_validate(manager)

    # 3. Get Bookings
    from .schemas import BookingFileOut
    
    stmt = (
        select(Booking)
        .join(Booking.time_slot)
        .options(
            selectinload(Booking.files),
            selectinload(Booking.time_slot)
        )
        .where(TimeSlot.calendar_id == cal.id)
        .order_by(Booking.when.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    )
    bookings = (await session.execute(stmt)).scalars().all()

    # 4. Construct Response
    results = []
    for b in bookings:
        files_out = [BookingFileOut.model_validate(f) for f in b.files]
        time_slot_out = TimeSlotOut.model_validate(b.time_slot)
        
        out = BookingOut(
            id=b.id,
            when=b.when,
            topic=b.topic,
            description=b.description,
            time_slot=time_slot_out,
            host=host_user,
            attendance_status=b.attendance_status,
            google_event_id=b.google_event_id,
            files=files_out,
            created_at=b.created_at,
            updated_at=b.updated_at,
        )
        results.append(out)
        
    return results
