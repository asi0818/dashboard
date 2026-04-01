from fastapi import APIRouter, Request
from sqlmodel import select
from .models import CalendlyBooking
from appserver.db import DbSessionDep

router = APIRouter(prefix="/webhook", tags=["webhook"])

@router.post("/calendly")
async def calendly_webhook(request: Request, session: DbSessionDep):
    data = await request.json()
    
    event_type = data.get("event")
    payload = data.get("payload", {})
    
    if event_type == "invitee.created":
        # Handle new booking
        scheduled_event = payload.get("scheduled_event", {})
        
        # Aircraft model from Tracking/UTM (set in reservation.jsp)
        aircraft_model = "Unknown"
        tracking = payload.get("tracking", {})
        if tracking.get("utm_campaign"):
            aircraft_model = tracking.get("utm_campaign")
        
        # Backup: Check custom answers
        questions = payload.get("questions_and_answers", [])
        for q in questions:
            if q.get("question") == "Aircraft Model" or "기종" in q.get("question"):
                aircraft_model = q.get("answer")
                break

        booking = CalendlyBooking(
            calendly_event_id=payload.get("uri"),
            aircraft_model=aircraft_model,
            start_time=scheduled_event.get("start_time"),
            end_time=scheduled_event.get("end_time"),
            guest_email=payload.get("email"),
            guest_name=payload.get("name"),
            status="confirmed"
        )
        
        session.add(booking)
        await session.commit()
        return {"status": "success", "message": "Booking recorded"}
        
    elif event_type == "invitee.canceled":
        # Handle cancellation
        uri = payload.get("uri")
        statement = select(CalendlyBooking).where(CalendlyBooking.calendly_event_id == uri)
        results = await session.execute(statement)
        booking = results.scalar_one_or_none()
        
        if booking:
            booking.status = "canceled"
            await session.commit()
            return {"status": "success", "message": "Booking canceled"}
            
    return {"status": "ignored"}
