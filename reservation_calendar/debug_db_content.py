#!/usr/bin/env python3
import asyncio
import os
import sys
from dotenv import load_dotenv

# Set path to current directory (where .env is)
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

# Load .env explicitly from parent directory
load_dotenv(os.path.join(os.path.dirname(current_dir), ".env"))

async def main():
    try:
        from appserver.db import engine
        from sqlalchemy import text
        
        print(f"Connecting to DB Host: {engine.url.host}")
        
        async with engine.begin() as conn:
            print("Connected to DB.")
            
            # Check Calendars
            print("checking calendars...")
            result = await conn.execute(text("SELECT id, host_id, sim_id FROM calendars"))
            cals = result.fetchall()
            print(f"Calendars found: {len(cals)}")
            for c in cals:
                print(f" - ID: {c.id}, Host: {c.host_id}, SimID: {c.sim_id}")

    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(main())
