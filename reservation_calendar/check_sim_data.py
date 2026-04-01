from sqlalchemy import create_engine, text
from urllib.parse import quote_plus

# Encode password
password = quote_plus("DBxowjd!!22")
DATABASE_URL = f"mysql+pymysql://aqup_app:{password}@127.0.0.1:3307/aqup"

engine = create_engine(DATABASE_URL)

try:
    with engine.connect() as conn:
        print("--- simRegist Data ---")
        result = conn.execute(text("SELECT id, comCode, sim_format, sim_class, sim_status, user_id FROM simRegist"))
        rows = result.fetchall()
        if not rows:
            print("No rows in simRegist.")
        for row in rows:
            print(row)

        print("\n--- aqupMember Data (Limit 5) ---")
        result = conn.execute(text("SELECT userId, comCode FROM aqupMember LIMIT 5"))
        for row in result.fetchall():
            print(row)

except Exception as e:
    print(f"Error: {e}")
