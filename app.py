# asi_local_server/app.py
# FastAPI LMS Backend
#
# 실행:
#   pip install fastapi uvicorn pymysql python-multipart jinja2
#   uvicorn app:app --host 127.0.0.1 --port 8000 --reload

from __future__ import annotations

import json
import re
import time
import threading
import uuid
from pathlib import Path
from typing import Any, Dict, Optional, List
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, Request, HTTPException, Depends, Form, status, WebSocket, Query
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
import pymysql
from pymysql.cursors import DictCursor

# Integration Imports
import sys
sys.path.append(os.path.join(os.path.dirname(__file__), "reservation_calendar"))

from appserver.apps.account.endpoints import router as account_router
from appserver.apps.calendar.endpoints import router as calendar_router
from appserver.apps.calendar.webhook import router as webhook_router
from appserver.db import engine as async_db_engine

import gemini_service
import sheets_service
import metar_service

# CCTV & VRS Services
from cctv_service.client import UTICClient # If used directly, otherwise just import for future
# We typically import the router from the service package if it exposes one.
# For now, we'll import it dynamically or assume vrs_service.routes exists.
from vrs_service import routes as vrs_router
from cctv_service import routes as cctv_router


# -----------------------------
# Configuration
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
# X-Plane Logs
# X-Plane Logs
XPLANE_LOG_DIR = Path(os.getenv("XPLANE_LOG_DIR", r"C:\FlightLogs"))

# DB Settings
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_USER = os.getenv("DB_USER", "aqup_app")
DB_PASS = os.getenv("DB_PASSWORD", "DBxowjd!!22")
DB_NAME = os.getenv("DB_NAME", "aqup")

APP_NAME = "AQup LMS"
APP_VERSION = "2.0.0"

# -----------------------------
# Database Pool
# -----------------------------
class DBPool:
    def __init__(self):
        self.conn = None

    def get_conn(self):
        # Simple implementation: Connect on demand or reuse if pingable
        # For production, utilize a real pool like SQLAlchemy or DBUtils
        try:
            if self.conn and self.conn.open:
                self.conn.ping(reconnect=True)
                return self.conn
        except:
            pass
        
        self.conn = pymysql.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASS,
            db=DB_NAME,
            charset="utf8mb4",
            cursorclass=DictCursor
        )
        return self.conn

db_pool = DBPool()

def get_db_cursor():
    conn = db_pool.get_conn()
    return conn.cursor()

# -----------------------------
# Auth & Session
# -----------------------------
# Simple in-memory session store for demo purposes
# In prod, use Redis or signed cookies
SESSIONS = {} 

def get_current_user(request: Request):
    session_id = request.cookies.get("session_id")
    if not session_id or session_id not in SESSIONS:
        return None
    return SESSIONS[session_id]

def require_instructor(request: Request):
    user = get_current_user(request)
    if not user:
        # If accessing root and not logged in, maybe show login or home?
        # User requested dashboard.aqup.kr -> dashboard>templates<home.html
        # Existing templates: home.html, login.html
        # If we just return home.html
        pass
    
    # User rule: posCode 'p' is Professor (Instructor)
    if str(user.get('posCode', '')).strip().lower() != 'p':
        # raise HTTPException(status_code=403, detail="Instructor access only")
        pass 
    return user




# -----------------------------
# Notes Logic (Preserved)
# -----------------------------
_PUNCT_TO_SPACE = r"""[|,:;·•/\\\t\r\n]"""
_DASHES = r"""[–—\-]+"""
_PARENS = r"""[\(\)\[\]\{\}]"""

