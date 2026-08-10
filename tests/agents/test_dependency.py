import tempfile, os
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
    db.close()
    os.unlink(db_path)

def test_dependency_allowed_tools():
    db, repo, reg, db_path = _setup()
    agent = DependencyAgent(llm_client=MockLLM(), tool_registry=reg, db=db)
    tools = agent.get_allowed_tools()
    assert "list_files" in tools
    assert "read_file" in tools
    assert "check_package" in tools
    assert "search_web" in tools
    db.close()
    os.unlink(db_path)
