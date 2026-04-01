from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
    AsyncEngine,
)


def create_engine(dsn: str):
    return create_async_engine(
        dsn,
        echo=False,
        pool_pre_ping=True,
        pool_recycle=1800,
        pool_size=5,
        max_overflow=10,
    )


def create_session(async_engine: AsyncEngine | None = None):
    if async_engine is None:
        async_engine = create_engine()

    return async_sessionmaker(
        async_engine,
        expire_on_commit=False,
        autoflush=False,
        class_=AsyncSession,
    )


async def use_session():
    async with async_session_factory() as session:
        yield session

DbSessionDep = Annotated[AsyncSession, Depends(use_session)]


import os
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "aqup_app")
DB_PASSWORD = os.getenv("DB_PASSWORD", "DBxowjd!!22")
DB_NAME = os.getenv("DB_NAME", "aqup")

DSN = f"mysql+aiomysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"

engine = create_engine(DSN)

async_session_factory = create_session(engine)
