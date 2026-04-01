import asyncio
from sqlalchemy import text
from appserver.db import engine

async def check_schema():
    async with engine.connect() as conn:
        print("Checking simRegist columns...")
        result = await conn.execute(text("DESC simRegist"))
        rows = result.fetchall()
        for row in rows:
            print(row)

if __name__ == "__main__":
    asyncio.run(check_schema())
