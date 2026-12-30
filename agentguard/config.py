import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

DB = Path(os.getenv("AGENTGUARD_DB", str(ROOT / "data" / "agentguard.db")))
if not DB.is_absolute():
    DB = ROOT / DB
MODE = os.getenv("AGENT_MODE", "demo").lower()
GEMINI_KEY = os.getenv("GEMINI_API_KEY", "")
from .model_id import normalize
GEMINI_MODEL = normalize(os.getenv("GEMINI_MODEL"))
MCP_TOKEN = os.getenv("MCP_INTERNAL_TOKEN", "")
MCP_HOST = os.getenv("MCP_HOST", "127.0.0.1")
MCP_PORT = int(os.getenv("MCP_PORT", "8001"))
MCP_URL = os.getenv("MCP_URL", f"http://127.0.0.1:{MCP_PORT}/mcp")
API_HOST = os.getenv("API_HOST", "127.0.0.1")
API_PORT = int(os.getenv("API_PORT", "8000"))
# Recruiter login is opt-in; only enable in a standalone fictional sandbox.
PUBLIC_DEMO_ENABLED = os.getenv("PUBLIC_DEMO_ENABLED", "false").strip().lower() in ("1", "true", "yes")
