import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = Path(os.getenv("AGENT_DB_PATH", str(DATA_DIR / "app.db")))
DATABASE_URL = f"sqlite:///{DB_PATH.as_posix()}"

LLM_API_KEY = os.getenv("LLM_API_KEY", "").strip()
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").strip()
LLM_MODEL = os.getenv("LLM_MODEL", "gpt-4o-mini").strip()

AUTO_APPROVE_LIMIT = float(os.getenv("AUTO_APPROVE_LIMIT", "1000"))
REFUND_WINDOW_DAYS = int(os.getenv("REFUND_WINDOW_DAYS", "7"))

ACTIVE_REFUND_STATUSES = {"PENDING_REVIEW", "APPROVED", "COMPLETED"}
