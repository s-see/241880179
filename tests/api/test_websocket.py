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
    db.close()
    app.state.db.close()
    os.unlink(db_path)


def test_websocket_task_not_found():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app(db_path=db_path, orchestrator=MagicMock(), cred_manager=MagicMock())
    client = TestClient(app)
    with client.websocket_connect("/api/tasks/nonexistent-id/stream") as ws:
        data = ws.receive_json()
        assert data["error"] == "task not found"
    app.state.db.close()
    try:
        os.unlink(db_path)
    except PermissionError:
        pass


def test_websocket_completed_task():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    app = create_app(db_path=db_path, orchestrator=MagicMock(), cred_manager=MagicMock())
    client = TestClient(app)
    db = Database(db_path)
    db.init()
    task = Task(repo_url="https://github.com/test/repo", agent_types=["code_review"], status="completed")
    db.create_task(task)
    with client.websocket_connect(f"/api/tasks/{task.id}/stream") as ws:
        data = ws.receive_json()
        assert data["status"] == "completed"
    db.close()
    app.state.db.close()
    os.unlink(db_path)
