import pymysql
import os
import sys
from dotenv import load_dotenv

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), ".")))
load_dotenv(".env")

DB_HOST = os.getenv("DB_HOST", "203.245.44.73")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_USER = "aqup_app"
DB_PASS = "DBxowjd!!22"
DB_NAME = "aqup"

def check_db():
    print(f"Connecting to {DB_HOST}...")
    try:
        conn = pymysql.connect(
            host=DB_HOST, port=DB_PORT, user=DB_USER, password=DB_PASS, db=DB_NAME, charset='utf8mb4'
        )
        with conn.cursor() as cur:
            print("--- TABLES ---")
            cur.execute("SHOW TABLES")
            for row in cur.fetchall():
                print(row)
            
            print("--- USERS (LIMIT 1) ---")
            cur.execute("DESCRIBE usertable")
            for row in cur.fetchall():
                print(row)

        conn.close()
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    check_db()
