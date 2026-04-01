import pymysql
import os
from pathlib import Path

# DB Settings from check_db.py which works
DB_HOST = "203.245.44.73"
DB_PORT = 3306
DB_USER = "aamri0818"
DB_PASS = "xowjd!!22"
DB_NAME = "aamri0818"

XPLANE_LOG_DIR = Path(os.getenv("XPLANE_LOG_DIR", r"C:\FlightLogs"))

def check_db():
    print(f"Connecting to {DB_NAME} at {DB_HOST}...")
    try:
        conn = pymysql.connect(
            host=DB_HOST, port=DB_PORT,
            user=DB_USER, password=DB_PASS,
            db=DB_NAME,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor
        )
    except Exception as e:
        print(f"Connection failed: {e}")
        return

    try:
        with conn.cursor() as cur:
            # Check the SPECIFIC file seen in screenshot if possible or just recent ones
            # Screenshot had "2025-12-26/16:02/R22" which corresponds to "20251226___160213.jsonl" likely
            
            print("--- Checking recent 5 flight_sim records ---")
            cur.execute("SELECT fl_date, dep_time, jsonl_path FROM flight_sim ORDER BY fl_date DESC, dep_time DESC LIMIT 5")
            rows = cur.fetchall()
            
            if not rows:
                print("No records found in flight_sim.")
                return

            for row in rows:
                path_str = row.get('jsonl_path')
                print(f"DB Record: Date={row['fl_date']}, Time={row['dep_time']}, Path={path_str}")
                
                if not path_str:
                    print("  [ERROR] jsonl_path is empty!")
                    continue
                    
                # Extraction logic from dashboard.js / app.py
                # dashboard.js: const filename = log.jsonl_path ? log.jsonl_path.split(/[\\/]/).pop() : "unknown";
                # app.py: filename argument
                
                filename = Path(path_str).name
                print(f"  Extracted Filename: {filename}")
                
                expected_path = XPLANE_LOG_DIR / filename
                if expected_path.exists():
                    print(f"  [OK] File exists at {expected_path}")
                    # Try reading it to be sure
                    try:
                        with open(expected_path, 'r', encoding='utf-8') as f:
                            first_char = f.read(1)
                            if not first_char:
                                print("  [WARN] File is empty!")
                            else:
                                print("  [OK] File is readable")
                    except Exception as e:
                        print(f"  [ERROR] File cannot be read: {e}")
                else:
                    print(f"  [MISSING] File NOT found at {expected_path}")
                
                # Also check file size
                if expected_path.exists():
                     print(f"  File Size: {expected_path.stat().st_size} bytes")

    finally:
        conn.close()

if __name__ == "__main__":
    check_db()
