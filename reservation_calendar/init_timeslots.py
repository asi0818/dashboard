#!/usr/bin/env python3
"""
Initialize time slots for hosts in the database.
Run this script on the server to create default time slots.
"""
import asyncio
import json
from datetime import datetime, time, timezone

# Add parent directory to path for imports
import sys
import os
# Adjust path to include reservation_calendar directory where appserver package resides
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reservation_calendar"))

from dotenv import load_dotenv
current_dir = os.path.dirname(os.path.abspath(__file__))
# Try loading from parent if current dir doesn't have it (assuming script is in root or subfolder)
# But actually, if we move this script to reservation_calendar folder, we should use similar logic to fix_timeslots.py
# For now, let's just make sure it loads .env if present.
load_dotenv(os.path.join(current_dir, ".env"))
load_dotenv(os.path.join(os.path.dirname(current_dir), ".env")) # Fallback/Parent

async def init_timeslots():
    from appserver.db import engine
    from sqlalchemy import text
    
    async with engine.begin() as conn:
        # First, check if calendars exist
        result = await conn.execute(text("SELECT id, host_id FROM calendars"))
        calendars = result.fetchall()
        
        if not calendars:
            print("No calendars found. Creating calendar for 'admin'...")
            # Create a calendar for admin first
            await conn.execute(text("""
                INSERT INTO calendars (host_id, title, topics, description, duration, created_at, updated_at)
                VALUES ('admin', 'Simulator Reservation', '["General"]', 'Book a simulator session', 60, NOW(), NOW())
            """))
            result = await conn.execute(text("SELECT id, host_id FROM calendars WHERE host_id = 'admin'"))
            calendars = result.fetchall()
        
        print(f"Found {len(calendars)} calendar(s)")
        
        for calendar_id, host_id in calendars:
            print(f"Processing calendar {calendar_id} for host {host_id}")
            
            # Check existing time slots
            result = await conn.execute(text(
                "SELECT COUNT(*) FROM time_slots WHERE calendar_id = :cal_id"
            ), {"cal_id": calendar_id})
            count = result.scalar()
            
            if count > 0:
                print(f"  - Already has {count} time slot(s), skipping")
                continue
            
            # Create default time slots (weekdays 9am-6pm, hourly)
            weekdays_json = json.dumps([0, 1, 2, 3, 4])  # Mon-Fri
            
            slots_created = 0
            for hour in range(9, 18): # 9, 10, ..., 17
                start_str = f"{hour:02d}:00:00"
                end_str = f"{hour+1:02d}:00:00"
                
                await conn.execute(text("""
                    INSERT INTO time_slots (calendar_id, start_time, end_time, weekdays, created_at, updated_at)
                    VALUES (:cal_id, :start, :end, :weekdays, NOW(), NOW())
                """), {
                    "cal_id": calendar_id, 
                    "start": start_str, 
                    "end": end_str,
                    "weekdays": weekdays_json
                })
                slots_created += 1
            
            print(f"  - Created {slots_created} hourly time slots (09:00-18:00, Mon-Fri)")
        
        print("\nDone! Time slots initialized.")

if __name__ == "__main__":
    asyncio.run(init_timeslots())
