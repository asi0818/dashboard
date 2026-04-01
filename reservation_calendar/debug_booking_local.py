import asyncio
import os
import sys
from datetime import datetime, date
from pathlib import Path

# Add project root to sys.path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), ".")))

from dotenv import load_dotenv
load_dotenv(".env")

from sqlmodel import select, text
from appserver.db import async_session_factory
from appserver.apps.account.models import User
from appserver.apps.calendar.models import Booking
from appserver.apps.calendar.schemas import BookingCreateIn
from appserver.apps.calendar.endpoints import create_booking
from appserver.libs.google.calendar.services import GoogleCalendarService
from fastapi import BackgroundTasks

# Mock Dependencies
class MockUser:
    def __init__(self, id, username):
        self.id = id
        self.username = username

async def reproduce_error():
    print("--- Starting Reproduction Script ---")
    async with async_session_factory() as session:
        # 1. Fetch Host
        host_stmt = select(User).where(User.username == "asi_admin") # Adjust username if needed
        host = (await session.execute(host_stmt)).scalar_one_or_none()
        if not host:
            print("❌ Host 'asi_admin' not found.")
            return

        print(f"✅ Host found: {host.username} (ID: {host.id})")

        # 2. Fetch TimeSlot (Assumption: ID 3 exists)
        # We need a valid timeslot ID. Let's find one for this host.
        ts_stmt = text(f"SELECT id FROM time_slots WHERE calendar_id = {host.calendar.id if host.calendar else 0} LIMIT 1")
        ts_result = await session.execute(ts_stmt)
        ts_id = ts_result.scalar_one_or_none()
        
        if not ts_id:
            print("❌ No time slots found for this host.")
            # Fallback to hardcoded if DB query fails logic
            ts_id = 1 
        else:
             print(f"✅ TimeSlot found: ID {ts_id}")

        # 3. Prepare Payload
        booking_payload = BookingCreateIn(
            when=date(2025, 5, 20), # Future date to avoid PastBookingError
            time_slot_id=ts_id,
            topic="Test Debug Booking",
            description="Created via debug script"
        )

        # 4. Mock Guest User
        guest_user = MockUser(id=host.id, username=host.username) # Self booking might fail, need another user
        # Actually standard create_booking checks for self booking. Let's find another user or disable check temporarily.
        # Let's try to find a different user.
        guest_stmt = select(User).where(User.username != "asi_admin").limit(1)
        guest_db = (await session.execute(guest_stmt)).scalar_one_or_none()
        
        if guest_db:
             guest_user = MockUser(id=guest_db.id, username=guest_db.username)
             print(f"✅ Guest found: {guest_user.username} (ID: {guest_user.id})")
        else:
             print("⚠️ No other user found, might trigger SelfBookingError.")

        # 5. Initialize Service
        # Note: 'calendar-booking-service-account-credentials.json' needs to be in expected path
        service = GoogleCalendarService("primary")

        # 6. Call Endpoint Logic
        print("\n--- Calling create_booking ---")
        try:
            result = await create_booking(
                host_username=host.username,
                user=guest_user,
                session=session,
                payload=booking_payload,
                service=service,
                background_tasks=BackgroundTasks()
            )
            print("✅ Booking Created Successfully!")
            print(result)
        except Exception as e:
            print(f"\n❌ ERROR CAUGHT: {e}")
            import traceback
            traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(reproduce_error())
