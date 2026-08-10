"""Central orchestrator for parallel multi-agent dispatch."""
import asyncio
import json
import os
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import structlog

from agentos.config import TMP_DIR, CLONE_TIMEOUT_SECONDS, MAX_REPO_SIZE_MB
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


def _validate_repo_url(repo_url: str) -> None:
    parsed = urlparse(repo_url)
    if parsed.scheme not in ("https", "http", "git", "ssh"):
        raise ValueError(f"Invalid repo URL scheme: {parsed.scheme}. Only https/http/git/ssh allowed.")
    if not parsed.netloc:
        raise ValueError("Invalid repo URL: missing host.")


def _dir_size_mb(path: str) -> float:
    total = 0
    for root, _, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total / (1024 * 1024)


def git_clone(repo_url: str, dest: str) -> str:
    _validate_repo_url(repo_url)
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    last_err = None
    for attempt in range(2):
        if attempt > 0:
            shutil.rmtree(dest, ignore_errors=True)
        result = subprocess.run(
            ["git", "clone", "--depth", "1", repo_url, dest],
            capture_output=True, text=True, timeout=CLONE_TIMEOUT_SECONDS,
        )
        if result.returncode == 0:
            break
        last_err = result.stderr
    else:
        raise RuntimeError(f"git clone failed after retry: {last_err}")

    size_mb = _dir_size_mb(dest)
    if size_mb > MAX_REPO_SIZE_MB:
        shutil.rmtree(dest, ignore_errors=True)
        raise RuntimeError(f"Repository size {size_mb:.1f}MB exceeds limit {MAX_REPO_SIZE_MB}MB")
    return dest


class AgentOrchestrator:
    def __init__(self, db: Database, agents: dict, tool_factory=None, llm_client=None):
        self.db = db
        self.agents = agents  # agent_type -> BaseAgent instance
        self.tool_factory = tool_factory  # callable(repo_path) -> ToolRegistry
        self.llm_client = llm_client  # optional LLM client for summary generation

    async def run(self, repo_url: str, agent_types: list, task_id: str = "") -> TaskResult:
        if task_id:
            task = self.db.get_task(task_id)
            if not task:
                return TaskResult(task_id=task_id, status="failed", error="Task not found")
        else:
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
            task.completed_at = datetime.now(timezone.utc)
            self.db.update_task(task)
            return TaskResult(task_id=task.id, status="failed", error=str(e))

        async def _run_agent(agent_type: str, agent: BaseAgent) -> tuple:
            try:
                if self.tool_factory:
                    agent.registry = self.tool_factory(clone_dir)
                ctx = TaskContext(repo_path=clone_dir, task_id=task.id, agent_type=agent_type)
                result = await asyncio.to_thread(agent.run, ctx)
                return agent_type, result
            except Exception as e:
                logger.error("agent_failed", agent=agent_type, error=str(e))
                return agent_type, AgentResult(final_report=f"Agent failed: {e}", status="failed")

        tasks = [_run_agent(at, self.agents[at]) for at in agent_types if at in self.agents]
        results = await asyncio.gather(*tasks)

        agent_results = {at: r for at, r in results}
        summary_parts = [f"{at}: {r.status}" for at, r in agent_results.items()]
        fallback_summary = "; ".join(summary_parts)

        summary = fallback_summary
        if self.llm_client:
            try:
                reports = "; ".join(f"{at}: {r.final_report}" for at, r in agent_results.items())
                llm_resp = self.llm_client.chat(
                    messages=[{"role": "user", "content": f"Summarize the following agent reports: {reports}"}],
                    tools=[],
                )
                if llm_resp.content:
                    summary = llm_resp.content
            except Exception as e:
                logger.error("llm_summary_failed", error=str(e))
                summary = fallback_summary

        task.status = "completed"
        task.result = json.dumps({"summary": summary})
        task.completed_at = datetime.now(timezone.utc)
        self.db.update_task(task)

        shutil.rmtree(clone_dir, ignore_errors=True)

        return TaskResult(task_id=task.id, status="completed", agent_results=agent_results, summary=summary)
