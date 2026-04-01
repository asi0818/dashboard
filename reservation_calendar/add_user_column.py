from appserver.db import engine
from sqlalchemy import text
import asyncio

async def add_column():
    async with engine.begin() as conn:
        try:
            await conn.execute(text("ALTER TABLE users ADD COLUMN com_code VARCHAR(50) DEFAULT NULL"))
            print("Successfully added com_code column.")
        except Exception as e:
            print(f"Error (maybe column exists): {e}")

if __name__ == "__main__":
    asyncio.run(add_column())
