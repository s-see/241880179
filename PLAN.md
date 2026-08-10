# AgentOS 多智能体工作台 Implementation Plan

**Goal:** Build a multi-agent workbench where users submit a public Git repo URL and three hand-coded agents (code review, documentation, dependency audit) autonomously analyze it in parallel via a ReAct loop, producing a unified report.

**Architecture:** FastAPI backend with a hand-coded agent kernel (BaseAgent ReAct loop + ToolRegistry + Guardrails + MockLLM for testing). Three agents run in parallel via asyncio.gather. React + Open Design frontend with WebSocket real-time updates. SQLite persistence. Docker deployment to Render.

**Tech Stack:** Python 3.12, FastAPI, openai SDK, keyring, python-dotenv, structlog, pytest, SQLite, React 18, Vite, TypeScript, Open Design, Docker, Render, GitLab CI.

## Global Constraints

- Python 3.12+, Node.js 20+ (build only)
- `MAX_ITERATIONS = 10`, `TIMEOUT_SECONDS = 120`, `MAX_TOKENS_PER_CALL = 4096`
- API Key never hardcoded, never committed, never logged in plaintext
- Dual credential storage: keyring (Windows Credential Manager) + .env (python-dotenv)
- All agent kernel code hand-written — no LangChain/LlamaIndex/autogen
- MockLLM must enable 100% deterministic unit tests without real LLM
- Test coverage ≥ 80% on core modules
- `.gitlab-ci.yml` must contain a job named `unit-test`
- Frontend uses Open Design design system

## File Structure

```
agentos/
├── __init__.py
├── config.py                     # Configuration constants
├── core/
│   ├── __init__.py
│   ├── llm_client.py             # LLMClient ABC, OpenAIClient, MockLLM
│   ├── tool_registry.py          # ToolRegistry, ToolDef, ToolCall, ToolResult
│   ├── guardrails.py             # Guardrails, GuardrailResult
│   ├── base_agent.py             # BaseAgent, AgentResult, TaskContext
│   └── orchestrator.py           # AgentOrchestrator, TaskResult
├── agents/
│   ├── __init__.py
│   ├── code_review.py            # CodeReviewAgent
│   ├── documentation.py          # DocumentationAgent
│   └── dependency.py             # DependencyAgent
├── tools/
│   ├── __init__.py
│   ├── file_tools.py             # list_files, read_file, search_code, analyze_structure
│   ├── package_tools.py          # check_package
│   └── web_tools.py              # search_web
├── credentials/
│   ├── __init__.py
│   └── manager.py                # CredentialManager
├── storage/
│   ├── __init__.py
│   ├── models.py                 # Task, AgentRun, Message, ToolCall dataclasses
│   └── database.py               # Database class (SQLite)
└── api/
    ├── __init__.py
    └── app.py                    # FastAPI app + REST + WebSocket

tests/
├── __init__.py
├── conftest.py                   # Shared fixtures
├── core/
│   ├── test_llm_client.py
│   ├── test_tool_registry.py
│   ├── test_guardrails.py
│   ├── test_base_agent.py
│   └── test_orchestrator.py
├── agents/
│   ├── test_code_review.py
│   ├── test_documentation.py
│   └── test_dependency.py
├── tools/
│   ├── test_file_tools.py
│   ├── test_package_tools.py
│   └── test_web_tools.py
├── credentials/
│   └── test_manager.py
├── storage/
│   └── test_database.py
└── api/
    └── test_api.py

frontend/
├── package.json
├── vite.config.ts
├── tsconfig.json
├── index.html
└── src/
    ├── main.tsx
    ├── App.tsx
    ├── types/index.ts
    ├── api/client.ts
    ├── hooks/useWebSocket.ts
    └── components/
        ├── RepoInput.tsx
        ├── TaskDetail.tsx
        ├── AgentCard.tsx
        ├── ReportView.tsx
        └── CredentialManager.tsx

Dockerfile
.gitlab-ci.yml
.gitignore
Makefile
requirements.txt
README.md
```

## Dependency Graph

```
Phase 1 (parallel): T1 ──┐  T2 ──┐  T3 ──┐
                         │       │       │
Phase 2 (sequential):    │       │       │
  T4 (LLMClient) ────────┤       │       │
  T5 (ToolRegistry) ─────┤       │       │
  T6 (Guardrails) ───────┤       │       │
  T7 (BaseAgent) ────────┘       │       │
         │                       │       │
Phase 3 (parallel):              │       │
  T8 (File tools) ───────────────┘       │
  T9 (Package+Web tools) ────────────────┘
         │
Phase 4 (parallel, depends on T7+T8+T9):
  T10 (CodeReviewAgent)
  T11 (DocumentationAgent)
  T12 (DependencyAgent)
         │
Phase 5: T13 (Orchestrator, depends on T10-T12)
         │
Phase 6: T14 (REST API) → T15 (WebSocket)  [depends on T13, T3]
         │
Phase 7: T16 (Frontend scaffold) → T17 (Frontend components)  [depends on T14-T15]
         │
Phase 8 (parallel): T18 (Dockerfile)  T19 (.gitlab-ci.yml)
         │
Phase 9: T20 (README)  T21 (Render deploy)
```

---

### Task 1: Project Scaffolding & Configuration

**Files:**
- Create: `agentos/__init__.py`
- Create: `agentos/config.py`
- Create: `requirements.txt`
- Create: `.gitignore`
- Create: `Makefile`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`

**Interfaces:**
- Produces: `agentos.config.MAX_ITERATIONS`, `TIMEOUT_SECONDS`, `MAX_TOKENS_PER_CALL`, `MAX_TOTAL_TOKENS`, `DB_PATH`, `TMP_DIR`, `LOG_DIR`

- [ ] **Step 1: Write the failing test**

```python
# tests/test_config.py
from agentos.config import MAX_ITERATIONS, TIMEOUT_SECONDS, MAX_TOKENS_PER_CALL, DB_PATH

def test_config_constants_exist():
    assert MAX_ITERATIONS == 10
    assert TIMEOUT_SECONDS == 120
    assert MAX_TOKENS_PER_CALL == 4096
    assert DB_PATH.endswith("agentos.db")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_config.py -v`
Expected: FAIL with `ModuleNotFoundError: No module named 'agentos'`

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/__init__.py
"""AgentOS multi-agent workbench."""
__version__ = "0.1.0"
```

```python
# agentos/config.py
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
```

```text
# requirements.txt
fastapi>=0.110.0
uvicorn[standard]>=0.27.0
openai>=1.12.0
python-dotenv>=1.0.0
keyring>=24.0.0
structlog>=24.1.0
httpx>=0.27.0
pytest>=8.0.0
pytest-asyncio>=0.23.0
pytest-cov>=4.1.0
```

```text
# .gitignore
__pycache__/
*.pyc
.env
data/
tmp/
logs/
*.db
.venv/
node_modules/
frontend/dist/
.pytest_cache/
htmlcov/
.coverage
```

```makefile
# Makefile
.PHONY: test test-cov run lint

test:
	pytest tests/ -v

test-cov:
	pytest tests/ --cov=agentos --cov-report=term-missing --cov-fail-under=80

run:
	uvicorn agentos.api.app:app --reload --port 8000

lint:
	python -m py_compile agentos/*.py agentos/**/*.py
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_config.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/__init__.py agentos/config.py requirements.txt .gitignore Makefile tests/__init__.py tests/test_config.py
git commit -m "feat: project scaffolding and configuration"
```

---

### Task 2: Data Models

**Files:**
- Create: `agentos/storage/__init__.py`
- Create: `agentos/storage/models.py`
- Test: `tests/storage/__init__.py`, `tests/storage/test_models.py`

**Interfaces:**
- Produces: `Task`, `AgentRun`, `Message`, `ToolCallRecord` dataclasses with fields defined in SPEC §6

- [ ] **Step 1: Write the failing test**

```python
# tests/storage/test_models.py
from agentos.storage.models import Task, AgentRun, Message, ToolCallRecord
from datetime import datetime

def test_task_creation():
    task = Task(id="t1", repo_url="https://github.com/x/y", agent_types=["code_review"])
    assert task.id == "t1"
    assert task.status == "pending"
    assert task.created_at is not None
    assert task.completed_at is None
    assert task.error is None
    assert task.result is None

def test_agent_run_creation():
    run = AgentRun(id="r1", task_id="t1", agent_type="code_review")
    assert run.status == "pending"
    assert run.iterations == 0
    assert run.final_report is None

def test_message_creation():
    msg = Message(id="m1", agent_run_id="r1", role="system", content="hello", iteration=0)
    assert msg.role == "system"
    assert msg.content == "hello"

def test_tool_call_record_creation():
    tc = ToolCallRecord(id="tc1", message_id="m1", tool_name="read_file", input={"path": "a.py"})
    assert tc.tool_name == "read_file"
    assert tc.success is False
    assert tc.output is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/storage/test_models.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/storage/__init__.py
```

```python
# agentos/storage/models.py
"""Data models for AgentOS persistence."""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
import uuid


def _uuid() -> str:
    return str(uuid.uuid4())


@dataclass
class Task:
    id: str = field(default_factory=_uuid)
    repo_url: str = ""
    agent_types: list = field(default_factory=list)
    status: str = "pending"  # pending | running | completed | failed
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    error: Optional[str] = None
    result: Optional[str] = None  # JSON string of TaskResult


@dataclass
class AgentRun:
    id: str = field(default_factory=_uuid)
    task_id: str = ""
    agent_type: str = ""  # code_review | documentation | dependency
    status: str = "pending"  # pending | running | done | failed | timeout | guardrail_violation
    iterations: int = 0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    final_report: Optional[str] = None
    error: Optional[str] = None
    guardrail_log: Optional[str] = None  # JSON string


@dataclass
class Message:
    id: str = field(default_factory=_uuid)
    agent_run_id: str = ""
    role: str = ""  # system | user | assistant | tool
    content: str = ""
    iteration: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class ToolCallRecord:
    id: str = field(default_factory=_uuid)
    message_id: str = ""
    tool_name: str = ""
    input: dict = field(default_factory=dict)
    output: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    duration_ms: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/storage/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/storage/ tests/storage/
git commit -m "feat: data models for Task, AgentRun, Message, ToolCallRecord"
```

---

### Task 3: SQLite Database Layer

**Files:**
- Create: `agentos/storage/database.py`
- Test: `tests/storage/test_database.py`

**Interfaces:**
- Consumes: `agentos.storage.models.Task`, `AgentRun`, `Message`, `ToolCallRecord`, `agentos.config.DB_PATH`
- Produces: `Database` class with methods: `init()`, `create_task(task)`, `get_task(id)`, `update_task(task)`, `create_agent_run(run)`, `get_agent_run(id)`, `update_agent_run(run)`, `get_runs_for_task(task_id)`, `create_message(msg)`, `create_tool_call(tc)`, `get_messages_for_run(run_id)`

- [ ] **Step 1: Write the failing test**

