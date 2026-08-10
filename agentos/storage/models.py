"""Data models for AgentOS persistence."""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
import uuid


def _uuid() -> str:
    return str(uuid.uuid4())


def _now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class Task:
    id: str = field(default_factory=_uuid)
    repo_url: str = ""
    agent_types: list = field(default_factory=list)
    status: str = "pending"  # pending | running | completed | failed
    created_at: datetime = field(default_factory=_now)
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
    created_at: datetime = field(default_factory=_now)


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
    created_at: datetime = field(default_factory=_now)
