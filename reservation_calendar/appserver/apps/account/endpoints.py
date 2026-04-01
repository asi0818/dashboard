from fastapi import APIRouter, HTTPException, status
from fastapi.responses import JSONResponse
from sqlmodel import select, func, update, delete
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timedelta, timezone

from appserver.db import DbSessionDep
from .models import User
from .exceptions import DuplicatedUsernameError, DuplicatedEmailError, PasswordMismatchError, UserNotFoundError
from .schemas import LoginPayload, SignupPayload, UpdateUserPayload, UserDetailOut, UserOut, BridgeLoginPayload
from .utils import (
    verify_password, 
    create_access_token, 
    ACCESS_TOKEN_EXPIRE_MINUTES
)
from .deps import CurrentUserDep
from .constants import AUTH_TOKEN_COOKIE_NAME

router = APIRouter(prefix="/account")


@router.get("/users/{username}")
async def user_detail(username: str, session: DbSessionDep) -> User:
    stmt = select(User).where(User.username == username)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    if user is not None:
        return user

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")


@router.post("/signup", status_code=status.HTTP_201_CREATED, response_model=UserOut)
async def signup(payload: SignupPayload, session: DbSessionDep) -> User:
    """aqupMember에 직접 사용자 등록"""
    stmt = select(func.count()).select_from(User).where(User.username == payload.username)
    result = await session.execute(stmt)
    count = result.scalar_one()
    if count > 0:
        raise DuplicatedUsernameError()

    # SignupPayload를 User 모델로 변환
    user = User(
        username=payload.username,
        email=payload.email,
        display_name=payload.display_name,
        hashed_password=payload.hashed_password,
    )

    session.add(user)
    try:
        await session.commit()
    except IntegrityError as e:
        await session.rollback()
        if "userEmail" in str(e) or "email" in str(e).lower():
            raise DuplicatedEmailError()
        raise
    
    await session.refresh(user)
    return user


@router.post("/login", status_code=status.HTTP_200_OK)
async def login(payload: LoginPayload, session: DbSessionDep) -> JSONResponse:
    stmt = select(User).where(User.username == payload.username)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    if user is None:
        raise UserNotFoundError()

    is_valid = verify_password(payload.password, user.hashed_password)
    if not is_valid:
        raise PasswordMismatchError()

    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={
            "sub": user.username,
            "display_name": user.display_name,
            "is_host": user.is_host,
        },
        expires_delta=access_token_expires
    )

    response_data = {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user.model_dump(mode="json", exclude={"hashed_password", "email"})
    }

    now = datetime.now(timezone.utc)

    res = JSONResponse(response_data, status_code=status.HTTP_200_OK)
    res.set_cookie(
        key=AUTH_TOKEN_COOKIE_NAME,
        value=access_token,
        expires=now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        httponly=True,
        secure=True,
        samesite="strict"
    )
    return res


@router.get("/@me", response_model=UserDetailOut)
async def me(user: CurrentUserDep) -> User:
    return user


@router.patch("/@me", response_model=UserDetailOut)
async def update_user(
    user: CurrentUserDep,
    payload: UpdateUserPayload,
    session: DbSessionDep
) -> User:
    updated_data = payload.model_dump(exclude_none=True, exclude={"password", "password_again"})
    
    # hashed_password가 있으면 추가
    if payload.hashed_password:
        updated_data["hashed_password"] = payload.hashed_password

    stmt = update(User).where(User.username == user.username).values(**updated_data)
    await session.execute(stmt)
    await session.commit()
    
    # 업데이트된 유저 반환
    stmt = select(User).where(User.username == user.username)
    result = await session.execute(stmt)
    return result.scalar_one()


@router.delete("/logout", status_code=status.HTTP_200_OK)
async def logout(user: CurrentUserDep) -> JSONResponse:
    res = JSONResponse({})
    res.delete_cookie(AUTH_TOKEN_COOKIE_NAME)
    return res


@router.delete("/unregister", status_code=status.HTTP_204_NO_CONTENT)
async def unregister(user: CurrentUserDep, session: DbSessionDep) -> None:
    stmt = delete(User).where(User.username == user.username)
    await session.execute(stmt)
    await session.commit()
    return None


@router.post("/bridge-login", status_code=status.HTTP_200_OK)
async def bridge_login(payload: BridgeLoginPayload, session: DbSessionDep) -> JSONResponse:
    """레거시 시스템에서 aqupMember 계정으로 로그인"""
    # Verify Secret
    if payload.secret != "AQUP_BRIDGE_SECRET_2024":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid secret")

    # aqupMember에서 기존 사용자 조회
    stmt = select(User).where(User.username == payload.username)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    if not user:
        # 새로운 사용자 생성
        target_email = payload.email or f"{payload.username}@no-email.aqup.kr"
        
        # 이메일 중복 확인
        email_check = await session.execute(select(User).where(User.email == target_email))
        if email_check.scalar_one_or_none():
            target_email = f"{payload.username}+{int(datetime.now(timezone.utc).timestamp())}@aqup.kr"

        user = User(
            username=payload.username,
            email=target_email,
            display_name=payload.display_name or payload.username,
            hashed_password="BRIDGE_USER_NO_PASSWORD",  # 브릿지 사용자는 표준 로그인 불가
            com_code=payload.com_code,
        )
        session.add(user)
        try:
            await session.commit()
            await session.refresh(user)
        except IntegrityError as e:
            await session.rollback()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=f"User creation failed: {str(e)}")
    else:
        # 기존 사용자 업데이트 (필요시)
        updated = False
        if payload.com_code and user.com_code != payload.com_code:
            user.com_code = payload.com_code
            updated = True
        
        if updated:
            session.add(user)
            await session.commit()
            await session.refresh(user)

    # 액세스 토큰 발급
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    token_data = {
        "sub": user.username,
        "display_name": user.display_name,
        "is_host": user.is_host,
    }
    
    access_token = create_access_token(
        data=token_data,
        expires_delta=access_token_expires
    )

    response_data = {
        "access_token": access_token,
        "token_type": "bearer",
        "user": user.model_dump(mode="json", exclude={"hashed_password"})
    }

    now = datetime.now(timezone.utc)
    res = JSONResponse(response_data, status_code=status.HTTP_200_OK)
    
    # Set cookie for the frontend to use
    res.set_cookie(
        key=AUTH_TOKEN_COOKIE_NAME,
        value=access_token,
        expires=now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES),
        httponly=True,
        secure=True, # Should be True in Prod, ensure localhost works?
        samesite="lax" # Change to lax for redirection flow? Or Strict if same domain. Localhost different ports = same site?
    )
    return res


@router.get(
    "/hosts",
    status_code=status.HTTP_200_OK,
    response_model=list[UserOut],
)
async def get_hosts(
    user: CurrentUserDep,
    session: DbSessionDep,
) -> list[User]:
    # userAuth가 'P'인 호스트만 조회
    stmt = select(User).where(User.user_auth == "P")
    result = await session.execute(stmt)
    return result.scalars().all()
