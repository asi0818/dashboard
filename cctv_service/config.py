import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from project root (c:\asi_local_server\.env)
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# Database Configuration
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = int(os.getenv("DB_PORT", 3306))
DB_USER = os.getenv("DB_USER", "aqup_app")
DB_PASS = os.getenv("DB_PASSWORD", "DBxowjd!!22")
DB_NAME = os.getenv("DB_NAME", "aqup")

# UTIC Configuration (www.utic.go.kr - 경찰청 도시교통정보센터)
UTIC_API_KEY = os.getenv("UTIC_API_KEY", "lZFX5eQbiOjuT9PqcNs3eCfTTXjEYbIlZ2MNl9EQxUk")

# ITS OpenAPI (openapi.its.go.kr - 전체 HLS URL 포함)
ITS_API_KEY = os.getenv("ITS_API_KEY", "")

# Directory for storing snapshots (for Stage B filtering)
SNAPSHOT_DIR = BASE_DIR / "cctv_snapshots"
if not SNAPSHOT_DIR.exists():
    SNAPSHOT_DIR.mkdir(parents=True, exist_ok=True)
