import tempfile, os, asyncio
from unittest.mock import MagicMock, patch
from agentos.core.orchestrator import AgentOrchestrator, TaskResult
from agentos.core.llm_client import MockLLM, LLMResponse
from agentos.core.tool_registry import ToolRegistry
from agentos.tools.file_tools import register_file_tools
from agentos.storage.database import Database
from agentos.agents.code_review import CodeReviewAgent
from agentos.agents.documentation import DocumentationAgent
from agentos.agents.dependency import DependencyAgent

def _make_repo():
    tmpdir = tempfile.mkdtemp()
    repo = os.path.join(tmpdir, "repo")
    os.makedirs(repo)
    with open(os.path.join(repo, "main.py"), "w") as f:
        f.write("print('hello')\n")
    return tmpdir, repo

def test_orchestrator_runs_all_agents():
    tmpdir, repo = _make_repo()
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()

    def make_agent(cls):
        reg = ToolRegistry()
        register_file_tools(reg, repo)
        mock = MockLLM()
        mock.add_response(LLMResponse(content="", tool_calls=[{"name": "list_files", "arguments": {"path": "."}}]))
        mock.add_response(LLMResponse(content="report done", tool_calls=[]))
        return cls(llm_client=mock, tool_registry=reg, db=db)

    agents = {
        "code_review": make_agent(CodeReviewAgent),
        "documentation": make_agent(DocumentationAgent),
        "dependency": make_agent(DependencyAgent),
    }

    orch = AgentOrchestrator(db=db, agents=agents)
    with patch("agentos.core.orchestrator.git_clone") as mock_clone:
        mock_clone.return_value = repo
        result = asyncio.run(orch.run("https://github.com/test/repo", ["code_review", "documentation", "dependency"]))

    assert result.status == "completed"
    assert len(result.agent_results) == 3
    db.close()
    os.unlink(db_path)

def test_orchestrator_partial_failure():
    tmpdir, repo = _make_repo()
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db = Database(db_path)
    db.init()

    reg = ToolRegistry()
    register_file_tools(reg, repo)
    good_mock = MockLLM()
    good_mock.add_response(LLMResponse(content="ok", tool_calls=[]))
    bad_mock = MockLLM()  # exhausted, will raise

    agents = {
        "code_review": CodeReviewAgent(llm_client=good_mock, tool_registry=reg, db=db),
        "documentation": DocumentationAgent(llm_client=bad_mock, tool_registry=reg, db=db),
    }

    orch = AgentOrchestrator(db=db, agents=agents)
    with patch("agentos.core.orchestrator.git_clone") as mock_clone:
        mock_clone.return_value = repo
        result = asyncio.run(orch.run("https://github.com/test/repo", ["code_review", "documentation"]))

    assert result.status == "completed"
    statuses = {r.status for r in result.agent_results.values()}
    assert "done" in statuses
    assert "failed" in statuses
    db.close()
    os.unlink(db_path)
