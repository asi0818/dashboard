import pymysql
import os
from dotenv import load_dotenv

# Load env from reservation_calendar/.env
load_dotenv("c:/asi_local_server/reservation_calendar/.env")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_USER = os.getenv("DB_USER", "aqup_app")
DB_PASS = os.getenv("DB_PASSWORD", "DBxowjd!!22")
DB_NAME = os.getenv("DB_NAME", "aqup")

def check_data():
    print(f"Connecting to {DB_HOST}:{DB_PORT} ({DB_USER})...")
    conn = pymysql.connect(
        host=DB_HOST, port=DB_PORT,
        user=DB_USER, password=DB_PASS,
        db=DB_NAME,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor
    )
    try:
        with conn.cursor() as cur:
            print("\n--- Users (Host Candidates) ---")
            cur.execute("SELECT id, username, display_name FROM users LIMIT 5")
            users = cur.fetchall()
            for u in users:
                print(u)
            
            print("\n--- Calendars ---")
            cur.execute("SELECT id, host_id, description FROM calendars")
            calendars = cur.fetchall()
            for c in calendars:
                print(c)
                
                # Check TimeSlots for this calendar
                print(f"  > Checking TimeSlots for Calendar {c['id']}...")
                cur.execute("SELECT id, start_time, end_time, weekdays FROM time_slots WHERE calendar_id = %s", (c['id'],))
                slots = cur.fetchall()
                if slots:
                    for s in slots:
                        print(f"    - Slot: {s['start_time']} ~ {s['end_time']} (Days: {s['weekdays']})")
                else:
                    print("    - No TimeSlots found!")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    check_data()
