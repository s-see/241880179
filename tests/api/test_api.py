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
    try:
        os.unlink(db_path)
    except PermissionError:
        pass
