from agentos.core.guardrails import Guardrails, GuardrailResult
from agentos.core.tool_registry import ToolCall

def test_allows_valid_call():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments={"path": "/tmp/repo/a.py"}), iteration=1)
    assert result.allowed is True

def test_blocks_unknown_tool():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="hack", arguments={}), iteration=1)
    assert result.allowed is False
    assert result.violation_type == "unknown_tool"

def test_blocks_path_traversal():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments={"path": "/tmp/repo/../../etc/passwd"}), iteration=1)
    assert result.allowed is False
    assert result.violation_type == "path_traversal"

def test_blocks_max_iterations():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo", max_iterations=5)
    result = g.check(ToolCall(name="read_file", arguments={"path": "/tmp/repo/a.py"}), iteration=5)
    assert result.allowed is False
    assert result.violation_type == "max_iterations"

def test_blocks_non_repo_path():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments={"path": "/etc/passwd"}), iteration=1)
    assert result.allowed is False
    assert result.violation_type == "path_traversal"

def test_blocks_sibling_repo_path():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments={"path": "/tmp/repo-evil/x"}), iteration=1)
    assert result.allowed is False
    assert result.violation_type == "path_traversal"

def test_never_throw_defaults_allow():
    g = Guardrails(allowed_tools=["read_file"], repo_path="/tmp/repo")
    result = g.check(ToolCall(name="read_file", arguments=None), iteration=1)
    assert result.allowed is True
