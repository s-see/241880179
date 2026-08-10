import tempfile, os
from agentos.agents.code_review import CodeReviewAgent
from agentos.core.llm_client import MockLLM, LLMResponse
from agentos.core.tool_registry import ToolRegistry
from agentos.tools.file_tools import register_file_tools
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
    with open(os.path.join(repo, "main.py"), "w") as f:
        f.write("def foo(): pass\n")
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    return db, repo, reg, db_path

def test_code_review_agent_runs():
    db, repo, reg, db_path = _setup()
    mock = MockLLM()
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "list_files", "arguments": {"path": "."}}]))
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "read_file", "arguments": {"path": "main.py"}}]))
    mock.add_response(LLMResponse(content='{"summary":"ok","issues":[],"metrics":{"files_analyzed":1,"issues_found":0}}', tool_calls=[]))

    agent = CodeReviewAgent(llm_client=mock, tool_registry=reg, db=db)
    ctx = TaskContext(repo_path=repo, agent_type="code_review")
    result = agent.run(ctx)
    assert result.status == "done"
    assert "summary" in result.final_report
    db.close()
    os.unlink(db_path)

def test_code_review_allowed_tools():
    db, repo, reg, db_path = _setup()
    mock = MockLLM()
    agent = CodeReviewAgent(llm_client=mock, tool_registry=reg, db=db)
    tools = agent.get_allowed_tools()
    assert "list_files" in tools
    assert "read_file" in tools
    assert "search_code" in tools
    assert "analyze_structure" in tools
    db.close()
    os.unlink(db_path)
