import asyncio
import sys
import os
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text
from dotenv import load_dotenv

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "3306")
DB_USER = os.getenv("DB_USER", "aqup_app")
DB_PASSWORD = os.getenv("DB_PASSWORD", "DBxowjd!!22")
DB_NAME = os.getenv("DB_NAME", "aqup")

DSN = f"mysql+aiomysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"

async def update_password(username, new_password):
    engine = create_async_engine(DSN)
    async with engine.begin() as conn:
        # aqupMember 테이블 사용, 컬럼명 userId
        result = await conn.execute(text("SELECT userId, userName FROM aqupMember WHERE userId = :u"), {"u": username})
        user = result.fetchone()
        
        if not user:
            print(f"❌ 에러: 사용자 '{username}'를 찾을 수 없습니다.")
            return

        print(f"✅ 사용자 찾음: {user.userName} (ID: {user.userId})")
        
        print("💡 비밀번호를 업데이트하지 않습니다. 모델 수정만으로도 해결될 수 있습니다.")
        print("   이제 App에서 aqupMember 테이블을 바라보므로, 기존 비밀번호로 로그인 될 것입니다.")
        print("   만약 그래도 안되면 그때 업데이트 하세요.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("사용법: python3 fix_password.py <아이디>")
        sys.exit(1)
    
    username = sys.argv[1]
    asyncio.run(update_password(username, ""))
