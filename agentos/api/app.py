"""FastAPI application with REST and WebSocket endpoints."""
import asyncio
import json
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

import structlog

from agentos.config import DB_PATH
from agentos.storage.database import Database
from agentos.storage.models import Task
from agentos.core.orchestrator import AgentOrchestrator
from agentos.core.llm_client import OpenAIClient
from agentos.core.tool_registry import ToolRegistry
from agentos.tools.file_tools import register_file_tools
from agentos.tools.package_tools import register_package_tools
from agentos.tools.web_tools import register_web_tools
from agentos.agents.code_review import CodeReviewAgent
from agentos.agents.documentation import DocumentationAgent
from agentos.agents.dependency import DependencyAgent
from agentos.credentials.manager import CredentialManager

_SK_PATTERN = re.compile(r"sk-[a-zA-Z0-9]{20,}")


def _redact_secrets(logger, method_name, event_dict):
    for key, value in list(event_dict.items()):
        if isinstance(value, str):
            event_dict[key] = _SK_PATTERN.sub("sk-***REDACTED***", value)
    return event_dict


structlog.configure(
    processors=[
        structlog.processors.add_log_level,
        _redact_secrets,
        structlog.processors.JSONRenderer(),
    ]
)

logger = structlog.get_logger()


class TaskCreateRequest(BaseModel):
    repo_url: str
    agent_types: list = ["code_review", "documentation", "dependency"]


def _build_tool_registry(repo_path: str) -> ToolRegistry:
    reg = ToolRegistry()
    register_file_tools(reg, repo_path)
    register_package_tools(reg)
    register_web_tools(reg)
    return reg


def _build_agents(db: Database, cred_manager) -> tuple:
    key = cred_manager.get_key() or ""
    model = "gpt-4o-mini"
    try:
        from agentos.config import OPENAI_MODEL
        model = OPENAI_MODEL
    except Exception:
        pass
    llm = OpenAIClient(api_key=key, model=model)
    dummy_reg = ToolRegistry()
    agents = {
        "code_review": CodeReviewAgent(llm_client=llm, tool_registry=dummy_reg, db=db),
        "documentation": DocumentationAgent(llm_client=llm, tool_registry=dummy_reg, db=db),
        "dependency": DependencyAgent(llm_client=llm, tool_registry=dummy_reg, db=db),
    }
    return agents, llm


def create_app(db_path: str = DB_PATH, orchestrator=None, cred_manager=None) -> FastAPI:
    db = Database(db_path)
    db.init()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = db
        yield
        db.close()

    app = FastAPI(title="AgentOS", version="0.1.0", lifespan=lifespan)
    app.state.db = db
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

    cred = cred_manager or CredentialManager()
    orch = orchestrator
    if orch is None:
        try:
            agents, llm = _build_agents(db, cred)
            orch = AgentOrchestrator(db=db, agents=agents, tool_factory=_build_tool_registry, llm_client=llm)
        except Exception as e:
            logger.error("orchestrator_init_failed", error=str(e))
            orch = None

    @app.get("/api/health")
    async def health():
        db_status = "connected"
        try:
            db.get_task("health-check-nonexistent")
        except Exception:
            db_status = "disconnected"
        return {"status": "ok", "credentials": cred.status() if cred else "unknown", "database": db_status}

    @app.post("/api/tasks")
    async def create_task(req: TaskCreateRequest):
        if cred and not cred.get_key():
            raise HTTPException(status_code=400, detail="OpenAI API key not configured. Visit /api/credentials/setup")
        task = Task(repo_url=req.repo_url, agent_types=req.agent_types)
        db.create_task(task)
        if orch:
            coro = orch.run(req.repo_url, req.agent_types, task_id=task.id)
            if asyncio.iscoroutine(coro):
                bg = asyncio.create_task(coro)
                bg.add_done_callback(lambda t: t.exception() and logger.error("orchestrator_task_failed", error=str(t.exception())))
        return {"task_id": task.id, "repo_url": req.repo_url, "agent_types": req.agent_types}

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

    @app.post("/api/credentials/update")
    async def cred_update(body: dict):
        if not cred:
            raise HTTPException(status_code=500, detail="Credential manager not available")
        try:
            cred.update(body["old_key"], body["new_key"])
            return {"status": "ok"}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        except KeyError:
            raise HTTPException(status_code=400, detail="old_key and new_key required")

    @app.post("/api/credentials/clear")
    async def cred_clear():
        if not cred:
            raise HTTPException(status_code=500, detail="Credential manager not available")
        cred.clear()
        return {"status": "ok"}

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

    frontend_dist = Path(__file__).resolve().parent.parent.parent / "frontend" / "dist"
    if frontend_dist.exists():
        app.mount("/", StaticFiles(directory=str(frontend_dist), html=True), name="frontend")

    return app


app = create_app()
