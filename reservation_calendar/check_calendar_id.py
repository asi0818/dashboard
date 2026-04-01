import asyncio
import os
from sqlmodel import select
from sqlalchemy.orm import selectinload
from appserver.db import async_session_factory
from appserver.apps.account.models import User
from appserver.apps.calendar.models import Calendar

async def main():
    async with async_session_factory() as session:
        stmt = (
            select(User)
            .options(selectinload(User.calendar))
            .where(User.username == "sim_1")
        )
        result = await session.execute(stmt)
        user = result.scalar_one_or_none()
        
        if user:
            print(f"User: {user.username}")
            if user.calendar:
                print(f"Calendar ID: {user.calendar.id}")
                print(f"Google Calendar ID: '{user.calendar.google_calendar_id}'")
            else:
                print("No Calendar found for user.")
        else:
            print("User sim_1 not found.")

if __name__ == "__main__":
    from dotenv import load_dotenv
    load_dotenv()
    asyncio.run(main())
