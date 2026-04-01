import asyncio
from sqlalchemy import text
from appserver.db import engine

async def add_column():
    async with engine.begin() as conn:
        print("Checking if column exists...")
        try:
            # Check if column exists
            result = await conn.execute(text("SHOW COLUMNS FROM simRegist LIKE 'reservation_url'"))
            if result.fetchone():
                print("Column 'reservation_url' already exists.")
            else:
                print("Adding column 'reservation_url'...")
                await conn.execute(text("ALTER TABLE simRegist ADD COLUMN reservation_url VARCHAR(255) DEFAULT NULL"))
                print("Column added successfully.")
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(add_column())
