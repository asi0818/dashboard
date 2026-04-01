import os

import sentry_sdk
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from sqladmin import Admin
from sqlalchemy.ext.asyncio import AsyncEngine
from sentry_sdk.integrations.starlette import StarletteIntegration
from sentry_sdk.integrations.fastapi import FastApiIntegration

from appserver.apps.account.endpoints import router as account_router
from appserver.apps.calendar.endpoints import router as calendar_router
from appserver.apps.calendar.webhook import router as webhook_router
from appserver.apps.atc_phraseology.endpoints import router as atc_phraseology_router
from appserver.admin import include_admin_views, AdminAuthentication

# Imports for Template Logic
from fastapi import Request, Form, Depends, HTTPException, status
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse, HTMLResponse
from appserver.apps.account.utils import verify_password, create_access_token, ACCESS_TOKEN_EXPIRE_MINUTES
from appserver.apps.account.deps import CurrentUserOptionalDep
from appserver.apps.account.models import User
from appserver.apps.account.constants import AUTH_TOKEN_COOKIE_NAME
from sqlmodel import select
from datetime import datetime, timedelta, timezone

from .db import engine, DbSessionDep

app = FastAPI()

def include_routers(_app: FastAPI):
    _app.include_router(account_router)
    _app.include_router(calendar_router)
    _app.include_router(webhook_router)
    _app.include_router(atc_phraseology_router)
    
    _app.mount("/static", StaticFiles(directory="static"), name="static")
    _app.mount("/uploads", StaticFiles(directory="uploads"), name="uploads")


def init_middleware(_app: FastAPI):
    _app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


def init_sentry(dsn: str | None = None):
    if not dsn:
        return
    
    sentry_sdk.init(
        dsn=dsn,
        traces_sample_rate=1.0,
        profiles_sample_rate=1.0,
        integrations=[
            StarletteIntegration(
                transaction_style="endpoint",
                failed_request_status_codes={403, *range(500, 599)},
                http_methods_to_capture=("GET", "POST", "DELETE", "PUT", "PATCH"),
            ),
            FastApiIntegration(
                transaction_style="endpoint",
                failed_request_status_codes={403, *range(500, 599)},
                http_methods_to_capture=("GET", "POST", "DELETE", "PUT", "PATCH"),
            ),
        ],
    )

init_sentry(os.getenv("SENTRY_DSN", "https://4dc90211c554be22cb0073dcae0477f0@o4508571727495168.ingest.us.sentry.io/4508571734835200"))

include_routers(app)
init_middleware(app)


def init_admin(_app: FastAPI, _engine: AsyncEngine):
    return Admin(
        _app,
        _engine,
        base_url="/@/-_-/@/nimda/",
        authentication_backend=AdminAuthentication("secret-key"),
    )


admin = init_admin(app, engine)

admin = init_admin(app, engine)

# Configure Templates (One level up from appserver/app.py -> ../templates relative to where run? assuming run from project root)
# CWD is usually project root. templates is in ../templates relative to project root?
# Project structure:
# /opt/aqup/dashboard/reservation_calendar/ (Project Root)
#   appserver/
# /opt/aqup/dashboard/templates/ (Sibling to reservation_calendar)

# The user has templates at c:\asi_local_server\templates
# and code at c:\asi_local_server\reservation_calendar\appserver
# So from project root (reservation_calendar), templates is at ../templates
templates = Jinja2Templates(directory="../templates")

# Mount 'static' for templates if they use it (e.g. css/js in ../static or similar)
# Verify if there is a static folder for templates.
# app.mount("/static", StaticFiles(directory="../static"), name="static")


@app.get("/", response_class=HTMLResponse)
async def serve_root(request: Request, user: CurrentUserOptionalDep):
    if not user:
        return RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    
    # Render Home with user context
    return templates.TemplateResponse(
        request=request, 
        name="home.html", 
        context={
            "user": user,
            "is_instructor": False # Logic to determine instructor? For now default False
        }
    )

@app.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    return templates.TemplateResponse(request=request, name="login.html")

@app.post("/login")
async def login_form(
    request: Request,
    session: DbSessionDep,
    user_id: str = Form(...),
    password: str = Form(...)
):
    # Verify User
    stmt = select(User).where(User.username == user_id)
    result = await session.execute(stmt)
    user = result.scalar_one_or_none()

    error_context = {"request": request, "error": "Invalid credentials"}

    if not user:
        return templates.TemplateResponse("login.html", error_context, status_code=400)

    if not verify_password(password, user.hashed_password):
        return templates.TemplateResponse("login.html", error_context, status_code=400)

    # Login Success
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.username, "display_name": user.display_name, "is_host": user.is_host},
        expires_delta=access_token_expires
    )
    
    response = RedirectResponse(url="/", status_code=status.HTTP_302_FOUND)
    response.set_cookie(
        key=AUTH_TOKEN_COOKIE_NAME,
        value=access_token,
        httponly=True,
        secure=False, # Set True for Prod SSL
        samesite="lax"
    )
    return response

@app.get("/logout")
async def logout():
    response = RedirectResponse(url="/login", status_code=status.HTTP_302_FOUND)
    response.delete_cookie(AUTH_TOKEN_COOKIE_NAME)
    return response

