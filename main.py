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

from fastapi import FastAPI, Request, HTTPException, Depends, Form, status
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, Field
import pymysql
from pymysql.cursors import DictCursor

import gemini_service
import sheets_service

# -----------------------------
# Configuration
# -----------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
# X-Plane Logs
XPLANE_LOG_DIR = Path(r"C:\FlightLogs")

# DB Settings (Shared with Plugin)
DB_HOST = "203.245.44.73"
DB_PORT = 3306
DB_USER = "aamri0818"
DB_PASS = "xowjd!!22"
DB_NAME = "aamri0818"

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
        raise HTTPException(status_code=401, detail="Login required")
    
    # User rule: posCode 'p' is Professor (Instructor)
    if str(user.get('posCode', '')).strip().lower() != 'p':
        # raise HTTPException(status_code=403, detail="Instructor access only")
        # For now, maybe just return user but caller should check.
        # Strict check:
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
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")

# -----------------------------
# Backend API Routes
# -----------------------------

@app.post("/login")
async def login(request: Request, user_id: str = Form(...), password: str = Form(...)):
    try:
        with get_db_cursor() as cur:
            sql = "SELECT userId, userName, password, posCode FROM kduMember WHERE userId = %s"
            cur.execute(sql, (user_id,))
            user = cur.fetchone()
            
            if user and user['password'] == password: 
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
    pos_code = str(user.get('posCode', '')).strip().lower()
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
    
    if str(user.get('posCode', '')).strip().lower() != 'p':
         raise HTTPException(403, detail="Instructor access required")

    try:
        with get_db_cursor() as cur:
            # Fetch students (not professors)
            # Assuming those who are not 'p' are students
            sql = "SELECT userId, userName, posCode FROM kduMember WHERE posCode != 'p'"
            cur.execute(sql)
            rows = cur.fetchall()
            return {"ok": True, "data": rows}
    except Exception as e:
        return {"ok": False, "error": str(e)}

@app.get("/api/logs")
def api_logs(request: Request):
    user = get_current_user(request)
    if not user: raise HTTPException(401)
    
    is_instructor = (str(user.get('posCode', '')).strip().lower() == 'p')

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
    file_path = XPLANE_LOG_DIR / filename
    if not file_path.exists():
        # Maybe it's a full path in DB? check if filename exists in dir
        # For security, we should only allow reading from LOG_DIR
        # Try finding it in log dir
        possible = list(XPLANE_LOG_DIR.glob(filename))
        if not possible:
             raise HTTPException(status_code=404, detail="File not found")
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
            cur.execute("SELECT dep_location, arr_location FROM flight_sim WHERE session_uuid = %s", (req.session_uuid,))
            locs = cur.fetchone()
            
            if locs:
                dep_code = locs.get('dep_location')
                arr_code = locs.get('arr_location')
                
                # Fetch runway info for both
                codes = [c for c in [dep_code, arr_code] if c and c != "Unknown"]
                if codes:
                    cur.execute("SELECT ap_code, w_rwy, e_rwy FROM rwy_th_info WHERE ap_code IN %s", (codes,))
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
