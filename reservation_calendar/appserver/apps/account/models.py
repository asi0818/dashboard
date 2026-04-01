from typing import TYPE_CHECKING, Union
from datetime import datetime, timezone

from pydantic import EmailStr
from sqlmodel import SQLModel, Field, Relationship, func, String, Column
from sqlmodel.main import SQLModelConfig
from sqlalchemy import UniqueConstraint
from sqlalchemy.ext.hybrid import hybrid_property

if TYPE_CHECKING:
    from apps.calendar.models import Calendar, Booking


class User(SQLModel, table=True):
    """aqupMember 테이블 직접 매핑
    
    레거시 aqupMember 테이블 컬럼:
    - userId: 사용자 계정 ID (PRIMARY KEY)
    - userPassword: 해시된 비밀번호
    - userName: 사용자 표시 이름
    - userEmail: 사용자 이메일
    - userPhone: 전화번호
    - userAuth: P(호스트), G(학생)
    - userOrg: 회사 코드 (com/pvt)
    - registDate: 등록 날짜
    """
    __tablename__ = "aqupMember"

    # aqupMember 테이블의 실제 컬럼 매핑 (필요한 것만)
    username: str = Field(
        sa_column=Column("userId", String(20), primary_key=True),
        min_length=4,
        max_length=20,
        description="사용자 계정 ID"
    )
    email: EmailStr = Field(
        sa_column=Column("userEmail", String(128), unique=True),
        max_length=128,
        description="사용자 이메일"
    )
    display_name: str = Field(
        sa_column=Column("userName", String(40)),
        min_length=1,
        max_length=40,
        description="사용자 표시 이름"
    )
    hashed_password: str = Field(
        sa_column=Column("userPassword", String(255)),
        min_length=8,
        max_length=255,
        description="해시된 비밀번호"
    )
    phone: str | None = Field(
        default=None,
        sa_column=Column("userPhone", String(20), nullable=True),
        max_length=20,
        description="전화번호"
    )
    com_code: str | None = Field(
        default=None,
        sa_column=Column("comCode", String(10), nullable=True),
        max_length=10,
        description="회사 코드 (com/pvt)"
    )
    user_auth: str | None = Field(
        default=None,
        sa_column=Column("userAuth", String(1), nullable=True),
        max_length=1,
        description="사용자 권한: P(호스트), G(학생)"
    )
    
    # Relationships
    calendar: Union["Calendar", None] = Relationship(
        back_populates="host",
        sa_relationship_kwargs={
            "uselist": False, 
            "single_parent": True, 
            "lazy": "joined",
            "primaryjoin": "User.username==Calendar.host_id",
            "foreign_keys": "Calendar.host_id"
        },
    )
    bookings: list["Booking"] = Relationship(
        back_populates="guest",
        sa_relationship_kwargs={
            "lazy": "noload",
            "primaryjoin": "User.username==Booking.guest_id",
            "foreign_keys": "Booking.guest_id"
        },
    )

    model_config = SQLModelConfig(
        ignored_types=(hybrid_property,),
    )

    def __str__(self) -> str:
        return f"{self.username} ({self.display_name})"

    @hybrid_property
    def is_host(self) -> bool:
        """호스트 여부: userAuth가 'P'일 때 True"""
        return self.user_auth == "P" if self.user_auth else False

