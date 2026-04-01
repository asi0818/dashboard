import asyncio
from appserver.db import engine
from sqlmodel import SQLModel
# Import all models to ensure they are registered
from appserver.apps.account.models import User, OAuthAccount
from appserver.apps.calendar.models import Calendar, Booking, TimeSlot, CalendlyBooking

async def init_db():
    async with engine.begin() as conn:
        print("Creating tables...")
        await conn.run_sync(SQLModel.metadata.create_all)
        print("Tables created successfully.")

if __name__ == "__main__":
    asyncio.run(init_db())