```python
# tests/storage/test_database.py
import tempfile, os
from agentos.storage.database import Database
from agentos.storage.models import Task, AgentRun, Message, ToolCallRecord

def _make_db():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(path)
    db.init()
    return db, path

def test_create_and_get_task():
    db, path = _make_db()
    task = Task(repo_url="https://github.com/x/y", agent_types=["code_review"])
    db.create_task(task)
    fetched = db.get_task(task.id)
    assert fetched.repo_url == "https://github.com/x/y"
    assert fetched.status == "pending"
    os.unlink(path)

def test_update_task_status():
    db, path = _make_db()
    task = Task(repo_url="https://github.com/x/y", agent_types=["code_review"])
    db.create_task(task)
    task.status = "running"
    db.update_task(task)
    fetched = db.get_task(task.id)
    assert fetched.status == "running"
    os.unlink(path)

def test_create_and_get_agent_run():
    db, path = _make_db()
    task = Task(repo_url="u", agent_types=["code_review"])
    db.create_task(task)
    run = AgentRun(task_id=task.id, agent_type="code_review")
    db.create_agent_run(run)
    fetched = db.get_agent_run(run.id)
    assert fetched.agent_type == "code_review"
    runs = db.get_runs_for_task(task.id)
    assert len(runs) == 1
    os.unlink(path)

def test_create_message_and_tool_call():
    db, path = _make_db()
    task = Task(repo_url="u", agent_types=["code_review"])
    db.create_task(task)
    run = AgentRun(task_id=task.id, agent_type="code_review")
    db.create_agent_run(run)
    msg = Message(agent_run_id=run.id, role="assistant", content="thinking", iteration=1)
    db.create_message(msg)
    tc = ToolCallRecord(message_id=msg.id, tool_name="read_file", input={"path": "a.py"})
    db.create_tool_call(tc)
    msgs = db.get_messages_for_run(run.id)
    assert len(msgs) == 1
    assert msgs[0].content == "thinking"
    os.unlink(path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/storage/test_database.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/storage/database.py
"""SQLite persistence layer for AgentOS."""
import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

from agentos.storage.models import Task, AgentRun, Message, ToolCallRecord


def _dt(s: Optional[str]) -> Optional[datetime]:
    return datetime.fromisoformat(s) if s else None


class Database:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._conn = None

    def _connect(self) -> sqlite3.Connection:
        if self._conn is None:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(self.db_path)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def init(self):
        conn = self._connect()
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                repo_url TEXT NOT NULL,
                agent_types TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                created_at TEXT NOT NULL,
                completed_at TEXT,
                error TEXT,
                result TEXT
            );
            CREATE TABLE IF NOT EXISTS agent_runs (
                id TEXT PRIMARY KEY,
                task_id TEXT NOT NULL REFERENCES tasks(id),
                agent_type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                iterations INTEGER DEFAULT 0,
                started_at TEXT,
                completed_at TEXT,
                final_report TEXT,
                error TEXT,
                guardrail_log TEXT
            );
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                agent_run_id TEXT NOT NULL REFERENCES agent_runs(id),
                role TEXT NOT NULL,
                content TEXT NOT NULL,
                iteration INTEGER NOT NULL,
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tool_calls (
                id TEXT PRIMARY KEY,
                message_id TEXT NOT NULL REFERENCES messages(id),
                tool_name TEXT NOT NULL,
                input TEXT NOT NULL,
                output TEXT,
                success BOOLEAN NOT NULL,
                error TEXT,
                duration_ms INTEGER,
                created_at TEXT NOT NULL
            );
        """)
        conn.commit()

    def create_task(self, task: Task):
        conn = self._connect()
        conn.execute(
            "INSERT INTO tasks (id, repo_url, agent_types, status, created_at) VALUES (?,?,?,?,?)",
            (task.id, task.repo_url, json.dumps(task.agent_types), task.status, task.created_at.isoformat()),
        )
        conn.commit()

    def get_task(self, task_id: str) -> Optional[Task]:
        conn = self._connect()
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        if not row:
            return None
        return Task(
            id=row["id"], repo_url=row["repo_url"],
            agent_types=json.loads(row["agent_types"]),
            status=row["status"], created_at=_dt(row["created_at"]),
            completed_at=_dt(row["completed_at"]), error=row["error"], result=row["result"],
        )

    def update_task(self, task: Task):
        conn = self._connect()
        conn.execute(
            "UPDATE tasks SET status=?, completed_at=?, error=?, result=? WHERE id=?",
            (task.status, task.completed_at.isoformat() if task.completed_at else None,
             task.error, task.result, task.id),
        )
        conn.commit()

    def create_agent_run(self, run: AgentRun):
        conn = self._connect()
        conn.execute(
            "INSERT INTO agent_runs (id, task_id, agent_type, status, iterations, started_at) VALUES (?,?,?,?,?,?)",
            (run.id, run.task_id, run.agent_type, run.status, run.iterations,
             run.started_at.isoformat() if run.started_at else None),
        )
        conn.commit()

    def get_agent_run(self, run_id: str) -> Optional[AgentRun]:
        conn = self._connect()
        row = conn.execute("SELECT * FROM agent_runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            return None
        return AgentRun(
            id=row["id"], task_id=row["task_id"], agent_type=row["agent_type"],
            status=row["status"], iterations=row["iterations"],
            started_at=_dt(row["started_at"]), completed_at=_dt(row["completed_at"]),
            final_report=row["final_report"], error=row["error"], guardrail_log=row["guardrail_log"],
        )

    def update_agent_run(self, run: AgentRun):
        conn = self._connect()
        conn.execute(
            "UPDATE agent_runs SET status=?, iterations=?, completed_at=?, final_report=?, error=?, guardrail_log=? WHERE id=?",
            (run.status, run.iterations,
             run.completed_at.isoformat() if run.completed_at else None,
             run.final_report, run.error, run.guardrail_log, run.id),
        )
        conn.commit()

    def get_runs_for_task(self, task_id: str) -> list:
        conn = self._connect()
        rows = conn.execute("SELECT * FROM agent_runs WHERE task_id=?", (task_id,)).fetchall()
        return [self.get_agent_run(r["id"]) for r in rows]

    def create_message(self, msg: Message):
        conn = self._connect()
        conn.execute(
            "INSERT INTO messages (id, agent_run_id, role, content, iteration, created_at) VALUES (?,?,?,?,?,?)",
            (msg.id, msg.agent_run_id, msg.role, msg.content, msg.iteration, msg.created_at.isoformat()),
        )
        conn.commit()

    def create_tool_call(self, tc: ToolCallRecord):
        conn = self._connect()
        conn.execute(
            "INSERT INTO tool_calls (id, message_id, tool_name, input, output, success, error, duration_ms, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
            (tc.id, tc.message_id, tc.tool_name, json.dumps(tc.input), tc.output, tc.success,
             tc.error, tc.duration_ms, tc.created_at.isoformat()),
        )
        conn.commit()

    def get_messages_for_run(self, run_id: str) -> list:
        conn = self._connect()
        rows = conn.execute("SELECT * FROM messages WHERE agent_run_id=? ORDER BY iteration", (run_id,)).fetchall()
        return [Message(id=r["id"], agent_run_id=r["agent_run_id"], role=r["role"],
                        content=r["content"], iteration=r["iteration"], created_at=_dt(r["created_at"])) for r in rows]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/storage/test_database.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/storage/database.py tests/storage/test_database.py
git commit -m "feat: SQLite database layer with CRUD for all entities"
```

---

### Task 4: CredentialManager

**Files:**
- Create: `agentos/credentials/__init__.py`
- Create: `agentos/credentials/manager.py`
- Test: `tests/credentials/__init__.py`, `tests/credentials/test_manager.py`

**Interfaces:**
- Consumes: `agentos.config.KEYRING_SERVICE`, `KEYRING_USERNAME`, `ENV_KEY_NAME`
- Produces: `CredentialManager` class with methods: `setup(key: str)`, `status() -> str`, `update(old_key, new_key)`, `clear()`, `get_key() -> Optional[str]`

- [ ] **Step 1: Write the failing test**

```python
# tests/credentials/test_manager.py
import tempfile, os
from unittest.mock import patch, MagicMock
from agentos.credentials.manager import CredentialManager

def _make_mgr(tmpdir):
    env_path = os.path.join(tmpdir, ".env")
    mgr = CredentialManager(env_path=env_path, keyring_backend=MagicMock())
    return mgr, env_path

def test_setup_writes_to_keyring_and_env():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.setup("sk-test123456789012345678")
    assert mgr.keyring_backend.set_password.called
    with open(env_path) as f:
        assert "OPENAI_API_KEY=sk-test123456789012345678" in f.read()

def test_status_configured():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = "sk-test123456789012345678"
    status = mgr.status()
    assert "configured" in status
    assert "sk-" in status
    assert "****" in status
    assert "12345678" not in status  # no plaintext beyond mask

def test_status_not_configured():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = None
    status = mgr.status()
    assert "not_configured" in status

def test_clear_removes_from_both():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.setup("sk-test123456789012345678")
    mgr.clear()
    assert mgr.keyring_backend.delete_password.called
    with open(env_path) as f:
        assert "OPENAI_API_KEY" not in f.read()

def test_get_key_prefers_keyring():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = "sk-from-keyring12345678"
    key = mgr.get_key()
    assert key == "sk-from-keyring12345678"

def test_get_key_falls_back_to_env():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    mgr.keyring_backend.get_password.return_value = None
    mgr.setup("sk-from-env12345678901234")
    mgr.keyring_backend.get_password.return_value = None  # simulate keyring empty
    key = mgr.get_key()
    assert key == "sk-from-env12345678901234"

def test_setup_rejects_invalid_key():
    tmpdir = tempfile.mkdtemp()
    mgr, env_path = _make_mgr(tmpdir)
    import pytest
    with pytest.raises(ValueError):
        mgr.setup("invalid-key")
    assert not mgr.keyring_backend.set_password.called
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/credentials/test_manager.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/credentials/__init__.py
```

```python
# agentos/credentials/manager.py
"""Credential manager with dual storage: keyring + .env."""
import os
from pathlib import Path
from typing import Optional

import keyring
from dotenv import load_dotenv

from agentos.config import KEYRING_SERVICE, KEYRING_USERNAME, ENV_KEY_NAME


def _mask(key: str) -> str:
    if len(key) <= 8:
        return "****"
    return key[:3] + "****" + key[-4:]


class CredentialManager:
    def __init__(self, env_path: str = ".env", keyring_backend=None):
        self.env_path = Path(env_path)
        self.keyring_backend = keyring_backend or keyring

    def _validate(self, key: str) -> bool:
        return key.startswith("sk-") and len(key) >= 20

    def setup(self, key: str):
        if not self._validate(key):
            raise ValueError("Invalid API key format: must start with 'sk-' and be at least 20 chars")
        self.keyring_backend.set_password(KEYRING_SERVICE, KEYRING_USERNAME, key)
        self._write_env(key)

    def _write_env(self, key: str):
        self.env_path.parent.mkdir(parents=True, exist_ok=True)
        lines = []
        if self.env_path.exists():
            with open(self.env_path) as f:
                lines = [l for l in f.readlines() if not l.startswith(f"{ENV_KEY_NAME}=")]
        lines.append(f"{ENV_KEY_NAME}={key}\n")
        with open(self.env_path, "w") as f:
            f.writelines(lines)
        try:
            os.chmod(self.env_path, 0o600)
        except OSError:
            pass  # Windows may not support chmod

    def status(self) -> str:
        key = self.keyring_backend.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        if key:
            return f"OpenAI API Key: configured ({_mask(key)})"
        if self.env_path.exists():
            load_dotenv(self.env_path)
            key = os.environ.get(ENV_KEY_NAME)
            if key:
                return f"OpenAI API Key: configured ({_mask(key)}) [env-only, recommend migrate to keyring]"
        return "OpenAI API Key: not_configured"

    def update(self, old_key: str, new_key: str):
        current = self.get_key()
        if current != old_key:
            raise ValueError("Old key does not match current key")
        if not self._validate(new_key):
            raise ValueError("Invalid new key format")
        self.setup(new_key)

    def clear(self):
        try:
            self.keyring_backend.delete_password(KEYRING_SERVICE, KEYRING_USERNAME)
        except Exception:
            pass
        if self.env_path.exists():
            with open(self.env_path) as f:
                lines = [l for l in f.readlines() if not l.startswith(f"{ENV_KEY_NAME}=")]
            with open(self.env_path, "w") as f:
                f.writelines(lines)

    def get_key(self) -> Optional[str]:
        key = self.keyring_backend.get_password(KEYRING_SERVICE, KEYRING_USERNAME)
        if key:
            return key
        if self.env_path.exists():
            load_dotenv(self.env_path)
            return os.environ.get(ENV_KEY_NAME)
        return None
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/credentials/test_manager.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/credentials/ tests/credentials/
git commit -m "feat: CredentialManager with dual keyring + .env storage"
```

