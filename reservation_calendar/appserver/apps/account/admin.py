import random
import string
from datetime import datetime
from typing import Any, Type

from fastapi import Request
from sqladmin import ModelView
from sqlmodel import select

from appserver.apps.account.utils import hash_password

from .models import User


class UserAdmin(ModelView, model=User):
    category = "계정"
    icon = "fa-solid fa-user"
    name = "사용자"
    name_plural = "사용자"
    column_list = [
        User.username,
        User.email,
        User.display_name,
        User.is_host,
    ]
    column_searchable_list = [User.username, User.email]
    column_sortable_list = [
        User.username,
        User.email,
        User.display_name,
    ]
    column_labels = {
        User.email: "이메일",
        User.username: "사용자 계정 ID",
        User.display_name: "표시 이름",
        User.is_host: "호스트 여부",
        User.phone: "전화번호",
        User.com_code: "회사 코드",
        User.user_auth: "권한 (P/G)",
    }
    form_columns = [
        User.display_name,
        User.email,
        User.phone,
        User.com_code,
        User.hashed_password,
    ]

    async def insert_model(self, request: Request, data: dict) -> Any:
        # Hash password before insertion
        if "hashed_password" in data and data["hashed_password"]:
            data["hashed_password"] = hash_password(data["hashed_password"])
        return await super().insert_model(request, data)

    async def update_model(self, request: Request, pk: str, data: dict) -> Any:
        # Hash password if provided during update
        if "hashed_password" in data and data["hashed_password"]:
            # Check if it's a new password (not already hashed)
            if not data["hashed_password"].startswith("$2"):  # bcrypt/argon2 hash prefix
                data["hashed_password"] = hash_password(data["hashed_password"])
        else:
            data.pop("hashed_password", None)  # Don't overwrite if empty
        return await super().update_model(request, pk, data)

    async def delete_model(self, request: Request, pk: Any) -> None:
        async with self.session_maker() as session:
            obj: User = await session.get(User, pk)
            await session.delete(obj)
            await session.commit()
