"""SQLite persistence layer for AgentOS."""
import json
import sqlite3
import threading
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
        self._lock = threading.RLock()

    def _connect(self) -> sqlite3.Connection:
        if self._conn is None:
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
            self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        return self._conn

    def init(self):
        with self._lock:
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

    def close(self):
        with self._lock:
            if self._conn is not None:
                self._conn.close()
                self._conn = None

    def create_task(self, task: Task):
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT INTO tasks (id, repo_url, agent_types, status, created_at) VALUES (?,?,?,?,?)",
                (task.id, task.repo_url, json.dumps(task.agent_types), task.status, task.created_at.isoformat()),
            )
            conn.commit()

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._lock:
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
        with self._lock:
            conn = self._connect()
            conn.execute(
                "UPDATE tasks SET status=?, completed_at=?, error=?, result=? WHERE id=?",
                (task.status, task.completed_at.isoformat() if task.completed_at else None,
                 task.error, task.result, task.id),
            )
            conn.commit()

    def create_agent_run(self, run: AgentRun):
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT INTO agent_runs (id, task_id, agent_type, status, iterations, started_at) VALUES (?,?,?,?,?,?)",
                (run.id, run.task_id, run.agent_type, run.status, run.iterations,
                 run.started_at.isoformat() if run.started_at else None),
            )
            conn.commit()

    def get_agent_run(self, run_id: str) -> Optional[AgentRun]:
        with self._lock:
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
        with self._lock:
            conn = self._connect()
            conn.execute(
                "UPDATE agent_runs SET status=?, iterations=?, completed_at=?, final_report=?, error=?, guardrail_log=? WHERE id=?",
                (run.status, run.iterations,
                 run.completed_at.isoformat() if run.completed_at else None,
                 run.final_report, run.error, run.guardrail_log, run.id),
            )
            conn.commit()

    def get_runs_for_task(self, task_id: str) -> list:
        with self._lock:
            conn = self._connect()
            rows = conn.execute("SELECT * FROM agent_runs WHERE task_id=?", (task_id,)).fetchall()
            return [self.get_agent_run(r["id"]) for r in rows]

    def create_message(self, msg: Message):
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT INTO messages (id, agent_run_id, role, content, iteration, created_at) VALUES (?,?,?,?,?,?)",
                (msg.id, msg.agent_run_id, msg.role, msg.content, msg.iteration, msg.created_at.isoformat()),
            )
            conn.commit()

    def create_tool_call(self, tc: ToolCallRecord):
        with self._lock:
            conn = self._connect()
            conn.execute(
                "INSERT INTO tool_calls (id, message_id, tool_name, input, output, success, error, duration_ms, created_at) VALUES (?,?,?,?,?,?,?,?,?)",
                (tc.id, tc.message_id, tc.tool_name, json.dumps(tc.input), tc.output, tc.success,
                 tc.error, tc.duration_ms, tc.created_at.isoformat()),
            )
            conn.commit()

    def get_messages_for_run(self, run_id: str) -> list:
        with self._lock:
            conn = self._connect()
            rows = conn.execute("SELECT * FROM messages WHERE agent_run_id=? ORDER BY iteration", (run_id,)).fetchall()
            return [Message(id=r["id"], agent_run_id=r["agent_run_id"], role=r["role"],
                            content=r["content"], iteration=r["iteration"], created_at=_dt(r["created_at"])) for r in rows]
