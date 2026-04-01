import asyncio
import os
import sys
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), ".")))
load_dotenv(".env")

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text

DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_USER = os.getenv("DB_USER")
DB_PASS = os.getenv("DB_PASSWORD")
DB_NAME = os.getenv("DB_NAME")

DATABASE_URL = f"mysql+aiomysql://{DB_USER}:{DB_PASS}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

async def check_users():
    print(f"Connecting to {DATABASE_URL}...")
    engine = create_async_engine(DATABASE_URL)
    async with engine.connect() as conn:
        try:
            print("--- Checking Tables ---")
            result = await conn.execute(text("SHOW TABLES"))
            tables = result.fetchall()
            for t in tables:
                print(f"Table: {t[0]}")

            print("\n--- Checking Users ---")
            result = await conn.execute(text("SELECT id, username FROM users LIMIT 5"))
            for r in result:
                print(r)
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    asyncio.run(check_users())
