import asyncio
import sys
import os

# Add current directory to path so we can import appserver
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "reservation_calendar"))

from sqlalchemy import text
from appserver.db import engine
from appserver.apps.calendar.models import SimRegist, SQLModel

async def init_sim_db():
    print("Initializing Simulator DB changes...")
    async with engine.begin() as conn:
        # 1. Add sim_id column to calendars if not exists
        try:
            await conn.execute(text("ALTER TABLE calendars ADD COLUMN sim_id INT NULL"))
            print("Added sim_id column to calendars")
        except Exception as e:
            if "Duplicate column name" in str(e):
                print("sim_id column already exists")
            else:
                print(f"Error adding sim_id column: {e}")
        
        # 2. Add Foreign Key
        try:
            await conn.execute(text("ALTER TABLE calendars ADD CONSTRAINT fk_calendars_sim_id FOREIGN KEY (sim_id) REFERENCES simRegist(id)"))
            print("Added FK constraint to simRegist")
        except Exception as e:
            print(f"Error adding FK constraint (might already exist or index missing): {e}")

if __name__ == "__main__":
    asyncio.run(init_sim_db())