def canonicalize(text: str) -> str:
    if not text: return ""
    t = text.strip().lower()
    t = re.sub(_PARENS, " ", t)
    t = re.sub(_DASHES, " ", t)
    t = re.sub(_PUNCT_TO_SPACE, " ", t)
    t = re.sub(r"[^a-z0-9\s]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t

def candidate_keys(item_text: str) -> List[str]:
    keys = []
    full = canonicalize(item_text)
    if full: keys.append(full)
    if "|" in item_text:
        p = [x.strip() for x in item_text.split("|") if x.strip()]
        if p:
            k = canonicalize(p[0])
            if k and k not in keys: keys.append(k)
    return keys

def normalize_phase(p: Optional[str]) -> str:
    if not p: return "UNKNOWN"
    return re.sub(r"[^A-Z0-9]+", "_", p.upper().strip())

def safe_load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with path.open("r", encoding="utf-8") as f:
            obj = json.load(f)
        if isinstance(obj, dict):
            return obj
        return {}
    except Exception:
        return {}

class NotesStore:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self._index = {}
        self._loaded = set()
        self._lock = threading.Lock()
    
    def get_explain(self, ac, ph, item):
        # Dummy logic
        return {"found": False, "explanation_text": "Content loaded from DB..."}

notes_store = NotesStore(DATA_DIR)

# -----------------------------
# App Setup
# -----------------------------
app = FastAPI(title=APP_NAME, version=APP_VERSION)

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    import traceback
    traceback.print_exc()
    return JSONResponse(
        status_code=500,
        content={"detail": f"Global Handler Error: {str(exc)}", "trace": traceback.format_exc()},
    )

# Enable CORS (Required for some fetch calls if host differs, but here same origin)
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Static Files
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

# Mount Reservation Calendar Frontend
# Need to check if dist exists, otherwise might error on startup if not built
reservation_dist = BASE_DIR / "reservation_calendar" / "frontend" / "dist"
if reservation_dist.exists():
    # 1. Mount assets separately (they are in dist/assets)
    # Using 'reservation_ui_assets' name to avoid conflict
    app.mount("/reservation-app/assets", StaticFiles(directory=reservation_dist / "assets"), name="reservation_ui_assets")

    # 2. SPA Catch-all: params: path
    @app.get("/reservation-app/{params:path}")
    async def reservation_spa(params: str):
        # Allow requests to /reservation-app (root)
        # return index.html
        return FileResponse(reservation_dist / "index.html")

    # 3. Explicit root handler just in case
    @app.get("/reservation-app")
    async def reservation_spa_root():
        return FileResponse(reservation_dist / "index.html")
else:
    print(f"[WARN] Reservation Frontend dist not found at {reservation_dist}")
    @app.get("/reservation-app")
    @app.get("/reservation-app/{rest_of_path:path}")
    def reservation_fallback(rest_of_path: str = ""):
        # Fallback implementation
        return HTMLResponse("<h1>Deployment Error: Frontend Build Not Found</h1>")



templates = Jinja2Templates(directory=BASE_DIR / "templates")

# Include Reservation Routers (At Root to match Frontend expectations)
app.include_router(account_router, tags=["Reservation Account"])
app.include_router(calendar_router, tags=["Reservation Calendar"])
app.include_router(webhook_router, tags=["Reservation Webhook"])

@app.get("/debug/init-db")
async def init_db_debug():
    """
    Manually trigger table creation for Reservation System.
    """
    from appserver.db import engine
    from sqlmodel import SQLModel
    # Ensure models are imported
    from appserver.apps.account.models import User
    from appserver.apps.calendar.models import Calendar, Booking, TimeSlot
    
    async with engine.begin() as conn:
        try:
            await conn.run_sync(SQLModel.metadata.create_all)
            return {"status": "success", "message": "Tables created successfully"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

@app.get("/debug/reset-db")
async def reset_db_debug():
    """
    Destructive: Drop and Recreate proper tables to fix Schema Mismatch (host_id int -> str)
    """
    from appserver.db import engine
    from sqlmodel import SQLModel
    # Ensure models are imported
    from appserver.apps.account.models import User
    from appserver.apps.calendar.models import Calendar, Booking, TimeSlot, BookingFile, CalendlyBooking
    from sqlalchemy import text
    
    async with engine.begin() as conn:
        try:
            # Drop tables in dependency order
            await conn.execute(text("DROP TABLE IF EXISTS booking_files"))
            await conn.execute(text("DROP TABLE IF EXISTS bookings"))
            await conn.execute(text("DROP TABLE IF EXISTS time_slots"))
            await conn.execute(text("DROP TABLE IF EXISTS calendars"))
            await conn.execute(text("DROP TABLE IF EXISTS calendly_bookings"))
            
            # Recreate
            await conn.run_sync(SQLModel.metadata.create_all)
            return {"status": "success", "message": "Tables reset successfully"}
        except Exception as e:
            return {"status": "error", "message": str(e)}

@app.get("/debug/init-timeslots")
async def init_timeslots_debug():
    """
    Initialize default time slots for all calendars.
    Creates calendar for 'admin' if it doesn't exist.
    """
    from appserver.db import engine
    from sqlalchemy import text
    import json
    
    results = []
    async with engine.begin() as conn:
        try:
            # Check if calendars exist
            result = await conn.execute(text("SELECT id, host_id FROM calendars"))
            calendars = result.fetchall()
            
            if not calendars:
                # Create calendar for admin
                await conn.execute(text("""
                    INSERT INTO calendars (host_id, title, topics, description, duration, created_at, updated_at)
                    VALUES ('admin', 'Simulator Reservation', '["General"]', 'Book a simulator session', 60, NOW(), NOW())
                """))
                result = await conn.execute(text("SELECT id, host_id FROM calendars WHERE host_id = 'admin'"))
                calendars = result.fetchall()
                results.append("Created calendar for 'admin'")
            
            for calendar_id, host_id in calendars:
                # Check existing time slots
                result = await conn.execute(text(
                    "SELECT COUNT(*) FROM time_slots WHERE calendar_id = :cal_id"
                ), {"cal_id": calendar_id})
                count = result.scalar()
                
                if count > 0:
                    results.append(f"Calendar {calendar_id} ({host_id}): already has {count} time slot(s)")
                    continue
                
                # Create default time slots (weekdays 9am-6pm)
                weekdays_json = json.dumps([0, 1, 2, 3, 4])  # Mon-Fri
                await conn.execute(text("""
                    INSERT INTO time_slots (calendar_id, start_time, end_time, weekdays, created_at, updated_at)
                    VALUES (:cal_id, '09:00:00', '18:00:00', :weekdays, NOW(), NOW())
                """), {"cal_id": calendar_id, "weekdays": weekdays_json})
                
                results.append(f"Calendar {calendar_id} ({host_id}): created time slot 09:00-18:00 (Mon-Fri)")
            
            return {"status": "success", "results": results}
        except Exception as e:
            import traceback
            return {"status": "error", "message": str(e), "trace": traceback.format_exc()}

@app.get("/debug/inspect-db")
async def inspect_db_debug():
    """
    Inspect aqupMember table columns
    """
    from appserver.db import engine
    from sqlalchemy import text
    
    async with engine.begin() as conn:
        try:
            # Try MySQL/MariaDB Describe
            result = await conn.execute(text("DESCRIBE aqupMember"))
            columns = [row[0] for row in result.fetchall()]
            return {"status": "success", "columns": columns}
        except Exception as e:
            return {"status": "error", "message": str(e)}

# Duplicate root handler removed. See View Routes below.

# -----------------------------
# Backend API Routes
# -----------------------------

@app.post("/login")
async def login(request: Request, user_id: str = Form(...), password: str = Form(...)):
    try:
        with get_db_cursor() as cur:
            sql = "SELECT userId, userName, userPassword, userAuth FROM aqupMember WHERE userId = %s"
            cur.execute(sql, (user_id,))
            user = cur.fetchone()
            
            print(f"[DEBUG LOGIN] Input: ID={user_id}, PW={password}")
            print(f"[DEBUG LOGIN] DB User: {user}")

            if user and user['userPassword'] == password: 
                sid = str(uuid.uuid4())
                SESSIONS[sid] = user
                
                resp = RedirectResponse(url="/home", status_code=303)
                resp.set_cookie(key="session_id", value=sid)
                return resp
            else:
                return templates.TemplateResponse("login.html", {
                    "request": request, "error": "Invalid Credentials"
                })
    except Exception as e:
        return templates.TemplateResponse("login.html", {
            "request": request, "error": f"DB Error: {e}"
        })

@app.get("/logout")
def logout(request: Request):
    resp = RedirectResponse(url="/login", status_code=303)
    resp.delete_cookie("session_id")
    sid = request.cookies.get("session_id")
    if sid in SESSIONS: del SESSIONS[sid]
    return resp

class BridgeLoginRequest(BaseModel):
    username: str
    display_name: str
    email: Optional[str] = None
    com_code: Optional[str] = None
    secret: str

BRIDGE_SECRET = "AQUP_BRIDGE_SECRET_2024"

@app.get("/bridge-session")
async def bridge_session(request: Request, userId: str, secret: str, redirect: str = "/home"):
    """Bridge login for JSP integration - creates LMS session and redirects with cookie."""
    if secret != BRIDGE_SECRET:
        return RedirectResponse(url="/login?error=InvalidSecret", status_code=303)
    try:
        with get_db_cursor() as cur:
            cur.execute("SELECT userId, userName, userPassword, userAuth FROM aqupMember WHERE userId = %s", (userId,))
            user = cur.fetchone()
            if user:
                sid = str(uuid.uuid4())
                SESSIONS[sid] = user
                resp = RedirectResponse(url=redirect, status_code=303)
                resp.set_cookie(key="session_id", value=sid)
                return resp
    except Exception as e:
        print(f"[BRIDGE] Error: {e}")
    return RedirectResponse(url="/login?error=BridgeFailed", status_code=303)

# Duplicate bridge-login removed. Using the one from appserver.apps.account.endpoints
# -----------------------------
# Views Routes
# -----------------------------

@app.get("/bridge-entry")
async def bridge_access(request: Request, token: str):
    """
    Landing page for JSP Bridge.
    Validates token and sets cookie, then redirects to Reservation UI.
    """
    if not token or token not in SESSIONS:
        # If token invalid, redirect to login with error
        return RedirectResponse(url="/login?error=InvalidToken", status_code=303)
    
    # Redirect to Reservation UI with Cookie
    # The Reservation React App is mounted at /reservation
    resp = RedirectResponse(url="/reservation/", status_code=303)
    resp.set_cookie(key="session_id", value=token)
    # Also set the auth_token cookie expected by Reservation App
    # In appserver/apps/account/constants.py: AUTH_TOKEN_COOKIE_NAME = "auth_token"
    # The bridge-login in app.py created a session_id.
    # We should bridge this session ID to the 'auth_token' cookie if possible
    # BUT, the React App might expect a JWT token structure from 'create_access_token'.
    # Our bridge-login returned 'sid' which is just a UUID.
    # The React app verifies the token on backend via 'CurrentUserDep'.
    # CurrentUserDep uses OAuth2PasswordBearer(tokenUrl="account/login").
    # It decodes the token. A UUID won't decode as JWT.
    
    # ISSUE: We need to generate a PROPER JWT for the Reservation App.
    # Fortunately, we imported 'create_access_token' indirectly or can import it.
    from appserver.apps.account.utils import create_access_token
    from appserver.apps.account.constants import AUTH_TOKEN_COOKIE_NAME
    
    # We need the user info from SESSIONS
    user_info = SESSIONS[token]
    
    access_token_expires = timedelta(minutes=60*24) # 1 day
    jwt_token = create_access_token(
        data={
            "sub": user_info['userId'], # username
            "display_name": user_info['userName'],
            "is_host": (str(user_info.get('userAuth','')).upper() == 'P')
        },
        expires_delta=access_token_expires
    )
    
    resp.set_cookie(
        key=AUTH_TOKEN_COOKIE_NAME,
        value=jwt_token,
        httponly=True,
        secure=True,
        samesite="lax"
    )
    
    return resp



# -----------------------------
# Views Routes
# -----------------------------

@app.get("/", response_class=HTMLResponse)
@app.get("/login", response_class=HTMLResponse)
def login_view(request: Request):
    if get_current_user(request):
        return RedirectResponse("/home")
    return templates.TemplateResponse("login.html", {"request": request})

@app.get("/home", response_class=HTMLResponse)
def home_view(request: Request):
    user = get_current_user(request)
    if not user: return RedirectResponse("/login")
    
    # User rule: posCode 'p' is Professor
    # User rule: userAuth 'p' is Professor
    pos_code = str(user.get('userAuth', '')).strip().lower()
    is_instructor = (pos_code == 'p')
    
    return templates.TemplateResponse("home.html", {
        "request": request, 
        "user": user,
        "is_instructor": is_instructor
    })

@app.get("/briefing", response_class=HTMLResponse)
def briefing_view(request: Request):
    user = get_current_user(request)
    if not user: return RedirectResponse("/login")
    return templates.TemplateResponse("briefing.html", {"request": request, "user": user})

@app.get("/debriefing", response_class=HTMLResponse)
def debriefing_view(request: Request):
    user = get_current_user(request)
    if not user: return RedirectResponse("/login")
    return templates.TemplateResponse("debriefing.html", {"request": request, "user": user})

@app.get("/logbook", response_class=HTMLResponse)
def logbook_view(request: Request):
    user = get_current_user(request)
    if not user: return RedirectResponse("/login")
    return templates.TemplateResponse("logbook.html", {"request": request, "user": user})

# -----------------------------
# Data API
# -----------------------------

@app.get("/api/me")
def api_me(request: Request):
    user = get_current_user(request)
    if not user: raise HTTPException(401)
    return {"ok": True, "user": user}

@app.get("/api/students")
def api_students(request: Request):
    # Only Instructor can see all students
    user = get_current_user(request)
    if not user: raise HTTPException(401)
    
    if str(user.get('userAuth', '')).strip().lower() != 'p':
         raise HTTPException(403, detail="Instructor access required")

    try:
        with get_db_cursor() as cur:
            # Fetch students (not professors)
            # Assuming those who are not 'p' are students
            sql = "SELECT userId, userName, userAuth FROM aqupMember WHERE userAuth != 'p'"
            cur.execute(sql)
            rows = cur.fetchall()
            return {"ok": True, "data": rows}
    except Exception as e:
        return {"ok": False, "error": str(e)}

@app.get("/api/logs")
def api_logs(request: Request):
    user = get_current_user(request)
    if not user: raise HTTPException(401)
    
    is_instructor = (str(user.get('userAuth', '')).strip().lower() == 'p')

    try:
        with get_db_cursor() as cur:
            if is_instructor:
                sql = "SELECT * FROM flight_sim ORDER BY fl_date DESC, dep_time DESC LIMIT 100"
                cur.execute(sql)
            else:
                sql = """
                    SELECT * FROM flight_sim 
                    WHERE user_id = %s 
                    ORDER BY fl_date DESC, dep_time DESC LIMIT 100
                """
                cur.execute(sql, (user['userId'],))
            
            rows = cur.fetchall()
            from datetime import date, timedelta
            for r in rows:
                if isinstance(r.get('fl_date'), date):
                    r['fl_date'] = r['fl_date'].isoformat()
                if isinstance(r.get('dep_time'), (timedelta, str)):
                    if isinstance(r['dep_time'], timedelta):
                        ts = int(r['dep_time'].total_seconds())
                        r['dep_time'] = f"{ts // 3600:02d}:{(ts % 3600) // 60:02d}:{ts % 60:02d}"
            return {"ok": True, "data": rows}
    except Exception as e:
        return {"ok": False, "error": str(e)}
        
@app.get("/api/flights/{filename}")
def get_flight_data(filename: str):
    print(f"[DEBUG] Requesting flight log: {filename}")
    print(f"[DEBUG] XPLANE_LOG_DIR: {XPLANE_LOG_DIR}, Exists: {XPLANE_LOG_DIR.exists()}")
    
    file_path = XPLANE_LOG_DIR / filename
    print(f"[DEBUG] Resolved Path: {file_path}")
    
    if not file_path.exists():
        print(f"[DEBUG] Path does not exist. Searching with glob...")
        # Maybe it's a full path in DB? check if filename exists in dir
        # For security, we should only allow reading from LOG_DIR
        # Try finding it in log dir
        possible = list(XPLANE_LOG_DIR.glob(filename))
        if not possible:
             print("[DEBUG] File not found via glob either.")
             raise HTTPException(status_code=404, detail="File not found")
        file_path = possible[0]
        print(f"[DEBUG] Found via glob: {file_path}")
        file_path = possible[0]
        
    data_points = []
    try:
        with file_path.open("r", encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    data_points.append(json.loads(line))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
        
    return {"ok": True, "data": data_points}

@app.get("/api/curriculum/acs")
def api_curriculum_acs(category: str = "helicopter_private"):
    allowed = ["helicopter_private", "helicopter_instrument", "airplane_private", "airplane_instrument"]
    if category not in allowed:
        return {"ok": False, "error": f"Invalid category: {category}"}
        
    acs_path = DATA_DIR / f"{category}.json"
    if not acs_path.exists():
        return {"ok": False, "error": "ACS data not found"}
    return {"ok": True, "data": safe_load_json(acs_path)}

class FlightAnalysisRequest(BaseModel):
    session_uuid: str
    course_name: str
    sampled_logs: str

@app.post("/api/analyze_flight")
async def analyze_flight(req: FlightAnalysisRequest):
    """
    Receives summarized logs, fetches runway info, and requests Gemini AI analysis.
    Updates the database with the result.
    """
    conn = None
    runway_info = {}
    
    try:
        conn = db_pool.get_conn()
        with conn.cursor() as cur:
            # 1. Fetch DEP/ARR airports and their runways
            # Columns are depAp, arrAp (NOT dep_location, arr_location)
            cur.execute("SELECT depAp, arrAp FROM flight_sim WHERE session_uuid = %s", (req.session_uuid,))
            locs = cur.fetchone()
            
            if locs:
                # Format might be "RKSS(GIMPO)" or just "RKSS"
                raw_dep = locs.get('depAp', '')
                raw_arr = locs.get('arrAp', '')
                
                # Extract code only (e.g., RKSS from "RKSS(GIMPO)")
                dep_code = raw_dep.split('(')[0].strip() if raw_dep else None
                arr_code = raw_arr.split('(')[0].strip() if raw_arr else None
                
                # Fetch runway info for both
                codes = [c for c in [dep_code, arr_code] if c and c != "Unknown"]
                if codes:
                    # In query needs tuple
                    format_strings = ','.join(['%s'] * len(codes))
                    cur.execute(f"SELECT ap_code, w_rwy, e_rwy FROM rwy_th_info WHERE ap_code IN ({format_strings})", tuple(codes))
                    rwy_rows = cur.fetchall()
                    for r in rwy_rows:
                        ap = r['ap_code']
                        if ap not in runway_info: runway_info[ap] = []
                        runway_info[ap].append(f"{r['w_rwy']}/{r['e_rwy']}")

        # 2. Gemini Analysis
        analysis_result = gemini_service.analyze_flight_with_gemini(
            req.sampled_logs, 
            req.course_name,
            runway_info=runway_info
        )
        
        if "error" in analysis_result:
             return {"ok": False, "error": analysis_result["error"]}

        # 3. Update Database
        with conn.cursor() as cur:
            sql = "UPDATE flight_sim SET ai_analysis = %s WHERE session_uuid = %s"
            cur.execute(sql, (json.dumps(analysis_result, ensure_ascii=False), req.session_uuid))
            conn.commit()

            # 4. Google Sheets Update
            cur.execute("SELECT * FROM flight_sim WHERE session_uuid = %s", (req.session_uuid,))
            session_data = cur.fetchone()
            if session_data:
                sheets_service.append_flight_analysis(session_data, analysis_result)

    except Exception as e:
        import traceback
        return {"ok": False, "error": f"Analysis process failed: {str(e)}", "trace": traceback.format_exc()}
    
    return {"ok": True, "ai_analysis": analysis_result}

# -----------------------------
# AI Report System API & Static
# -----------------------------

# Serve the AI Report System UI
app.mount("/ai-report", StaticFiles(directory=BASE_DIR / "AI_Report_System", html=True), name="ai_report")

# Startup Event to Ensure DB Table Exists
@app.on_event("startup")
def init_report_db():
    try:
        conn = db_pool.get_conn()
        with conn.cursor() as cur:
            # Create table if not exists
            # Using LONGTEXT for compatibility, storing JSON payload
            sql = """
            CREATE TABLE IF NOT EXISTS ai_reports (
                case_id VARCHAR(50) PRIMARY KEY,
                user_id VARCHAR(50),
                content LONGTEXT,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
            )
            """
            cur.execute(sql)
            conn.commit()
            print("Verified ai_reports table.")
    except Exception as e:
        print(f"DB Startup Error: {e}")

class ReportPacket(BaseModel):
    schema_version: Optional[str] = Field(None, alias="schema")
    meta: Optional[Dict[str, Any]] = None
    input: Optional[Dict[str, Any]] = None
    confirmations: Optional[Dict[str, Any]] = None
    quality: Optional[Dict[str, Any]] = None
    review: Optional[Dict[str, Any]] = None
    submission: Optional[Dict[str, Any]] = None
    # Flexible extra fields
    class Config:
        extra = "allow"

@app.post("/api/report/submit")
async def submit_report(packet: ReportPacket):
    """
    Saves a report draft or submission to MySQL.
    """
    data = packet.dict(by_alias=True)
    
    # Generate Case ID if not present
    if "_case_id" not in data or not data["_case_id"]:
        d = datetime.now()
        cid = f"JC-{d.strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"
        data["_case_id"] = cid
    
    case_id = data["_case_id"]
    content_json = json.dumps(data, ensure_ascii=False)
    
    # Upsert into DB
    try:
        conn = db_pool.get_conn()
        with conn.cursor() as cur:
            sql = """
            INSERT INTO ai_reports (case_id, content, updated_at) 
            VALUES (%s, %s, NOW())
            ON DUPLICATE KEY UPDATE content = %s, updated_at = NOW()
            """
            cur.execute(sql, (case_id, content_json, content_json))
            conn.commit()
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    
    return {"ok": True, "case_id": case_id, "message": "Report saved successfully."}

@app.get("/api/report/list")
async def list_reports():
    """
    Returns a list of recent reports (Case IDs).
    """
    try:
        conn = db_pool.get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT case_id, updated_at FROM ai_reports ORDER BY updated_at DESC LIMIT 20")
            rows = cur.fetchall()
            # Convert datetime to string
            results = []
            for r in rows:
                results.append({
                    "case_id": r["case_id"],
                    "updated_at": r["updated_at"].strftime("%Y-%m-%d %H:%M:%S") if r["updated_at"] else "-"
                })
            return {"ok": True, "cases": results}
    except Exception as e:
        print(f"List Error: {e}")
        return {"ok": False, "cases": [], "error": str(e)}

@app.get("/api/report/{case_id}")
async def get_report(case_id: str):
    """
    Retrieves a report by Case ID from MySQL.
    """
    try:
        conn = db_pool.get_conn()
        with conn.cursor() as cur:
            cur.execute("SELECT content FROM ai_reports WHERE case_id = %s", (case_id,))
            row = cur.fetchone()
            
            if not row:
                raise HTTPException(status_code=404, detail="Case not found")
            
            # Parse JSON content
            return json.loads(row['content'])
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")

@app.post("/api/report/{case_id}/review")
async def submit_review(case_id: str, review_data: Dict[str, Any]):
    """
    Saves the review decision to MySQL.
    """
    try:
        conn = db_pool.get_conn()
        with conn.cursor() as cur:
            # 1. Get existing report
            cur.execute("SELECT content FROM ai_reports WHERE case_id = %s", (case_id,))
            row = cur.fetchone()
            
            if not row:
                raise HTTPException(status_code=404, detail="Case not found")
            
            data = json.loads(row['content'])
            
            # 2. Update review section
            data["review"] = review_data
            data["review"]["reviewed_at"] = datetime.now().isoformat()
            
            # 3. Save back
            updated_json = json.dumps(data, ensure_ascii=False)
            cur.execute("UPDATE ai_reports SET content = %s, updated_at = NOW() WHERE case_id = %s", (updated_json, case_id))
            conn.commit()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    
    return {"ok": True, "case_id": case_id, "message": "Review saved."}

@app.post("/api/report/{case_id}/analysis")
async def save_ai_analysis(case_id: str, analysis_data: Dict[str, Any]):
    """
    Saves the AI Analysis result to the report.
    This ensures the analysis persists across page reloads.
    """
    try:
        conn = db_pool.get_conn()
        with conn.cursor() as cur:
            # 1. Get existing report
            cur.execute("SELECT content FROM ai_reports WHERE case_id = %s", (case_id,))
            row = cur.fetchone()
            
            if not row:
                raise HTTPException(status_code=404, detail="Case not found")
            
            data = json.loads(row['content'])
            
            # 2. Update ai_analysis section
            data["ai_analysis"] = analysis_data
            # Note: We might want to track when analysis was generated, but it's inside the data now.
            
            # 3. Save back
            updated_json = json.dumps(data, ensure_ascii=False)
            cur.execute("UPDATE ai_reports SET content = %s WHERE case_id = %s", (updated_json, case_id))
            conn.commit()
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Database error: {str(e)}")
    
    return {"ok": True, "case_id": case_id, "message": "Analysis saved."}

class RagRequest(BaseModel):
    query: str
    interview_data: Optional[Dict[str, Any]] = None

@app.post("/api/rag/search")
async def rag_search(req: RagRequest):
    """
    Real RAG search using Gemini Embeddings + Analysis.
    Now accepts interview_data for context-aware analysis.
    """
    try:
        # 1. Search Similar Cases
        results = gemini_service.search_safety_cases(req.query, top_k=2)
        
        # 2. Analyze Culpability (Drafting)
        ai_analysis = gemini_service.analyze_culpability(req.query, req.interview_data, results)
        
        return {
            "ok": True, 
            "results": results,
            "ai_analysis": ai_analysis
        }
    except Exception as e:
        print(f"RAG Error: {e}")
        # Fallback Mock if API fails
        return {
            "ok": False, 
            "error": str(e),
            "results": [],
             "ai_analysis": {
                "culpability_suggestion": "AI 연결 실패 (서버 오류)",
                "tem_analysis": {
                    "threats": [],
                    "errors": [],
                    "uas": [],
                    "result": "분석 불가"
                },
                "overall_synthesis": f"오류가 발생하여 분석을 완료할 수 없습니다. 상세: {str(e)}"
            }
        }

@app.get("/api/plugin/airports")
def get_plugin_airports():
    """
    Returns list of airports from DB for Flight Logger Plugin.
    Joins rwy_th_info and req_dep to get code and Korean name.
    """
    try:
        with get_db_cursor() as cur:
            sql = """
                SELECT DISTINCT r.ap_code, d.code_name 
                FROM rwy_th_info r 
                JOIN req_dep d ON r.ap_code = CONCAT(d.s_code, d.th_code)
                WHERE d.f_code='air' AND d.s_code='rk'
                ORDER BY r.ap_code ASC
            """
            cur.execute(sql)
            rows = cur.fetchall()
            
            # Format: "RKSS(김포)"
            results = []
            for r in rows:
                code = r['ap_code']
                name = r['code_name']
                display = f"{code}({name})"
                results.append(display)
            
            # If no results found (e.g. join fails), fallback or return empty
            return {"ok": True, "count": len(results), "data": results}
            
    except Exception as e:
        return {"ok": False, "error": str(e)}

# -----------------------------
# X-Plane Plugin API
# -----------------------------

class PluginLoginRequest(BaseModel):
    user_id: str
    password: str

@app.post("/api/plugin/login")
async def plugin_login(req: PluginLoginRequest):
    """
    API for X-Plane Plugin Login
    """
    try:
        with get_db_cursor() as cur:
            # Check aqupMember
            sql = "SELECT userId, userName, userPassword, userAuth, comCode FROM aqupMember WHERE userId = %s"
            cur.execute(sql, (req.user_id,))
            user = cur.fetchone()

            if user and user['userPassword'] == req.password:
                result = {
                    "ok": True,
                    "user": {
                        "userId": user['userId'],
                        "userName": user['userName'],
                        "userAuth": user['userAuth'],
                        "comCode": user.get('comCode', '')
                    }
                }

                # 교관(p)이면 같은 comCode의 학생(a) 목록도 반환
                if user['userAuth'] == 'p' and user.get('comCode'):
                    sql_students = (
                        "SELECT userId, userName FROM aqupMember "
                        "WHERE comCode = %s AND userAuth = 'a' "
                        "ORDER BY userName"
                    )
                    cur.execute(sql_students, (user['comCode'],))
                    result["students"] = cur.fetchall()

                return result
            else:
                return {"ok": False, "error": "Invalid ID or Password"}
    except Exception as e:
        return {"ok": False, "error": f"DB Error: {str(e)}"}


# -----------------------------
# Education Course API
# -----------------------------

# 개설과목 목록 (전체 또는 기관별)
@app.get("/api/edu/courses")
async def edu_courses(com_code: str = None, year: int = None, status: str = "active"):
    try:
        with get_db_cursor() as cur:
            sql = """
                SELECT c.course_id, c.com_code, c.course_type, c.course_code,
                       c.year, c.semester, c.batch_no, c.instructor_id, c.status,
                       cc.course_name, cc.course_name_en, cc.category,
                       m.userName AS instructor_name,
                       (SELECT COUNT(*) FROM edu_enrollment e WHERE e.course_id = c.course_id) AS student_count
                FROM edu_course c
                JOIN edu_course_code cc ON c.course_code = cc.course_code
                LEFT JOIN aqupMember m ON c.instructor_id = m.userId
                WHERE 1=1
            """
            params = []
            if com_code:
                sql += " AND c.com_code = %s"
                params.append(com_code)
            if year:
                sql += " AND c.year = %s"
                params.append(year)
            if status:
                sql += " AND c.status = %s"
                params.append(status)
            sql += " ORDER BY c.year DESC, c.semester DESC, cc.course_name"
            cur.execute(sql, params)
            return {"ok": True, "data": cur.fetchall()}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# 과목 코드 마스터 목록
@app.get("/api/edu/course-codes")
async def edu_course_codes(category: str = None):
    try:
        with get_db_cursor() as cur:
            sql = "SELECT * FROM edu_course_code"
            params = []
            if category:
                sql += " WHERE category = %s"
                params.append(category)
            cur.execute(sql, params)
            return {"ok": True, "data": cur.fetchall()}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# 과목 개설 (교관용)
class EduCourseCreate(BaseModel):
    com_code: str
    course_type: str = "school"
    course_code: str
    year: int
    semester: int = None
    batch_no: int = None
    instructor_id: str

@app.post("/api/edu/course")
async def edu_course_create(req: EduCourseCreate):
    try:
        with get_db_cursor() as cur:
            sql = """
                INSERT INTO edu_course (com_code, course_type, course_code, year, semester, batch_no, instructor_id)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """
            cur.execute(sql, (req.com_code, req.course_type, req.course_code,
                              req.year, req.semester, req.batch_no, req.instructor_id))
            return {"ok": True, "course_id": cur.lastrowid}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# 수강등록 (교관 배정 또는 학생 직접)
class EduEnrollRequest(BaseModel):
    course_id: int
    student_id: str
    enrolled_by: str = "student"

@app.post("/api/edu/enroll")
async def edu_enroll(req: EduEnrollRequest):
    try:
        with get_db_cursor() as cur:
            sql = """
                INSERT INTO edu_enrollment (course_id, student_id, enrolled_by)
                VALUES (%s, %s, %s)
            """
            cur.execute(sql, (req.course_id, req.student_id, req.enrolled_by))
            return {"ok": True, "id": cur.lastrowid}
    except Exception as e:
        if "Duplicate" in str(e):
            return {"ok": False, "error": "이미 등록된 학생입니다"}
        return {"ok": False, "error": str(e)}

# 일괄 수강등록 (교관이 여러 학생 한번에 배정)
class EduBulkEnrollRequest(BaseModel):
    course_id: int
    student_ids: list

@app.post("/api/edu/enroll-bulk")
async def edu_enroll_bulk(req: EduBulkEnrollRequest):
    try:
        with get_db_cursor() as cur:
            success = 0
            skipped = 0
            for sid in req.student_ids:
                try:
                    cur.execute(
                        "INSERT INTO edu_enrollment (course_id, student_id, enrolled_by) VALUES (%s, %s, 'instructor')",
                        (req.course_id, sid)
                    )
                    success += 1
                except Exception:
                    skipped += 1
            return {"ok": True, "enrolled": success, "skipped": skipped}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# 과목의 수강생 목록
@app.get("/api/edu/course/{course_id}/students")
async def edu_course_students(course_id: int):
    try:
        with get_db_cursor() as cur:
            sql = """
                SELECT e.id, e.student_id, e.enrolled_by, e.enrolled_at,
                       m.userName AS student_name
                FROM edu_enrollment e
                LEFT JOIN aqupMember m ON e.student_id = m.userId
                WHERE e.course_id = %s
                ORDER BY m.userName
            """
            cur.execute(sql, (course_id,))
            return {"ok": True, "data": cur.fetchall()}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# 과목의 주차별 커리큘럼
@app.get("/api/edu/course-subjects/{course_code}")
async def edu_course_subjects(course_code: str):
    try:
        with get_db_cursor() as cur:
            sql = """
                SELECT subject_code, week_no, subject_name, subject_name_en,
                       lesson_type, description
                FROM edu_subject_code
                WHERE course_code = %s
                ORDER BY sort_order
            """
            cur.execute(sql, (course_code,))
            return {"ok": True, "data": cur.fetchall()}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# 수강 취소
@app.delete("/api/edu/enroll/{enrollment_id}")
async def edu_unenroll(enrollment_id: int):
    try:
        with get_db_cursor() as cur:
            cur.execute("DELETE FROM edu_enrollment WHERE id = %s", (enrollment_id,))
            return {"ok": True}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# --- Plugin API: 학생의 수강과목 목록 ---
@app.get("/api/plugin/my-courses/{user_id}")
async def plugin_my_courses(user_id: str):
    try:
        with get_db_cursor() as cur:
            sql = """
                SELECT c.course_id, c.course_code, c.year, c.semester, c.batch_no,
                       cc.course_name, cc.category, c.instructor_id,
                       m.userName AS instructor_name
                FROM edu_enrollment e
                JOIN edu_course c ON e.course_id = c.course_id
                JOIN edu_course_code cc ON c.course_code = cc.course_code
                LEFT JOIN aqupMember m ON c.instructor_id = m.userId
                WHERE e.student_id = %s AND c.status = 'active'
                ORDER BY c.year DESC, c.semester DESC
            """
            cur.execute(sql, (user_id,))
            courses = cur.fetchall()

            # 각 과목의 커리큘럼도 포함
            for course in courses:
                cur.execute(
                    "SELECT subject_code, week_no, subject_name, lesson_type FROM edu_subject_code WHERE course_code = %s ORDER BY sort_order",
                    (course['course_code'],)
                )
                course['subjects'] = cur.fetchall()

            return {"ok": True, "data": courses}
    except Exception as e:
        return {"ok": False, "error": str(e)}

# --- Plugin API: 교관의 담당과목 + 수강생 ---
@app.get("/api/plugin/instructor-courses/{user_id}")
async def plugin_instructor_courses(user_id: str):
    try:
        with get_db_cursor() as cur:
            sql = """
                SELECT c.course_id, c.course_code, c.year, c.semester, c.batch_no,
                       cc.course_name, cc.category
                FROM edu_course c
                JOIN edu_course_code cc ON c.course_code = cc.course_code
                WHERE c.instructor_id = %s AND c.status = 'active'
                ORDER BY c.year DESC, c.semester DESC
            """
            cur.execute(sql, (user_id,))
            courses = cur.fetchall()

            for course in courses:
                # 수강생
                cur.execute(
                    "SELECT e.student_id, m.userName AS student_name FROM edu_enrollment e LEFT JOIN aqupMember m ON e.student_id = m.userId WHERE e.course_id = %s ORDER BY m.userName",
                    (course['course_id'],)
                )
                course['students'] = cur.fetchall()
                # 커리큘럼
                cur.execute(
                    "SELECT subject_code, week_no, subject_name, lesson_type FROM edu_subject_code WHERE course_code = %s ORDER BY sort_order",
                    (course['course_code'],)
                )
                course['subjects'] = cur.fetchall()

            return {"ok": True, "data": courses}
    except Exception as e:
        return {"ok": False, "error": str(e)}


# -----------------------------
# Flight Log Upload
# -----------------------------

class FlightLogUploadRequest(BaseModel):
    session_uuid: str
    flight_date: str
    dep_time: str
    user_id: str
    ac_type: str
    course_name: str
    dep_location: str
    arr_location: str

    # Log Data (lines of JSON)
    flight_log_lines: List[str]
    # KML Content
    kml_content: str

    # Education linkage (optional)
    course_id: int = None          # 개설 과목 ID
    subject_code: str = None       # 주차 커리큘럼 코드
    instructor_id: str = None      # 교관 ID
    
    # Optional metadata
    duration_sec: Optional[int] = 0
    
    # DB Columns
    depAP: Optional[str] = None
    arrAp: Optional[str] = None

@app.post("/api/plugin/upload_flight")
async def plugin_upload_flight(req: FlightLogUploadRequest):
    """
    API to receive flight logs from X-Plane Plugin.
    Saves files and updates DB.
    """
    try:
        # 1. Save Files
        if not XPLANE_LOG_DIR.exists():
            XPLANE_LOG_DIR.mkdir(parents=True, exist_ok=True)
            
        # Filename Generation: YYYYMMDD_Name_HHMMSS
        # Using dep_time (HH:MM:SS) -> HHMMSS
        time_str = req.dep_time.replace(":", "")
        safe_name = re.sub(r'[^a-zA-Z0-9]', '', req.user_id) # Use ID instead of Name for filename safety
        # Or better, use the submitted filename logic from plugin?
        # Let's generate a standard one here to be safe and consistent
        
        filename_base = f"{req.flight_date}_{safe_name}_{time_str}"
        
        jsonl_path = XPLANE_LOG_DIR / f"{filename_base}.jsonl"
        kml_path = XPLANE_LOG_DIR / f"{filename_base}.kml"
        
        # Write JSONL
        with open(jsonl_path, "w", encoding="utf-8") as f:
            for line in req.flight_log_lines:
                f.write(line + "\n")
                
        # Write KML
        with open(kml_path, "w", encoding="utf-8") as f:
            f.write(req.kml_content)
            
        # 2. Update/Insert DB
        # Check if session exists (maybe started earlier?) -> Currently plugin sends all at once at end?
        # The plugin code showed insert at start, update at end.
        # But for API, single upload at end is simpler/more robust for connection drops.
        # Let's assume single-shot upload for now as per 'upload_flight' name.
        
        # However, if we want real-time monitoring later, we might split start/end.
        # For this request, let's do an UPSERT or just INSERT.
        
        # Retry loop for handling Deadlocks
        max_retries = 3
        for attempt in range(max_retries):
            try:
                conn = db_pool.get_conn()
                with conn.cursor() as cur:
                    # Truncate and validate AP codes to fit DB (VARCHAR(4))
                    # Since DB schema has NOT NULL constraint, we MUST provide a value
                    d_ap_val = req.depAP
                    if not d_ap_val or not d_ap_val.strip() or d_ap_val.lower() == 'unknown' or d_ap_val.lower() == 'select':
                        # If plugin didn't provide valid code, try to extract from full location
                        if req.dep_location and '(' in req.dep_location:
                            d_ap_val = req.dep_location.split('(')[0].strip()
                        else:
                            d_ap_val = req.dep_location if req.dep_location else "UNKN"
                    
                    # Ensure 4-char ICAO code (pad or truncate)
                    d_ap_val = d_ap_val.strip().upper()[:4].ljust(4, ' ')
                    
                    a_ap_val = req.arrAp
                    if not a_ap_val or not a_ap_val.strip() or a_ap_val.lower() == 'unknown' or a_ap_val.lower() == 'select':
                        if req.arr_location and '(' in req.arr_location:
                            a_ap_val = req.arr_location.split('(')[0].strip()
                        else:
                            a_ap_val = req.arr_location if req.arr_location else "UNKN"
                    
                    # Ensure 4-char ICAO code
                    a_ap_val = a_ap_val.strip().upper()[:4].ljust(4, ' ')

                    # Atomic UPSERT to prevent race conditions
                    sql = """
                        INSERT INTO flight_sim
                        (fl_date, dep_time, user_id, ac_type, sub_id, sub_num, 
                         session_uuid, depAp, arrAp,
                         jsonl_path, kml_path, duration_sec, updated_at)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
                        ON DUPLICATE KEY UPDATE
                            jsonl_path = VALUES(jsonl_path),
                            kml_path = VALUES(kml_path),
                            duration_sec = VALUES(duration_sec),
                            depAp = VALUES(depAp),
                            arrAp = VALUES(arrAp),
                            updated_at = NOW()
                    """
                    cur.execute(sql, (
                        req.flight_date, req.dep_time, req.user_id, req.ac_type,
                        req.course_name, None, req.session_uuid,
                        d_ap_val, a_ap_val,
                        str(jsonl_path), str(kml_path), req.duration_sec
                    ))
                    conn.commit()
                # Success, break loop
                break
            except Exception as e:
                # Check for Deadlock error (1213)
                if "1213" in str(e) and attempt < max_retries - 1:
                    print(f"[WARN] Deadlock detected during upload. Retrying {attempt+1}/{max_retries}...")
                    import time
                    time.sleep(0.5) # Wait a bit before retry
                    continue
                else:
                    # Reraise other errors or if retries exhausted
                    raise e
            
        # edu_flight_log 연동 (course_id가 있을 때만)
        if req.course_id and req.subject_code:
            try:
                with get_db_cursor() as cur2:
                    cur2.execute("""
                        INSERT INTO edu_flight_log
                        (session_uuid, course_id, subject_code, student_id, instructor_id, flight_date, duration_min)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                    """, (
                        req.session_uuid, req.course_id, req.subject_code,
                        req.user_id, req.instructor_id,
                        req.flight_date,
                        round(req.duration_sec / 60, 1) if req.duration_sec else None
                    ))
            except Exception as edu_err:
                print(f"[EDU] edu_flight_log insert error: {edu_err}")

        return {"ok": True, "message": "Flight Log Saved", "path": str(jsonl_path)}

    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"ok": False, "error": str(e)}

# -----------------------------
# Weather (METAR) API
# -----------------------------

@app.get("/api/weather/metar")
async def api_weather_metar(
    type: Optional[str] = "all",
    tm: Optional[str] = None,
):
    """
    항공기상 METAR 데이터를 조회합니다.

    - type: "all" | "civilian" | "military" | "auto"
    - tm: 조회 시간 (예: "2026.02.04 21:00"), 생략 시 현재 시간
    """
    try:
        data = await metar_service.fetch_metar_by_type(airport_type=type, tm=tm)
        return {
            "ok": True,
            "count": len(data),
            "tm": tm or metar_service._format_tm(),
            "data": data,
        }
    except Exception as e:
        return {"ok": False, "error": f"METAR 조회 실패: {str(e)}"}


@app.get("/api/weather/metar/{icao}")
async def api_weather_metar_station(
    icao: str,
    tm: Optional[str] = None,
):
    """
    특정 공항의 METAR 데이터를 조회합니다.

    - icao: ICAO 공항 코드 (예: RKSO, RKSM)
    - tm: 조회 시간 (생략 시 현재 시간)
    """
    try:
        data = await metar_service.fetch_metar_station(icao, tm=tm)
        if data is None:
            return {"ok": False, "error": f"공항 '{icao}' 데이터를 찾을 수 없습니다."}
        return {"ok": True, "data": data}
    except Exception as e:
        return {"ok": False, "error": f"METAR 조회 실패: {str(e)}"}


@app.get("/api/weather/taf")
async def api_weather_taf(
    type: Optional[str] = "all",
):
    """
    항공기상 TAF 데이터를 조회합니다.

    - type: "all" | "civilian" | "military"
    """
    try:
        all_taf = await metar_service.fetch_taf_all()
        if type != "all":
            all_taf = [t for t in all_taf if t["type"] == type]
        return {
            "ok": True,
            "count": len(all_taf),
            "data": all_taf,
        }
    except Exception as e:
        return {"ok": False, "error": f"TAF 조회 실패: {str(e)}"}


@app.get("/api/weather/airports")
async def api_weather_airports():
    """
    METAR 제공 공항 목록을 반환합니다.
    """
    airports = []
    for icao, name in metar_service.AIRPORT_NAMES_KR.items():
        airports.append({
            "icao": icao,
            "name": name,
            "type": metar_service._classify_airport(icao),
        })
    return {
        "ok": True,
        "count": len(airports),
        "data": airports,
    }


# -----------------------------
# VRS Service Router
# -----------------------------
app.include_router(vrs_router.router, prefix="/api/vrs", tags=["VRS"])

# -----------------------------
# CCTV Service Router
# -----------------------------
app.include_router(cctv_router.router, prefix="/api/cctv", tags=["CCTV"])

# =============================
# Flight Control System (FCS)
# =============================
from fcs_ws_hub import fcs_hub

@app.get("/fcs", response_class=HTMLResponse)
def fcs_view(request: Request):
    return templates.TemplateResponse("fcs.html", {"request": request})

@app.on_event("startup")
async def fcs_startup():
    await fcs_hub.start()

@app.on_event("shutdown")
async def fcs_shutdown():
    await fcs_hub.stop()

# WebSocket: Station (X-Plane plugin)
@app.websocket("/ws/fcs/station")
async def ws_fcs_station(ws: WebSocket, station_id: str = Query("SIM-01")):
    await fcs_hub.handle_station(ws, station_id)

# WebSocket: Instructor (browser)
@app.websocket("/ws/fcs/instructor")
async def ws_fcs_instructor(ws: WebSocket, user_id: str = Query("")):
    await fcs_hub.handle_instructor(ws, user_id)

# REST: Get all station status
@app.get("/api/fcs/stations")
async def fcs_get_stations():
    return {"ok": True, "data": fcs_hub.get_stations_status()}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app:app", host="0.0.0.0", port=8000, reload=True)
