"""Global configuration constants for AgentOS."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("AGENTOS_DATA_DIR", BASE_DIR / "data"))
TMP_DIR = Path(os.environ.get("AGENTOS_TMP_DIR", BASE_DIR / "tmp"))
LOG_DIR = Path(os.environ.get("AGENTOS_LOG_DIR", BASE_DIR / "logs"))

DB_PATH = str(DATA_DIR / "agentos.db")

MAX_ITERATIONS = 10
TIMEOUT_SECONDS = 120
MAX_TOKENS_PER_CALL = 4096
MAX_TOTAL_TOKENS = 50000
MAX_TOOL_OUTPUT_CHARS = 10000
TOOL_TIMEOUT_SECONDS = 30
CLONE_TIMEOUT_SECONDS = 60
MAX_REPO_SIZE_MB = 50
MAX_FILES_TO_ANALYZE = 500

OPENAI_MODEL = "gpt-4o-mini"
KEYRING_SERVICE = "agentos"
KEYRING_USERNAME = "openai_key"
ENV_KEY_NAME = "OPENAI_API_KEY"
