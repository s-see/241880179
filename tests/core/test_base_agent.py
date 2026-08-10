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
    db.close()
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
    db.close()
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
    db.close()
    os.unlink(db_path)