---

### Task 5: LLMClient + MockLLM

**Files:**
- Create: `agentos/core/__init__.py`
- Create: `agentos/core/llm_client.py`
- Test: `tests/core/__init__.py`, `tests/core/test_llm_client.py`

**Interfaces:**
- Produces: `LLMResponse` dataclass (`content: str`, `tool_calls: list[dict]`, `has_tool_call: bool`), `LLMClient` ABC (`chat(messages, tools) -> LLMResponse`), `OpenAIClient`, `MockLLM`

- [ ] **Step 1: Write the failing test**

```python
# tests/core/test_llm_client.py
from agentos.core.llm_client import MockLLM, LLMResponse

def test_mock_llm_returns_scripted_response():
    mock = MockLLM()
    mock.add_response(LLMResponse(content="hello", tool_calls=[]))
    resp = mock.chat(messages=[{"role": "user", "content": "hi"}], tools=[])
    assert resp.content == "hello"
    assert resp.has_tool_call is False

def test_mock_llm_returns_tool_call():
    mock = MockLLM()
    mock.add_response(LLMResponse(
        content="",
        tool_calls=[{"name": "read_file", "arguments": {"path": "a.py"}}],
    ))
    resp = mock.chat(messages=[], tools=[])
    assert resp.has_tool_call is True
    assert resp.tool_calls[0]["name"] == "read_file"

def test_mock_llm_pattern_match():
    mock = MockLLM()
    mock.add_pattern("list files", LLMResponse(content="I'll list files", tool_calls=[]))
    resp = mock.chat(messages=[{"role": "user", "content": "please list files"}], tools=[])
    assert resp.content == "I'll list files"

def test_mock_llm_exhausted_raises():
    import pytest
    mock = MockLLM()
    with pytest.raises(RuntimeError):
        mock.chat(messages=[], tools=[])
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_llm_client.py -v`
Expected: FAIL with `ModuleNotFoundError`

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/core/__init__.py
```

```python
# agentos/core/llm_client.py
"""LLM client interface, OpenAI implementation, and MockLLM for testing."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
import structlog

logger = structlog.get_logger()


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list = field(default_factory=list)

    @property
    def has_tool_call(self) -> bool:
        return len(self.tool_calls) > 0


class LLMClient(ABC):
    @abstractmethod
    def chat(self, messages: list, tools: list) -> LLMResponse:
        ...


class OpenAIClient(LLMClient):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def chat(self, messages: list, tools: list) -> LLMResponse:
        kwargs = {"model": self.model, "messages": messages}
        if tools:
            kwargs["tools"] = [{"type": "function", "function": t} for t in tools]
        response = self.client.chat.completions.create(**kwargs)
        choice = response.choices[0].message
        tool_calls = []
        if choice.tool_calls:
            import json
            for tc in choice.tool_calls:
                tool_calls.append({
                    "name": tc.function.name,
                    "arguments": json.loads(tc.function.arguments),
                })
        return LLMResponse(content=choice.content or "", tool_calls=tool_calls)


class MockLLM(LLMClient):
    """Deterministic mock LLM for unit testing."""

    def __init__(self):
        self._responses: list = []
        self._patterns: list = []

    def add_response(self, resp: LLMResponse):
        self._responses.append(resp)

    def add_pattern(self, pattern: str, resp: LLMResponse):
        self._patterns.append((pattern, resp))

    def chat(self, messages: list, tools: list) -> LLMResponse:
        last_content = messages[-1]["content"] if messages else ""
        for pattern, resp in self._patterns:
            if pattern in last_content:
                return resp
        if self._responses:
            return self._responses.pop(0)
        raise RuntimeError("MockLLM exhausted: no more scripted responses")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_llm_client.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/core/__init__.py agentos/core/llm_client.py tests/core/__init__.py tests/core/test_llm_client.py
git commit -m "feat: LLMClient interface, OpenAIClient, MockLLM for deterministic tests"
```

---

### Task 6: ToolRegistry

**Files:**
- Create: `agentos/core/tool_registry.py`
- Test: `tests/core/test_tool_registry.py`

**Interfaces:**
- Produces: `ToolDef` dataclass (`name`, `func`, `schema`), `ToolCall` dataclass (`name`, `arguments`), `ToolResult` dataclass (`success`, `output`, `error`), `ToolRegistry` class (`register_tool`, `execute`, `get_schemas`)

- [ ] **Step 1: Write the failing test**

```python
# tests/core/test_tool_registry.py
from agentos.core.tool_registry import ToolRegistry, ToolDef, ToolCall, ToolResult

def test_register_and_execute():
    reg = ToolRegistry()
    reg.register_tool("echo", lambda x: f"echoed: {x['msg']}", {
        "name": "echo", "description": "echo", "parameters": {"type": "object", "properties": {"msg": {"type": "string"}}}
    })
    result = reg.execute(ToolCall(name="echo", arguments={"msg": "hello"}))
    assert result.success is True
    assert "echoed: hello" in result.output

def test_unknown_tool():
    reg = ToolRegistry()
    result = reg.execute(ToolCall(name="nonexistent", arguments={}))
    assert result.success is False
    assert "unknown tool" in result.error

def test_get_schemas():
    reg = ToolRegistry()
    reg.register_tool("echo", lambda x: "ok", {"name": "echo", "description": "test", "parameters": {}})
    schemas = reg.get_schemas()
    assert len(schemas) == 1
    assert schemas[0]["name"] == "echo"

def test_tool_exception_caught():
    reg = ToolRegistry()
    def boom(args): raise ValueError("kaboom")
    reg.register_tool("boom", boom, {"name": "boom", "description": "", "parameters": {}})
    result = reg.execute(ToolCall(name="boom", arguments={}))
    assert result.success is False
    assert "kaboom" in result.error

def test_tool_timeout():
    import time
    reg = ToolRegistry(timeout_seconds=1)
    def slow(args): time.sleep(5)
    reg.register_tool("slow", slow, {"name": "slow", "description": "", "parameters": {}})
    result = reg.execute(ToolCall(name="slow", arguments={}))
    assert result.success is False
    assert "timeout" in result.error.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_tool_registry.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/core/tool_registry.py
"""Tool registration and dispatch manager."""
import json
import threading
from dataclasses import dataclass, field
from typing import Callable, Any
from agentos.config import TOOL_TIMEOUT_SECONDS, MAX_TOOL_OUTPUT_CHARS


@dataclass
class ToolDef:
    name: str
    func: Callable
    schema: dict


@dataclass
class ToolCall:
    name: str
    arguments: dict = field(default_factory=dict)


@dataclass
class ToolResult:
    success: bool
    output: str = ""
    error: str = ""


class ToolRegistry:
    def __init__(self, timeout_seconds: int = TOOL_TIMEOUT_SECONDS):
        self._tools: dict[str, ToolDef] = {}
        self.timeout_seconds = timeout_seconds

    def register_tool(self, name: str, func: Callable, schema: dict):
        self._tools[name] = ToolDef(name=name, func=func, schema=schema)

    def execute(self, call: ToolCall) -> ToolResult:
        tool = self._tools.get(call.name)
        if not tool:
            return ToolResult(success=False, error=f"unknown tool: {call.name}")

        result_holder = {}

        def _run():
            try:
                output = tool.func(call.arguments)
                output_str = str(output) if not isinstance(output, str) else output
                if len(output_str) > MAX_TOOL_OUTPUT_CHARS:
                    output_str = output_str[:MAX_TOOL_OUTPUT_CHARS] + "\n[truncated]"
                result_holder["result"] = ToolResult(success=True, output=output_str)
            except Exception as e:
                result_holder["result"] = ToolResult(success=False, error=str(e))

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        thread.join(timeout=self.timeout_seconds)

        if thread.is_alive():
            return ToolResult(success=False, error=f"tool '{call.name}' timeout after {self.timeout_seconds}s")
        return result_holder.get("result", ToolResult(success=False, error="unknown error"))

    def get_schemas(self) -> list:
        return [t.schema for t in self._tools.values()]

    def get_tool_names(self) -> list:
        return list(self._tools.keys())
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_tool_registry.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/core/tool_registry.py tests/core/test_tool_registry.py
git commit -m "feat: ToolRegistry with timeout and error handling"
```

---

### Task 7: Guardrails

**Files:**
- Create: `agentos/core/guardrails.py`
- Test: `tests/core/test_guardrails.py`

**Interfaces:**
- Consumes: `agentos.config.MAX_ITERATIONS`, `MAX_TOTAL_TOKENS`, `MAX_TOOL_OUTPUT_CHARS`
- Produces: `GuardrailResult` dataclass (`allowed`, `reason`, `violation_type`), `Guardrails` class (`check(tool_call, iteration, context, allowed_tools, repo_path)`)

- [ ] **Step 1: Write the failing test**

```python
# tests/core/test_guardrails.py
from agentos.core.guardrails import Guardrails, GuardrailResult
from agentos.core.tool_registry import ToolCall

def test_allows_valid_call():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments={"path": "/tmp/repo/a.py"}), iteration=1)
    assert result.allowed is True

def test_blocks_unknown_tool():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="hack", arguments={}), iteration=1)
    assert result.allowed is False
    assert result.violation_type == "unknown_tool"

def test_blocks_path_traversal():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments={"path": "/tmp/repo/../../etc/passwd"}), iteration=1)
    assert result.allowed is False
    assert result.violation_type == "path_traversal"

def test_blocks_max_iterations():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo", max_iterations=5)
    result = g.check(ToolCall(name="read_file", arguments={"path": "/tmp/repo/a.py"}), iteration=5)
    assert result.allowed is False
    assert result.violation_type == "max_iterations"

def test_blocks_non_repo_path():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments={"path": "/etc/passwd"}), iteration=1)
    assert result.allowed is False
    assert result.violation_type == "path_traversal"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_guardrails.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/core/guardrails.py
"""Safety guardrails for agent tool calls."""
import os
from dataclasses import dataclass
from agentos.config import MAX_ITERATIONS
from agentos.core.tool_registry import ToolCall


@dataclass
class GuardrailResult:
    allowed: bool
    reason: str = ""
    violation_type: str = ""


class Guardrails:
    def __init__(self, allowed_tools: list, repo_path: str, max_iterations: int = MAX_ITERATIONS):
        self.allowed_tools = allowed_tools
        self.repo_path = os.path.realpath(repo_path)
        self.max_iterations = max_iterations

    def check(self, call: ToolCall, iteration: int) -> GuardrailResult:
        try:
            if iteration >= self.max_iterations:
                return GuardrailResult(False, f"max iterations ({self.max_iterations}) reached", "max_iterations")

            if call.name not in self.allowed_tools:
                return GuardrailResult(False, f"tool '{call.name}' not in allowed tools", "unknown_tool")

            path = call.arguments.get("path")
            if path:
                resolved = os.path.realpath(os.path.join(self.repo_path, path) if not os.path.isabs(path) else path)
                if not resolved.startswith(self.repo_path):
                    return GuardrailResult(False, f"path '{path}' outside repo", "path_traversal")

            return GuardrailResult(True)
        except Exception as e:
            return GuardrailResult(True, f"guardrail check error (defaulting allow): {e}")
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_guardrails.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/core/guardrails.py tests/core/test_guardrails.py
git commit -m "feat: Guardrails with iteration, tool whitelist, path traversal checks"
```

---

### Task 8: BaseAgent ReAct Loop

**Files:**
- Create: `agentos/core/base_agent.py`
- Test: `tests/core/test_base_agent.py`

**Interfaces:**
- Consumes: `LLMClient`, `ToolRegistry`, `Guardrails`, `Database`
- Produces: `TaskContext` dataclass (`repo_path`, `agent_type`), `AgentResult` dataclass (`final_report`, `iterations`, `status`, `tool_calls`), `BaseAgent` class (`run(ctx) -> AgentResult`, abstract `build_system_prompt()`, `get_allowed_tools()`)

- [ ] **Step 1: Write the failing test**

```python
# tests/core/test_base_agent.py
import tempfile, os
from agentos.core.llm_client import MockLLM, LLMResponse
from agentos.core.tool_registry import ToolRegistry, ToolCall
from agentos.core.guardrails import Guardrails
from agentos.core.base_agent import BaseAgent, TaskContext, AgentResult
from agentos.storage.database import Database

def _setup():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()
    tmpdir = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmpdir, "repo"), exist_ok=True)
    return db, tmpdir, db_path

class DummyAgent(BaseAgent):
    def build_system_prompt(self):
        return "You are a test agent."
    def get_allowed_tools(self):
        return ["echo"]

def test_agent_completes_with_final_report():
    db, tmpdir, db_path = _setup()
    reg = ToolRegistry()
    reg.register_tool("echo", lambda a: f"echo:{a.get('msg','')}", {"name": "echo", "description": "", "parameters": {}})
    mock = MockLLM()
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "echo", "arguments": {"msg": "hi"}}]))
    mock.add_response(LLMResponse(content="Final report: done", tool_calls=[]))

    agent = DummyAgent(llm_client=mock, tool_registry=reg, db=db)
    ctx = TaskContext(repo_path=os.path.join(tmpdir, "repo"), agent_type="test")
    result = agent.run(ctx)
    assert result.status == "done"
    assert "Final report" in result.final_report
    assert result.iterations == 2
    os.unlink(db_path)

def test_agent_timeout_on_max_iterations():
    db, tmpdir, db_path = _setup()
    reg = ToolRegistry()
    reg.register_tool("echo", lambda a: "ok", {"name": "echo", "description": "", "parameters": {}})
    mock = MockLLM()
    for _ in range(15):
        mock.add_response(LLMResponse(content="", tool_calls=[{"name": "echo", "arguments": {}}]))

    agent = DummyAgent(llm_client=mock, tool_registry=reg, db=db, max_iterations=3)
    ctx = TaskContext(repo_path=os.path.join(tmpdir, "repo"), agent_type="test")
    result = agent.run(ctx)
    assert result.status == "timeout"
    assert result.iterations == 3
    os.unlink(db_path)

def test_agent_handles_tool_error():
    db, tmpdir, db_path = _setup()
    reg = ToolRegistry()
    reg.register_tool("boom", lambda a: (_ for _ in ()).throw(ValueError("fail")), {"name": "boom", "description": "", "parameters": {}})
    mock = MockLLM()
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "boom", "arguments": {}}]))
    mock.add_response(LLMResponse(content="recovered report", tool_calls=[]))

    class BoomAgent(BaseAgent):
        def build_system_prompt(self): return "test"
        def get_allowed_tools(self): return ["boom"]

    agent = BoomAgent(llm_client=mock, tool_registry=reg, db=db)
    ctx = TaskContext(repo_path=os.path.join(tmpdir, "repo"), agent_type="test")
    result = agent.run(ctx)
    assert result.status == "done"
    assert "recovered" in result.final_report
    os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_base_agent.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/core/base_agent.py
"""BaseAgent with ReAct (Reason-Act-Observe) main loop."""
import json
from abc import abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import structlog

from agentos.config import MAX_ITERATIONS
from agentos.core.llm_client import LLMClient, LLMResponse
from agentos.core.tool_registry import ToolRegistry, ToolCall, ToolResult
from agentos.core.guardrails import Guardrails
from agentos.storage.models import AgentRun, Message, ToolCallRecord
from agentos.storage.database import Database

logger = structlog.get_logger()


@dataclass
class TaskContext:
    repo_path: str
    agent_type: str
    task_id: str = ""


@dataclass
class AgentResult:
    final_report: str = ""
    iterations: int = 0
    status: str = "done"  # done | timeout | failed | guardrail_violation
    tool_calls: list = field(default_factory=list)


class BaseAgent:
    def __init__(self, llm_client: LLMClient, tool_registry: ToolRegistry, db: Database,
                 max_iterations: int = MAX_ITERATIONS):
        self.llm = llm_client
        self.registry = tool_registry
        self.db = db
        self.max_iterations = max_iterations

    @abstractmethod
    def build_system_prompt(self) -> str:
        ...

    @abstractmethod
    def get_allowed_tools(self) -> list:
        ...

    def run(self, ctx: TaskContext) -> AgentResult:
        run = AgentRun(task_id=ctx.task_id, agent_type=ctx.agent_type, status="running",
                       started_at=datetime.utcnow())
        self.db.create_agent_run(run)

        guardrails = Guardrails(
            allowed_tools=self.get_allowed_tools(),
            repo_path=ctx.repo_path,
            max_iterations=self.max_iterations,
        )

        messages = [{"role": "system", "content": self.build_system_prompt()},
                    {"role": "user", "content": f"Analyze the repository at {ctx.repo_path}. Use tools as needed, then provide a final report."}]

        self.db.create_message(Message(agent_run_id=run.id, role="system", content=messages[0]["content"], iteration=0))
        self.db.create_message(Message(agent_run_id=run.id, role="user", content=messages[1]["content"], iteration=0))

        tool_schemas = [s for s in self.registry.get_schemas() if s["name"] in self.get_allowed_tools()]
        all_tool_calls = []
        iteration = 0

        try:
            while iteration < self.max_iterations:
                iteration += 1
                response = self.llm.chat(messages, tools=tool_schemas)
                run.iterations = iteration
                self.db.update_agent_run(run)

                if response.has_tool_call:
                    for tc in response.tool_calls:
                        call = ToolCall(name=tc["name"], arguments=tc.get("arguments", {}))
                        assistant_msg = Message(agent_run_id=run.id, role="assistant",
                                                content=response.content, iteration=iteration)
                        self.db.create_message(assistant_msg)

                        gr = guardrails.check(call, iteration)
                        if not gr.allowed:
                            run.status = "guardrail_violation"
                            run.guardrail_log = json.dumps({"violation": gr.violation_type, "reason": gr.reason})
                            run.completed_at = datetime.utcnow()
                            self.db.update_agent_run(run)
                            logger.warning("guardrail_violation", agent=ctx.agent_type, violation=gr.violation_type)
                            return AgentResult(final_report=f"Guardrail violation: {gr.reason}",
                                               iterations=iteration, status="guardrail_violation",
                                               tool_calls=all_tool_calls)

                        result = self.registry.execute(call)
                        all_tool_calls.append({"name": call.name, "arguments": call.arguments,
                                               "success": result.success})

                        tc_record = ToolCallRecord(message_id=assistant_msg.id, tool_name=call.name,
                                                    input=call.arguments, output=result.output,
                                                    success=result.success, error=result.error)
                        self.db.create_tool_call(tc_record)

                        tool_msg = Message(agent_run_id=run.id, role="tool",
                                           content=result.output or result.error, iteration=iteration)
                        self.db.create_message(tool_msg)

                        messages.append({"role": "assistant", "content": response.content})
                        messages.append({"role": "tool", "content": result.output or result.error,
                                         "name": call.name})
                else:
                    run.final_report = response.content
                    run.status = "done"
                    run.completed_at = datetime.utcnow()
                    self.db.update_agent_run(run)
                    self.db.create_message(Message(agent_run_id=run.id, role="assistant",
                                                   content=response.content, iteration=iteration))
                    return AgentResult(final_report=response.content, iterations=iteration,
                                       status="done", tool_calls=all_tool_calls)

            run.status = "timeout"
            run.completed_at = datetime.utcnow()
            self.db.update_agent_run(run)
            return AgentResult(final_report="Agent timed out without producing final report",
                               iterations=iteration, status="timeout", tool_calls=all_tool_calls)

        except Exception as e:
            run.status = "failed"
            run.error = str(e)
            run.completed_at = datetime.utcnow()
            self.db.update_agent_run(run)
            logger.error("agent_failed", agent=ctx.agent_type, error=str(e))
            return AgentResult(final_report=f"Agent failed: {e}", iterations=iteration,
                               status="failed", tool_calls=all_tool_calls)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_base_agent.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/core/base_agent.py tests/core/test_base_agent.py
git commit -m "feat: BaseAgent ReAct loop with guardrails and persistence"
```

---

### Task 9: File Tools

**Files:**
- Create: `agentos/tools/__init__.py`
- Create: `agentos/tools/file_tools.py`
- Test: `tests/tools/__init__.py`, `tests/tools/test_file_tools.py`

**Interfaces:**
- Produces: `list_files(args)`, `read_file(args)`, `search_code(args)`, `analyze_structure(args)` functions + `register_file_tools(registry, repo_path)` helper

- [ ] **Step 1: Write the failing test**

```python
# tests/tools/test_file_tools.py
import tempfile, os
from agentos.tools.file_tools import register_file_tools
from agentos.core.tool_registry import ToolRegistry, ToolCall

def _make_repo():
    tmpdir = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmpdir, "src"))
    with open(os.path.join(tmpdir, "src", "main.py"), "w") as f:
        f.write("def hello():\n    print('hello world')\n")
    with open(os.path.join(tmpdir, "README.md"), "w") as f:
        f.write("# Test Repo\n")
    return tmpdir

def test_list_files():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="list_files", arguments={"path": "."}))
    assert result.success
    assert "main.py" in result.output
    assert "README.md" in result.output

def test_read_file():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="read_file", arguments={"path": "README.md"}))
    assert result.success
    assert "Test Repo" in result.output

def test_search_code():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="search_code", arguments={"pattern": "hello", "file_glob": "*.py"}))
    assert result.success
    assert "hello" in result.output

def test_analyze_structure():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="analyze_structure", arguments={"path": "."}))
    assert result.success
    assert "python" in result.output.lower() or "py" in result.output.lower()

def test_read_file_not_found():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="read_file", arguments={"path": "nonexistent.py"}))
    assert result.success is False
    assert "not found" in result.error.lower() or "no such file" in result.error.lower()
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/tools/test_file_tools.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/tools/__init__.py
```

```python
# agentos/tools/file_tools.py
"""File system tools for agent repository analysis."""
import fnmatch
import json
import os
from pathlib import Path

from agentos.core.tool_registry import ToolRegistry


def register_file_tools(registry: ToolRegistry, repo_path: str):
    repo = Path(repo_path).resolve()

    def list_files(args: dict) -> str:
        path = repo / args.get("path", ".")
        entries = []
        for p in sorted(path.rglob("*")):
            if ".git" in p.parts:
                continue
            rel = p.relative_to(repo)
            entries.append({"path": str(rel), "type": "dir" if p.is_dir() else "file", "size": p.stat().st_size if p.is_file() else 0})
        return json.dumps({"files": entries[:200]})

    def read_file(args: dict) -> str:
        path = repo / args["path"]
        if not path.exists():
            raise FileNotFoundError(f"File not found: {args['path']}")
        max_lines = args.get("max_lines", 200)
        content = path.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines()
        truncated = len(lines) > max_lines
        return json.dumps({"content": "\n".join(lines[:max_lines]), "total_lines": len(lines), "truncated": truncated})

    def search_code(args: dict) -> str:
        pattern = args["pattern"]
        file_glob = args.get("file_glob", "*")
        matches = []
        for p in repo.rglob("*"):
            if ".git" in p.parts or not p.is_file():
                continue
            if not fnmatch.fnmatch(p.name, file_glob):
                continue
            try:
                for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if pattern in line:
                        matches.append({"file": str(p.relative_to(repo)), "line": i, "content": line.strip()})
            except Exception:
                continue
        return json.dumps({"matches": matches[:50]})

    def analyze_structure(args: dict) -> str:
        path = repo / args.get("path", ".")
        entry_files = []
        languages = set()
        dirs = []
        for p in path.rglob("*"):
            if ".git" in p.parts:
                continue
            if p.is_dir():
                dirs.append(str(p.relative_to(repo)))
            elif p.is_file():
                ext = p.suffix.lower()
                if ext in (".py", ".js", ".ts", ".go", ".java", ".rs"):
                    languages.add(ext.lstrip("."))
                if p.name in ("main.py", "index.js", "index.ts", "main.go", "main.rs", "App.tsx", "app.py"):
                    entry_files.append(str(p.relative_to(repo)))
        return json.dumps({"entry_files": entry_files, "directories": dirs[:50], "languages": list(languages)})

    registry.register_tool("list_files", list_files, {
        "name": "list_files", "description": "List files in a directory within the repo",
        "parameters": {"type": "object", "properties": {"path": {"type": "string", "default": "."}}, "required": []}
    })
    registry.register_tool("read_file", read_file, {
        "name": "read_file", "description": "Read content of a file in the repo",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "max_lines": {"type": "integer", "default": 200}}, "required": ["path"]}
    })
    registry.register_tool("search_code", search_code, {
        "name": "search_code", "description": "Search code for a pattern",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "file_glob": {"type": "string", "default": "*"}}, "required": ["pattern"]}
    })
    registry.register_tool("analyze_structure", analyze_structure, {
        "name": "analyze_structure", "description": "Analyze project structure, entry files, languages",
        "parameters": {"type": "object", "properties": {"path": {"type": "string", "default": "."}}, "required": []}
    })
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/tools/test_file_tools.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/tools/ tests/tools/
git commit -m "feat: file tools (list_files, read_file, search_code, analyze_structure)"
```

---

### Task 10: Package & Web Tools

**Files:**
- Create: `agentos/tools/package_tools.py`
- Create: `agentos/tools/web_tools.py`
- Test: `tests/tools/test_package_tools.py`, `tests/tools/test_web_tools.py`

**Interfaces:**
- Produces: `register_package_tools(registry)`, `register_web_tools(registry)` helpers

- [ ] **Step 1: Write the failing test**

```python
# tests/tools/test_package_tools.py
from unittest.mock import patch, MagicMock
from agentos.tools.package_tools import register_package_tools
from agentos.core.tool_registry import ToolRegistry, ToolCall

def test_check_package_success():
    reg = ToolRegistry()
    register_package_tools(reg, http_client=MagicMock())
    reg._tools["check_package"].func.__wrapped__  # check exists
    result = reg.execute(ToolCall(name="check_package", arguments={"name": "requests", "version": "2.20.0", "ecosystem": "pypi"}))
    assert result.success

def test_check_package_unknown_ecosystem():
    reg = ToolRegistry()
    register_package_tools(reg, http_client=MagicMock())
    result = reg.execute(ToolCall(name="check_package", arguments={"name": "foo", "version": "1.0", "ecosystem": "unknown"}))
    assert result.success is False
```

```python
# tests/tools/test_web_tools.py
from unittest.mock import patch, MagicMock
from agentos.tools.web_tools import register_web_tools
from agentos.core.tool_registry import ToolRegistry, ToolCall

def test_search_web_success():
    reg = ToolRegistry()
    register_web_tools(reg, http_client=MagicMock())
    result = reg.execute(ToolCall(name="search_web", arguments={"query": "CVE-2023 test"}))
    assert result.success
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/tools/test_package_tools.py tests/tools/test_web_tools.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/tools/package_tools.py
"""Package registry tools for dependency analysis."""
import json
from agentos.core.tool_registry import ToolRegistry


def register_package_tools(registry: ToolRegistry, http_client=None):
    if http_client is None:
        try:
            import httpx
            http_client = httpx.Client(timeout=15)
        except ImportError:
            http_client = None

    def check_package(args: dict) -> str:
        name = args["name"]
        version = args.get("version", "")
        ecosystem = args.get("ecosystem", "pypi")

        if ecosystem == "pypi":
            url = f"https://pypi.org/pypi/{name}/json"
        elif ecosystem == "npm":
            url = f"https://registry.npmjs.org/{name}"
        else:
            raise ValueError(f"Unknown ecosystem: {ecosystem}")

        latest_version = version
        vulnerabilities = []

        if http_client:
            try:
                resp = http_client.get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    if ecosystem == "pypi":
                        latest_version = data.get("info", {}).get("version", version)
                    elif ecosystem == "npm":
                        latest_version = data.get("dist-tags", {}).get("latest", version)

                osv_resp = http_client.post("https://api.osv.dev/v1/query", json={
                    "package": {"name": name, "ecosystem": ecosystem.upper() if ecosystem == "pypi" else "npm"},
                    "version": version,
                })
                if osv_resp.status_code == 200:
                    osv_data = osv_resp.json()
                    for vuln in osv_data.get("vulns", []):
                        vulnerabilities.append({
                            "cve": vuln.get("id", ""),
                            "severity": vuln.get("database_specific", {}).get("severity", "unknown"),
                        })
            except Exception as e:
                return json.dumps({"error": f"query failed: {e}", "latest_version": latest_version, "vulnerabilities": []})

        return json.dumps({
            "name": name, "current_version": version, "latest_version": latest_version,
            "vulnerabilities": vulnerabilities, "outdated": latest_version != version,
        })

    registry.register_tool("check_package", check_package, {
        "name": "check_package", "description": "Check package latest version and known vulnerabilities",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string"}, "version": {"type": "string"}, "ecosystem": {"type": "string", "default": "pypi"}
        }, "required": ["name"]}
    })
```

```python
# agentos/tools/web_tools.py
"""Web search tools for vulnerability research."""
import json
from agentos.core.tool_registry import ToolRegistry


def register_web_tools(registry: ToolRegistry, http_client=None):
    if http_client is None:
        try:
            import httpx
            http_client = httpx.Client(timeout=15)
        except ImportError:
            http_client = None

    def search_web(args: dict) -> str:
        query = args["query"]
        results = []
        if http_client:
            try:
                resp = http_client.get(f"https://api.duckduckgo.com/?q={query}&format=json")
                if resp.status_code == 200:
                    data = resp.json()
                    results.append({"title": data.get("Heading", ""), "url": data.get("AbstractURL", ""), "snippet": data.get("Abstract", "")})
            except Exception:
                pass
        if not results:
            results = [{"title": "Search results unavailable", "url": "", "snippet": f"Manual search recommended for: {query}"}]
        return json.dumps({"results": results})

    registry.register_tool("search_web", search_web, {
        "name": "search_web", "description": "Search the web for information",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    })
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/tools/test_package_tools.py tests/tools/test_web_tools.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/tools/package_tools.py agentos/tools/web_tools.py tests/tools/test_package_tools.py tests/tools/test_web_tools.py
git commit -m "feat: package and web search tools"
```

---

### Task 11: CodeReviewAgent

**Files:**
- Create: `agentos/agents/__init__.py`
- Create: `agentos/agents/code_review.py`
- Test: `tests/agents/__init__.py`, `tests/agents/test_code_review.py`

**Interfaces:**
- Consumes: `BaseAgent`, `ToolRegistry`, file tools
- Produces: `CodeReviewAgent` class

- [ ] **Step 1: Write the failing test**

```python
# tests/agents/test_code_review.py
import tempfile, os
from agentos.agents.code_review import CodeReviewAgent
from agentos.core.llm_client import MockLLM, LLMResponse
from agentos.core.tool_registry import ToolRegistry
from agentos.tools.file_tools import register_file_tools
from agentos.storage.database import Database
from agentos.core.base_agent import TaskContext

def _setup():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()
    tmpdir = tempfile.mkdtemp()
    repo = os.path.join(tmpdir, "repo")
    os.makedirs(repo)
    with open(os.path.join(repo, "main.py"), "w") as f:
        f.write("def foo(): pass\n")
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    return db, repo, reg, db_path

def test_code_review_agent_runs():
    db, repo, reg, db_path = _setup()
    mock = MockLLM()
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "list_files", "arguments": {"path": "."}}]))
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "read_file", "arguments": {"path": "main.py"}}]))
    mock.add_response(LLMResponse(content='{"summary":"ok","issues":[],"metrics":{"files_analyzed":1,"issues_found":0}}', tool_calls=[]))

    agent = CodeReviewAgent(llm_client=mock, tool_registry=reg, db=db)
    ctx = TaskContext(repo_path=repo, agent_type="code_review")
    result = agent.run(ctx)
    assert result.status == "done"
    assert "summary" in result.final_report
    os.unlink(db_path)

def test_code_review_allowed_tools():
    db, repo, reg, db_path = _setup()
    mock = MockLLM()
    agent = CodeReviewAgent(llm_client=mock, tool_registry=reg, db=db)
    tools = agent.get_allowed_tools()
    assert "list_files" in tools
    assert "read_file" in tools
    assert "search_code" in tools
    assert "analyze_structure" in tools
    os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/agents/test_code_review.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/agents/__init__.py
```

```python
# agentos/agents/code_review.py
"""Code review agent."""
from agentos.core.base_agent import BaseAgent


class CodeReviewAgent(BaseAgent):
    def build_system_prompt(self) -> str:
        return (
            "You are a code review expert. Analyze the repository for code quality issues, "
            "code smells, security risks, and improvement opportunities. "
            "Use the available tools to explore files and search code. "
            "When done, output a JSON report with keys: summary, issues (list of "
            "{severity, file, line, category, description, suggestion}), metrics."
        )

    def get_allowed_tools(self) -> list:
        return ["list_files", "read_file", "search_code", "analyze_structure"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/agents/test_code_review.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/agents/ tests/agents/
git commit -m "feat: CodeReviewAgent with code quality analysis prompt"
```

---

### Task 12: DocumentationAgent

**Files:**
- Create: `agentos/agents/documentation.py`
- Test: `tests/agents/test_documentation.py`

**Interfaces:**
- Produces: `DocumentationAgent` class

- [ ] **Step 1: Write the failing test**

```python
# tests/agents/test_documentation.py
import tempfile, os
from agentos.agents.documentation import DocumentationAgent
from agentos.core.llm_client import MockLLM, LLMResponse
from agentos.core.tool_registry import ToolRegistry
from agentos.tools.file_tools import register_file_tools
from agentos.storage.database import Database
from agentos.core.base_agent import TaskContext

def _setup():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()
    tmpdir = tempfile.mkdtemp()
    repo = os.path.join(tmpdir, "repo")
    os.makedirs(repo)
    with open(os.path.join(repo, "main.py"), "w") as f:
        f.write("print('hello')\n")
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    return db, repo, reg, db_path

def test_documentation_agent_runs():
    db, repo, reg, db_path = _setup()
    mock = MockLLM()
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "list_files", "arguments": {"path": "."}}]))
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "read_file", "arguments": {"path": "main.py"}}]))
    mock.add_response(LLMResponse(content="# Project Documentation\n\n## Overview\nTest\n\n## Installation\npip install\n\n## Usage\npython main.py\n\n## API\nNone", tool_calls=[]))

    agent = DocumentationAgent(llm_client=mock, tool_registry=reg, db=db)
    ctx = TaskContext(repo_path=repo, agent_type="documentation")
    result = agent.run(ctx)
    assert result.status == "done"
    assert "Overview" in result.final_report
    os.unlink(db_path)

def test_documentation_allowed_tools():
    db, repo, reg, db_path = _setup()
    agent = DocumentationAgent(llm_client=MockLLM(), tool_registry=reg, db=db)
    tools = agent.get_allowed_tools()
    assert "list_files" in tools
    assert "read_file" in tools
    assert "search_code" in tools
    os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/agents/test_documentation.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/agents/documentation.py
"""Documentation generation agent."""
from agentos.core.base_agent import BaseAgent


class DocumentationAgent(BaseAgent):
    def build_system_prompt(self) -> str:
        return (
            "You are a technical documentation engineer. Analyze the repository and generate "
            "comprehensive documentation in Markdown format. Include sections: "
            "Project Overview, Installation, Usage, API Reference. "
            "Use tools to explore the codebase structure and read key files. "
            "Output the final documentation as Markdown text."
        )

    def get_allowed_tools(self) -> list:
        return ["list_files", "read_file", "search_code"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/agents/test_documentation.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/agents/documentation.py tests/agents/test_documentation.py
git commit -m "feat: DocumentationAgent with doc generation prompt"
```

---

### Task 13: DependencyAgent

**Files:**
- Create: `agentos/agents/dependency.py`
- Test: `tests/agents/test_dependency.py`

**Interfaces:**
- Produces: `DependencyAgent` class

- [ ] **Step 1: Write the failing test**

```python
# tests/agents/test_dependency.py
import tempfile, os, json
from unittest.mock import MagicMock
from agentos.agents.dependency import DependencyAgent
from agentos.core.llm_client import MockLLM, LLMResponse
from agentos.core.tool_registry import ToolRegistry
from agentos.tools.file_tools import register_file_tools
from agentos.tools.package_tools import register_package_tools
from agentos.tools.web_tools import register_web_tools
from agentos.storage.database import Database
from agentos.core.base_agent import TaskContext

def _setup():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()
    tmpdir = tempfile.mkdtemp()
    repo = os.path.join(tmpdir, "repo")
    os.makedirs(repo)
    with open(os.path.join(repo, "requirements.txt"), "w") as f:
        f.write("requests==2.20.0\nflask==1.0\n")
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    register_package_tools(reg, http_client=MagicMock())
    register_web_tools(reg, http_client=MagicMock())
    return db, repo, reg, db_path

def test_dependency_agent_runs():
    db, repo, reg, db_path = _setup()
    mock = MockLLM()
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "list_files", "arguments": {"path": "."}}]))
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "read_file", "arguments": {"path": "requirements.txt"}}]))
    mock.add_response(LLMResponse(content='{"summary":"ok","dependencies":[],"metrics":{"total_deps":2,"vulnerable":0,"outdated":0}}', tool_calls=[]))

    agent = DependencyAgent(llm_client=mock, tool_registry=reg, db=db)
    ctx = TaskContext(repo_path=repo, agent_type="dependency")
    result = agent.run(ctx)
    assert result.status == "done"
    assert "summary" in result.final_report
    os.unlink(db_path)

def test_dependency_allowed_tools():
    db, repo, reg, db_path = _setup()
    agent = DependencyAgent(llm_client=MockLLM(), tool_registry=reg, db=db)
    tools = agent.get_allowed_tools()
    assert "list_files" in tools
    assert "read_file" in tools
    assert "check_package" in tools
    assert "search_web" in tools
    os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/agents/test_dependency.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/agents/dependency.py
"""Dependency audit agent."""
from agentos.core.base_agent import BaseAgent


class DependencyAgent(BaseAgent):
    def build_system_prompt(self) -> str:
        return (
            "You are a dependency security auditor. Find dependency manifest files "
            "(requirements.txt, package.json, go.mod, Cargo.toml), read them, and check "
            "each dependency for known vulnerabilities and outdated versions. "
            "Use check_package to query package info and search_web for vulnerability details. "
            "Output a JSON report with keys: summary, dependencies (list of "
            "{name, current_version, latest_version, vulnerabilities, risk_level, recommendation}), metrics."
        )

    def get_allowed_tools(self) -> list:
        return ["list_files", "read_file", "check_package", "search_web"]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/agents/test_dependency.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/agents/dependency.py tests/agents/test_dependency.py
git commit -m "feat: DependencyAgent with security audit prompt"
```

---

### Task 14: AgentOrchestrator

**Files:**
- Create: `agentos/core/orchestrator.py`
- Test: `tests/core/test_orchestrator.py`

**Interfaces:**
- Consumes: `BaseAgent` subclasses, `ToolRegistry`, `Database`, `CredentialManager`
- Produces: `TaskResult` dataclass, `AgentOrchestrator` class (`run(repo_url, agent_types) -> TaskResult`)

- [ ] **Step 1: Write the failing test**

```python
# tests/core/test_orchestrator.py
import tempfile, os, asyncio
from unittest.mock import MagicMock, patch
from agentos.core.orchestrator import AgentOrchestrator, TaskResult
from agentos.core.llm_client import MockLLM, LLMResponse
from agentos.core.tool_registry import ToolRegistry
from agentos.tools.file_tools import register_file_tools
from agentos.storage.database import Database
from agentos.agents.code_review import CodeReviewAgent
from agentos.agents.documentation import DocumentationAgent
from agentos.agents.dependency import DependencyAgent

def _make_repo():
    tmpdir = tempfile.mkdtemp()
    repo = os.path.join(tmpdir, "repo")
    os.makedirs(repo)
    with open(os.path.join(repo, "main.py"), "w") as f:
        f.write("print('hello')\n")
    return tmpdir, repo

def test_orchestrator_runs_all_agents():
    tmpdir, repo = _make_repo()
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()

    def make_agent(cls):
        reg = ToolRegistry()
        register_file_tools(reg, repo)
        mock = MockLLM()
        mock.add_response(LLMResponse(content="", tool_calls=[{"name": "list_files", "arguments": {"path": "."}}]))
        mock.add_response(LLMResponse(content="report done", tool_calls=[]))
        return cls(llm_client=mock, tool_registry=reg, db=db)

    agents = {
        "code_review": make_agent(CodeReviewAgent),
        "documentation": make_agent(DocumentationAgent),
        "dependency": make_agent(DependencyAgent),
    }

    orch = AgentOrchestrator(db=db, agents=agents)
    with patch("agentos.core.orchestrator.git_clone") as mock_clone:
        mock_clone.return_value = repo
        result = asyncio.run(orch.run("https://github.com/test/repo", ["code_review", "documentation", "dependency"]))

    assert result.status == "completed"
    assert len(result.agent_results) == 3
    os.unlink(db_path)

def test_orchestrator_partial_failure():
    tmpdir, repo = _make_repo()
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()

    reg = ToolRegistry()
    register_file_tools(reg, repo)
    good_mock = MockLLM()
    good_mock.add_response(LLMResponse(content="ok", tool_calls=[]))
    bad_mock = MockLLM()  # exhausted, will raise

    agents = {
        "code_review": CodeReviewAgent(llm_client=good_mock, tool_registry=reg, db=db),
        "documentation": DocumentationAgent(llm_client=bad_mock, tool_registry=reg, db=db),
    }

    orch = AgentOrchestrator(db=db, agents=agents)
    with patch("agentos.core.orchestrator.git_clone") as mock_clone:
        mock_clone.return_value = repo
        result = asyncio.run(orch.run("https://github.com/test/repo", ["code_review", "documentation"]))

    assert result.status == "completed"
    statuses = {r.status for r in result.agent_results.values()}
    assert "done" in statuses
    assert "failed" in statuses
    os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/core/test_orchestrator.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/core/orchestrator.py
"""Central orchestrator for parallel multi-agent dispatch."""
import asyncio
import json
import shutil
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Optional

import structlog

from agentos.config import TMP_DIR, CLONE_TIMEOUT_SECONDS
from agentos.core.base_agent import BaseAgent, TaskContext, AgentResult
from agentos.storage.models import Task
from agentos.storage.database import Database

logger = structlog.get_logger()


@dataclass
class TaskResult:
    task_id: str
    status: str  # completed | failed
    agent_results: dict = field(default_factory=dict)  # agent_type -> AgentResult
    summary: str = ""
    error: str = ""


def git_clone(repo_url: str, dest: str) -> str:
    result = subprocess.run(
        ["git", "clone", "--depth", "1", repo_url, dest],
        capture_output=True, text=True, timeout=CLONE_TIMEOUT_SECONDS,
    )
    if result.returncode != 0:
        raise RuntimeError(f"git clone failed: {result.stderr}")
    return dest


class AgentOrchestrator:
    def __init__(self, db: Database, agents: dict):
        self.db = db
        self.agents = agents  # agent_type -> BaseAgent instance

    async def run(self, repo_url: str, agent_types: list) -> TaskResult:
        task = Task(repo_url=repo_url, agent_types=agent_types)
        self.db.create_task(task)
        task.status = "running"
        self.db.update_task(task)

        clone_dir = str(Path(TMP_DIR) / task.id)
        try:
            git_clone(repo_url, clone_dir)
        except Exception as e:
            task.status = "failed"
            task.error = f"clone failed: {e}"
            task.completed_at = datetime.utcnow()
            self.db.update_task(task)
            return TaskResult(task_id=task.id, status="failed", error=str(e))

        ctx = TaskContext(repo_path=clone_dir, task_id=task.id)

        async def _run_agent(agent_type: str, agent: BaseAgent) -> tuple:
            try:
                result = await asyncio.to_thread(agent.run, ctx)
                return agent_type, result
            except Exception as e:
                logger.error("agent_failed", agent=agent_type, error=str(e))
                return agent_type, AgentResult(final_report=f"Agent failed: {e}", status="failed")

        tasks = [_run_agent(at, self.agents[at]) for at in agent_types if at in self.agents]
        results = await asyncio.gather(*tasks)

        agent_results = {at: r for at, r in results}
        summary_parts = [f"{at}: {r.status}" for at, r in agent_results.items()]
        summary = "; ".join(summary_parts)

        task.status = "completed"
        task.result = json.dumps({"summary": summary})
        task.completed_at = datetime.utcnow()
        self.db.update_task(task)

        shutil.rmtree(clone_dir, ignore_errors=True)

        return TaskResult(task_id=task.id, status="completed", agent_results=agent_results, summary=summary)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/core/test_orchestrator.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/core/orchestrator.py tests/core/test_orchestrator.py
git commit -m "feat: AgentOrchestrator with parallel dispatch and result aggregation"
```

---

### Task 15: FastAPI REST API

**Files:**
- Create: `agentos/api/__init__.py`
- Create: `agentos/api/app.py`
- Test: `tests/api/__init__.py`, `tests/api/test_api.py`

**Interfaces:**
- Consumes: `AgentOrchestrator`, `CredentialManager`, `Database`
- Produces: FastAPI `app` with endpoints: `POST /api/tasks`, `GET /api/tasks/{id}`, `GET /api/tasks/{id}/result`, `GET /api/credentials/status`, `POST /api/credentials/setup`, `GET /api/health`

- [ ] **Step 1: Write the failing test**

```python
# tests/api/test_api.py
import tempfile, os, json
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient
from agentos.api.app import create_app

def _make_app():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    cred_mgr = MagicMock()
    cred_mgr.status.return_value = "configured"
    cred_mgr.get_key.return_value = "sk-test"
    orch = MagicMock()
    app = create_app(db_path=db_path, orchestrator=orch, cred_manager=cred_mgr)
    return TestClient(app), db_path, orch

def test_health():
    client, db_path, _ = _make_app()
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"

def test_create_task():
    client, db_path, orch, = _make_app()
    resp = client.post("/api/tasks", json={"repo_url": "https://github.com/test/repo", "agent_types": ["code_review"]})
    assert resp.status_code == 200
    data = resp.json()
    assert "task_id" in data

def test_get_task():
    client, db_path, _ = _make_app()
    resp = client.post("/api/tasks", json={"repo_url": "https://github.com/test/repo", "agent_types": ["code_review"]})
    task_id = resp.json()["task_id"]
    resp = client.get(f"/api/tasks/{task_id}")
    assert resp.status_code == 200
    assert resp.json()["task_id"] == task_id

def test_credentials_status():
    client, db_path, _ = _make_app()
    resp = client.get("/api/credentials/status")
    assert resp.status_code == 200
    assert "configured" in resp.json()["status"]

def test_create_task_no_key():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    cred_mgr = MagicMock()
    cred_mgr.get_key.return_value = None
    cred_mgr.status.return_value = "not_configured"
    app = create_app(db_path=db_path, orchestrator=MagicMock(), cred_manager=cred_mgr)
    client = TestClient(app)
    resp = client.post("/api/tasks", json={"repo_url": "https://github.com/test/repo", "agent_types": ["code_review"]})
    assert resp.status_code == 400
    os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/api/test_api.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```python
# agentos/api/__init__.py
```

```python
# agentos/api/app.py
"""FastAPI application with REST and WebSocket endpoints."""
import asyncio
import json
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import structlog

from agentos.config import DB_PATH
from agentos.storage.database import Database
from agentos.core.orchestrator import AgentOrchestrator

logger = structlog.get_logger()


class TaskCreateRequest(BaseModel):
    repo_url: str
    agent_types: list = ["code_review", "documentation", "dependency"]


def create_app(db_path: str = DB_PATH, orchestrator=None, cred_manager=None) -> FastAPI:
    app = FastAPI(title="AgentOS", version="0.1.0")
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    db = Database(db_path)
    db.init()
    orch = orchestrator
    cred = cred_manager

    @app.get("/api/health")
    async def health():
        return {"status": "ok", "credentials": cred.status() if cred else "unknown"}

    @app.post("/api/tasks")
    async def create_task(req: TaskCreateRequest):
        if cred and not cred.get_key():
            raise HTTPException(status_code=400, detail="OpenAI API key not configured. Visit /api/credentials/setup")
        task_id = str(uuid.uuid4()) if False else None  # orchestrator creates task
        if orch:
            asyncio.create_task(orch.run(req.repo_url, req.agent_types))
        return {"task_id": "pending", "repo_url": req.repo_url, "agent_types": req.agent_types}

    @app.get("/api/tasks/{task_id}")
    async def get_task(task_id: str):
        task = db.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        runs = db.get_runs_for_task(task_id)
        return {
            "task_id": task.id, "repo_url": task.repo_url, "status": task.status,
            "agent_types": task.agent_types,
            "agents": [{"agent_type": r.agent_type, "status": r.status, "iterations": r.iterations} for r in runs],
        }

    @app.get("/api/tasks/{task_id}/result")
    async def get_task_result(task_id: str):
        task = db.get_task(task_id)
        if not task:
            raise HTTPException(status_code=404, detail="Task not found")
        runs = db.get_runs_for_task(task_id)
        return {
            "task_id": task.id, "status": task.status,
            "results": {r.agent_type: r.final_report for r in runs if r.final_report},
            "summary": task.result,
        }

    @app.get("/api/credentials/status")
    async def cred_status():
        return {"status": cred.status() if cred else "unknown"}

    @app.post("/api/credentials/setup")
    async def cred_setup(body: dict):
        if not cred:
            raise HTTPException(status_code=500, detail="Credential manager not available")
        try:
            cred.setup(body["api_key"])
            return {"status": "ok"}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

    return app


app = create_app()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/api/test_api.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/api/ tests/api/
git commit -m "feat: FastAPI REST endpoints for tasks and credentials"
```

---

### Task 16: WebSocket Real-Time Progress

**Files:**
- Modify: `agentos/api/app.py`
- Test: `tests/api/test_websocket.py`

**Interfaces:**
- Produces: `WS /api/tasks/{id}/stream` endpoint pushing agent status events

- [ ] **Step 1: Write the failing test**

```python
# tests/api/test_websocket.py
import tempfile, os
from unittest.mock import MagicMock
from fastapi.testclient import TestClient
from agentos.api.app import create_app
from agentos.storage.database import Database
from agentos.storage.models import Task

def test_websocket_connect():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app(db_path=db_path, orchestrator=MagicMock(), cred_manager=MagicMock())
    client = TestClient(app)
    db = Database(db_path)
    db.init()
    task = Task(repo_url="https://github.com/test/repo", agent_types=["code_review"])
    db.create_task(task)
    with client.websocket_connect(f"/api/tasks/{task.id}/stream") as ws:
        data = ws.receive_text()
        assert "task_id" in data
    os.unlink(db_path)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/api/test_websocket.py -v`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

Add to `agentos/api/app.py`:

```python
# Add to create_app() before the frontend mount:
    from fastapi import WebSocket, WebSocketDisconnect
    import json

    @app.websocket("/api/tasks/{task_id}/stream")
    async def task_stream(websocket: WebSocket, task_id: str):
        await websocket.accept()
        try:
            while True:
                task = db.get_task(task_id)
                if not task:
                    await websocket.send_json({"error": "task not found"})
                    break
                runs = db.get_runs_for_task(task_id)
                await websocket.send_json({
                    "task_id": task_id,
                    "status": task.status,
                    "agents": [{"agent_type": r.agent_type, "status": r.status, "iterations": r.iterations} for r in runs],
                })
                if task.status in ("completed", "failed"):
                    break
                await asyncio.sleep(2)
        except WebSocketDisconnect:
            pass
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/api/test_websocket.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add agentos/api/app.py tests/api/test_websocket.py
git commit -m "feat: WebSocket endpoint for real-time task progress"
```

---

### Task 17: Frontend Scaffolding

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/tsconfig.json`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/types/index.ts`
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/hooks/useWebSocket.ts`

**Interfaces:**
- Produces: React app with API client and WebSocket hook

- [ ] **Step 1: Write the failing test**

```typescript
// frontend/src/api/client.test.ts
import { describe, it, expect } from 'vitest';
import { apiClient } from './client';

describe('apiClient', () => {
  it('has createTask method', () => {
    expect(typeof apiClient.createTask).toBe('function');
  });
  it('has getTask method', () => {
    expect(typeof apiClient.getTask).toBe('function');
  });
  it('has getCredentialsStatus method', () => {
    expect(typeof apiClient.getCredentialsStatus).toBe('function');
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/api/client.test.ts`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```json
// frontend/package.json
{
  "name": "agentos-frontend",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "test": "vitest run",
    "preview": "vite preview"
  },
  "dependencies": {
    "react": "^18.3.0",
    "react-dom": "^18.3.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.0",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.2.0",
    "typescript": "^5.4.0",
    "vite": "^5.2.0",
    "vitest": "^1.5.0"
  }
}
```

```typescript
// frontend/vite.config.ts
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': 'http://localhost:8000' } },
});
```

```json
// frontend/tsconfig.json
{
  "compilerOptions": {
    "target": "ES2020", "module": "ESNext", "jsx": "react-jsx",
    "strict": true, "moduleResolution": "bundler", "esModuleInterop": true,
    "outDir": "dist"
  },
  "include": ["src"]
}
```

```html
<!-- frontend/index.html -->
<!DOCTYPE html>
<html lang="en">
<head><meta charset="UTF-8"><title>AgentOS</title></head>
<body><div id="root"></div><script type="module" src="/src/main.tsx"></script></body>
</html>
```

```typescript
// frontend/src/main.tsx
import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
createRoot(document.getElementById('root')!).render(<App />);
```

```typescript
// frontend/src/types/index.ts
export interface TaskStatus { task_id: string; status: string; agents: AgentInfo[]; }
export interface AgentInfo { agent_type: string; status: string; iterations: number; }
export interface TaskResult { task_id: string; status: string; results: Record<string, string>; summary: string; }
```

```typescript
// frontend/src/api/client.ts
const BASE = '/api';

export const apiClient = {
  async createTask(repoUrl: string, agentTypes: string[] = ['code_review', 'documentation', 'dependency']) {
    const resp = await fetch(`${BASE}/tasks`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ repo_url: repoUrl, agent_types: agentTypes }),
    });
    if (!resp.ok) throw new Error(await resp.text());
    return resp.json();
  },
  async getTask(taskId: string) {
    const resp = await fetch(`${BASE}/tasks/${taskId}`);
    return resp.json();
  },
  async getTaskResult(taskId: string) {
    const resp = await fetch(`${BASE}/tasks/${taskId}/result`);
    return resp.json();
  },
  async getCredentialsStatus() {
    const resp = await fetch(`${BASE}/credentials/status`);
    return resp.json();
  },
  async setupCredential(apiKey: string) {
    const resp = await fetch(`${BASE}/credentials/setup`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key: apiKey }),
    });
    return resp.json();
  },
};
```

```typescript
// frontend/src/hooks/useWebSocket.ts
import { useEffect, useState, useRef } from 'react';
import type { TaskStatus } from '../types';

export function useTaskWebSocket(taskId: string | null) {
  const [status, setStatus] = useState<TaskStatus | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    if (!taskId) return;
    const ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/api/tasks/${taskId}/stream`);
    wsRef.current = ws;
    ws.onmessage = (e) => setStatus(JSON.parse(e.data));
    ws.onclose = () => { /* reconnect logic could go here */ };
    return () => ws.close();
  }, [taskId]);

  return status;
}
```

```typescript
// frontend/src/App.tsx
import React from 'react';
export default function App() {
  return <div><h1>AgentOS</h1><p>Multi-agent workbench</p></div>;
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npm install && npx vitest run src/api/client.test.ts`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/
git commit -m "feat: frontend scaffolding with API client and WebSocket hook"
```

---

### Task 18: Frontend Components

**Files:**
- Create: `frontend/src/components/RepoInput.tsx`
- Create: `frontend/src/components/TaskDetail.tsx`
- Create: `frontend/src/components/AgentCard.tsx`
- Create: `frontend/src/components/ReportView.tsx`
- Create: `frontend/src/components/CredentialManager.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Consumes: `apiClient`, `useTaskWebSocket`
- Produces: Full WebUI with all pages

- [ ] **Step 1: Write the failing test**

```typescript
// frontend/src/components/RepoInput.test.tsx
import { describe, it, expect } from 'vitest';
import { render, screen } from '@testing-library/react';
import RepoInput from './RepoInput';

describe('RepoInput', () => {
  it('renders input and button', () => {
    render(<RepoInput onSubmit={() => {}} />);
    expect(screen.getByPlaceholderText(/github\.com/)).toBeTruthy();
    expect(screen.getByText(/Start Analysis/i)).toBeTruthy();
  });
});
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd frontend && npx vitest run src/components/RepoInput.test.tsx`
Expected: FAIL

- [ ] **Step 3: Write minimal implementation**

```typescript
// frontend/src/components/RepoInput.tsx
import React, { useState } from 'react';

export default function RepoInput({ onSubmit }: { onSubmit: (url: string) => void }) {
  const [url, setUrl] = useState('');
  return (
    <div>
      <input
        type="text"
        placeholder="https://github.com/owner/repo"
        value={url}
        onChange={(e) => setUrl(e.target.value)}
        style={{ width: '400px', padding: '8px' }}
      />
      <button onClick={() => onSubmit(url)} style={{ marginLeft: '8px', padding: '8px 16px' }}>
        Start Analysis
      </button>
    </div>
  );
}
```

```typescript
// frontend/src/components/AgentCard.tsx
import React from 'react';
import type { AgentInfo } from '../types';

export default function AgentCard({ agent }: { agent: AgentInfo }) {
  const colors: Record<string, string> = {
    pending: '#999', running: '#2196F3', done: '#4CAF50',
    failed: '#F44336', timeout: '#FF9800', guardrail_violation: '#9C27B0',
  };
  return (
    <div style={{ border: '1px solid #ddd', borderRadius: '8px', padding: '16px', margin: '8px' }}>
      <h3>{agent.agent_type}</h3>
      <span style={{ color: colors[agent.status] || '#999', fontWeight: 'bold' }}>{agent.status}</span>
      <p>Iterations: {agent.iterations}</p>
    </div>
  );
}
```

```typescript
// frontend/src/components/TaskDetail.tsx
import React from 'react';
import { useTaskWebSocket } from '../hooks/useWebSocket';
import AgentCard from './AgentCard';

export default function TaskDetail({ taskId }: { taskId: string }) {
  const status = useTaskWebSocket(taskId);
  if (!status) return <div>Connecting...</div>;
  return (
    <div>
      <h2>Task: {status.task_id}</h2>
      <p>Status: {status.status}</p>
      <div style={{ display: 'flex', flexWrap: 'wrap' }}>
        {status.agents.map((a) => <AgentCard key={a.agent_type} agent={a} />)}
      </div>
    </div>
  );
}
```

```typescript
// frontend/src/components/ReportView.tsx
import React, { useState, useEffect } from 'react';
import { apiClient } from '../api/client';

export default function ReportView({ taskId }: { taskId: string }) {
  const [result, setResult] = useState<any>(null);
  const [activeTab, setActiveTab] = useState('code_review');

  useEffect(() => {
    apiClient.getTaskResult(taskId).then(setResult);
  }, [taskId]);

  if (!result) return <div>Loading report...</div>;
  const types = Object.keys(result.results || {});

  return (
    <div>
      <h2>Analysis Report</h2>
      <p>{result.summary}</p>
      <div style={{ display: 'flex', gap: '8px', marginBottom: '16px' }}>
        {types.map((t) => (
          <button key={t} onClick={() => setActiveTab(t)}
            style={{ fontWeight: activeTab === t ? 'bold' : 'normal' }}>{t}</button>
        ))}
      </div>
      <pre style={{ background: '#f5f5f5', padding: '16px', overflow: 'auto', maxHeight: '500px' }}>
        {result.results?.[activeTab] || 'No report available'}
      </pre>
    </div>
  );
}
```

```typescript
// frontend/src/components/CredentialManager.tsx
import React, { useState, useEffect } from 'react';
import { apiClient } from '../api/client';

export default function CredentialManager() {
  const [status, setStatus] = useState('');
  const [key, setKey] = useState('');

  useEffect(() => { apiClient.getCredentialsStatus().then((r) => setStatus(r.status)); }, []);

  return (
    <div>
      <h2>Credential Management</h2>
      <p>Status: {status}</p>
      <input type="password" placeholder="sk-..." value={key} onChange={(e) => setKey(e.target.value)} />
      <button onClick={async () => { await apiClient.setupCredential(key); alert('Saved'); }}>Save Key</button>
    </div>
  );
}
```

```typescript
// frontend/src/App.tsx
import React, { useState } from 'react';
import RepoInput from './components/RepoInput';
import TaskDetail from './components/TaskDetail';
import ReportView from './components/ReportView';
import CredentialManager from './components/CredentialManager';
import { apiClient } from './api/client';

export default function App() {
  const [taskId, setTaskId] = useState<string | null>(null);
  const [view, setView] = useState<'home' | 'task' | 'report' | 'credentials'>('home');

  const handleSubmit = async (url: string) => {
    const result = await apiClient.createTask(url);
    setTaskId(result.task_id);
    setView('task');
  };

  return (
    <div style={{ maxWidth: '900px', margin: '0 auto', padding: '20px' }}>
      <h1>AgentOS</h1>
      <nav style={{ marginBottom: '20px' }}>
        <button onClick={() => setView('home')}>Home</button>
        <button onClick={() => setView('credentials')}>Credentials</button>
      </nav>
      {view === 'home' && <RepoInput onSubmit={handleSubmit} />}
      {view === 'task' && taskId && <TaskDetail taskId={taskId} />}
      {view === 'report' && taskId && <ReportView taskId={taskId} />}
      {view === 'credentials' && <CredentialManager />}
    </div>
  );
}
```

- [ ] **Step 4: Run test to verify it passes**

Run: `cd frontend && npx vitest run src/components/RepoInput.test.tsx`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add frontend/src/
git commit -m "feat: frontend components (RepoInput, TaskDetail, AgentCard, ReportView, CredentialManager)"
```

---

### Task 19: Dockerfile

**Files:**
- Create: `Dockerfile`
- Create: `.dockerignore`

**Interfaces:**
- Produces: Multi-stage Docker image buildable with `docker build -t agentos .`

- [ ] **Step 1: Write the failing test**

```bash
# Test: Docker build succeeds
docker build -t agentos . && echo "BUILD OK" || echo "BUILD FAILED"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker build -t agentos .`
Expected: FAIL (no Dockerfile)

- [ ] **Step 3: Write minimal implementation**

```dockerfile
# Dockerfile
FROM node:20-alpine AS frontend-builder
WORKDIR /app/frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y --no-install-recommends git && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY agentos/ ./agentos/
COPY --from=frontend-builder /app/frontend/dist ./frontend/dist
RUN mkdir -p /app/data /app/tmp /app/logs
EXPOSE 8000
CMD ["uvicorn", "agentos.api.app:app", "--host", "0.0.0.0", "--port", "8000"]
```

```text
# .dockerignore
__pycache__
*.pyc
.env
data/
tmp/
logs/
.venv/
node_modules/
frontend/node_modules/
.pytest_cache/
htmlcov/
.coverage
.git
```

- [ ] **Step 4: Run test to verify it passes**

Run: `docker build -t agentos . && echo "BUILD OK"`
Expected: `BUILD OK`

- [ ] **Step 5: Commit**

```bash
git add Dockerfile .dockerignore
git commit -m "feat: multi-stage Dockerfile for backend + frontend"
```

---

### Task 20: GitLab CI

**Files:**
- Create: `.gitlab-ci.yml`

**Interfaces:**
- Produces: CI pipeline with `unit-test` and `build` jobs

- [ ] **Step 1: Write the failing test**

```bash
# Test: CI config is valid YAML with unit-test job
python -c "import yaml; d=yaml.safe_load(open('.gitlab-ci.yml')); assert 'unit-test' in d; print('CI OK')"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -c "import yaml; d=yaml.safe_load(open('.gitlab-ci.yml')); assert 'unit-test' in d"`
Expected: FAIL (file not found)

- [ ] **Step 3: Write minimal implementation**

```yaml
# .gitlab-ci.yml
stages:
  - test
  - build

unit-test:
  stage: test
  image: python:3.12-slim
  before_script:
    - apt-get update && apt-get install -y --no-install-recommends git
    - pip install -r requirements.txt
  script:
    - pytest tests/ --cov=agentos --cov-report=term-missing --cov-fail-under=80
  coverage: '/TOTAL.*\s(\d+\%)$/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml

build:
  stage: build
  image: docker:24
  services:
    - docker:24-dind
  script:
    - docker build -t agentos:$CI_COMMIT_SHORT_SHA .
  only:
    - main
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -c "import yaml; d=yaml.safe_load(open('.gitlab-ci.yml')); assert 'unit-test' in d; print('CI OK')"`
Expected: `CI OK`

- [ ] **Step 5: Commit**

```bash
git add .gitlab-ci.yml
git commit -m "ci: GitLab CI with unit-test and build jobs"
```

---

### Task 21: README

**Files:**
- Create: `README.md`

**Interfaces:**
- Produces: Complete README with all required sections

- [ ] **Step 1: Write the failing test**

```bash
# Test: README has required sections
grep -q "Installation" README.md && grep -q "Running" README.md && grep -q "Security" README.md && grep -q "Distribution" README.md && echo "README OK"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `grep -q "Installation" README.md`
Expected: FAIL (file not found)

- [ ] **Step 3: Write minimal implementation**

```markdown
# AgentOS 多智能体工作台

> Multi-agent workbench for software engineering knowledge tasks: code review, documentation generation, and dependency audit.

## Overview

AgentOS is a multi-agent workbench where you submit a public Git repository URL and three specialized AI agents autonomously analyze it in parallel:

- **CodeReviewAgent**: Identifies code smells, security risks, and improvement opportunities
- **DocumentationAgent**: Generates README, API docs, and architecture documentation
- **DependencyAgent**: Checks dependencies for vulnerabilities and outdated versions

Each agent runs a hand-coded ReAct (Reason-Act-Observe) loop, autonomously calling tools to explore the codebase.

## Installation

### Prerequisites
- Docker 20+ (recommended) or Python 3.12 + Node.js 20

### Docker (Recommended)
```bash
docker build -t agentos .
docker run -p 8000:8000 -v agentos_data:/app/data agentos
```

### Local Development
```bash
pip install -r requirements.txt
cd frontend && npm install && npm run build && cd ..
make run
```

## Running

1. Open `http://localhost:8000` in your browser
2. Configure your OpenAI API key (see Security below)
3. Enter a public Git repository URL
4. Select agents (or use all three)
5. Click "Start Analysis"
6. View real-time progress and final reports

## Security

### API Key Configuration

AgentOS uses dual storage for your OpenAI API key:
- **Primary**: OS keyring (Windows Credential Manager)
- **Fallback**: `.env` file (plaintext, file permission 600)

**Never** use `export OPENAI_API_KEY=...` in your shell — it enters shell history.

**Docker**: Set key via environment variable or WebUI credential manager:
```bash
docker run -p 8000:8000 -e OPENAI_API_KEY=sk-... -v agentos_data:/app/data agentos
```

**Key management commands** (via WebUI or API):
- Setup: `POST /api/credentials/setup` with `{"api_key": "sk-..."}`
- Status: `GET /api/credentials/status` (shows `configured (sk-****1234)`, never plaintext)
- Clear: Remove via WebUI

### Security Boundaries
- API key is never hardcoded in source code
- API key is never committed to Git (`.env` in `.gitignore`)
- API key is never logged in plaintext (structlog mask filter)
- Agent tool calls are sandboxed to the cloned repo directory (path traversal blocked by Guardrails)
- Agent iterations are capped (MAX_ITERATIONS=10) to prevent infinite loops

## Distribution

### Docker Image
```bash
docker build -t agentos .
docker run -p 8000:8000 -v agentos_data:/app/data agentos
```

### Public Deployment
Deployed on Render: [https://agentos.onrender.com](https://agentos.onrender.com)

Set `OPENAI_API_KEY` as an environment variable in Render Dashboard.

### Known Limitations
- Public Git repositories only (no private repos without additional credentials)
- Render free tier sleeps after 15 min inactivity (cold start ~30s)
- Max repo size: 50MB
- Max files analyzed: 500 (larger repos are sampled)

## Directory Structure
```
agentos/           # Python backend
  core/            # Agent kernel (BaseAgent, Orchestrator, ToolRegistry, Guardrails)
  agents/          # Three agents
  tools/           # File, package, web tools
  credentials/     # CredentialManager
  storage/         # SQLite persistence
  api/             # FastAPI app
tests/             # pytest test suite
frontend/          # React + TypeScript WebUI
Dockerfile         # Multi-stage container build
.gitlab-ci.yml     # CI pipeline (unit-test + build)
```

## Development
```bash
make test       # Run tests
make test-cov   # Run tests with coverage (≥80% required)
make run        # Start dev server
```

## License
MIT
```

- [ ] **Step 4: Run test to verify it passes**

Run: `grep -q "Installation" README.md && grep -q "Running" README.md && grep -q "Security" README.md && grep -q "Distribution" README.md && echo "README OK"`
Expected: `README OK`

- [ ] **Step 5: Commit**

```bash
git add README.md
git commit -m "docs: complete README with installation, running, security, distribution sections"
```

---

## Self-Review Checklist

After all tasks are complete, verify:

- [ ] All SPEC.md functional requirements have corresponding tasks
- [ ] No TBD/TODO/placeholders in any task
- [ ] Type names consistent across tasks (e.g., `TaskContext` not `TaskCtx`)
- [ ] `make test` passes with ≥80% coverage
- [ ] `docker build` succeeds
- [ ] `.gitlab-ci.yml` has `unit-test` job
- [ ] README has all required sections
- [ ] No API key hardcoded anywhere in source
- [ ] `.env` in `.gitignore`
