#!/usr/bin/env python3
"""
Fix time slots granularity in the database.
Deletes existing 'whole day' slots and creates hourly slots.
WARNING: This will delete existing bookings!
"""
import asyncio
import json
import sys
import os
from dotenv import load_dotenv

# Set path to include reservation_calendar directory (which is current dir)
# Set path to include reservation_calendar directory (where appserver package resides)
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(current_dir, "reservation_calendar"))

# Load .env explicitly from parent directory to match app.py environment
load_dotenv(os.path.join(os.path.dirname(current_dir), ".env"))

async def fix_timeslots():
    from appserver.db import engine
    from sqlalchemy import text
    
    print(f"Connecting to DB Host: {engine.url.host}")
    print("Starting timeslot granularity fix...")
    
    async with engine.begin() as conn:
        # 1. Get all calendars
        result = await conn.execute(text("SELECT id, host_id FROM calendars"))
        calendars = result.fetchall()
        print(f"Found {len(calendars)} calendars.")
        
        if not calendars:
            print("No calendars found. Exiting.")
            return

        # 2. Clear existing data (Bookings first, then TimeSlots)
        # Note: We are wiping bookings because they reference timeslots we are about to delete.
        print("Clearing existing bookings and time slots...")
        await conn.execute(text("DELETE FROM booking_files")) 
        await conn.execute(text("DELETE FROM bookings"))
        await conn.execute(text("DELETE FROM time_slots"))
        print("Existing data cleared.")

        # 3. Create hourly slots
        weekdays_json = json.dumps([0, 1, 2, 3, 4])  # Mon-Fri
        
        # Define business hours: 09:00 to 18:00 (last slot starts at 17:00)
        start_hour = 9
        end_hour = 18 
        
        total_created = 0
        
        for calendar_id, host_id in calendars:
            print(f"Creating hourly slots for calendar {calendar_id} ({host_id})...")
            
            for hour in range(start_hour, end_hour):
                slot_start = f"{hour:02d}:00:00"
                slot_end = f"{hour+1:02d}:00:00"
                
                await conn.execute(text("""
                    INSERT INTO time_slots (calendar_id, start_time, end_time, weekdays, created_at, updated_at)
                    VALUES (:cal_id, :start, :end, :weekdays, NOW(), NOW())
                """), {
                    "cal_id": calendar_id, 
                    "start": slot_start, 
                    "end": slot_end, 
                    "weekdays": weekdays_json
                })
                total_created += 1
                
        print(f"Successfully created {total_created} hourly time slots.")
        print("Done!")

if __name__ == "__main__":
    asyncio.run(fix_timeslots())
