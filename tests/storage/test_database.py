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
    db.close()
    os.unlink(path)

def test_update_task_status():
    db, path = _make_db()
    task = Task(repo_url="https://github.com/x/y", agent_types=["code_review"])
    db.create_task(task)
    task.status = "running"
    db.update_task(task)
    fetched = db.get_task(task.id)
    assert fetched.status == "running"
    db.close()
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
    db.close()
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
    db.close()
    os.unlink(path)
