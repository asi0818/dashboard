import pymysql
import os
from dotenv import load_dotenv

load_dotenv("c:/asi_local_server/reservation_calendar/.env")

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", 3307))
DB_USER = os.getenv("DB_USER", "aqup_app")
DB_PASS = os.getenv("DB_PASSWORD", "DBxowjd!!22")
DB_NAME = os.getenv("DB_NAME", "aqup")

def check_schema():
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
            print("\n--- DESCRIBE bookings ---")
            cur.execute("DESCRIBE bookings")
            for row in cur.fetchall():
                print(row)
            
            print("\n--- SAMPLE bookings ---")
            cur.execute("SELECT * FROM bookings LIMIT 5")
            for row in cur.fetchall():
                print(row)
    except Exception as e:
        print(f"Error: {e}")
    finally:
        conn.close()

if __name__ == "__main__":
    check_schema()
