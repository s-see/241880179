import tempfile, os
from agentos.agents.documentation import DocumentationAgent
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
        f.write("print('hello')\n")
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    return db, repo, reg, db_path

def test_documentation_agent_runs():
    db, repo, reg, db_path = _setup()
    mock = MockLLM()
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "list_files", "arguments": {"path": "."}}]))
    mock.add_response(LLMResponse(content="", tool_calls=[{"name": "read_file", "arguments": {"path": "main.py"}}]))
    mock.add_response(LLMResponse(content="# Project Documentation\n\n## Overview\nTest\n\n## Installation\npip install\n\n## Usage\npython main.py\n\n## API\nNone", tool_calls=[]))

    agent = DocumentationAgent(llm_client=mock, tool_registry=reg, db=db)
    ctx = TaskContext(repo_path=repo, agent_type="documentation")
    result = agent.run(ctx)
    assert result.status == "done"
    assert "Overview" in result.final_report
    db.close()
    os.unlink(db_path)

def test_documentation_allowed_tools():
    db, repo, reg, db_path = _setup()
    agent = DocumentationAgent(llm_client=MockLLM(), tool_registry=reg, db=db)
    tools = agent.get_allowed_tools()
    assert "list_files" in tools
    assert "read_file" in tools
    assert "search_code" in tools
    db.close()
    os.unlink(db_path)
