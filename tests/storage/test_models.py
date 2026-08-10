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
