import tempfile, os
from agentos.tools.file_tools import register_file_tools
from agentos.core.tool_registry import ToolRegistry, ToolCall

def _make_repo():
    tmpdir = tempfile.mkdtemp()
    os.makedirs(os.path.join(tmpdir, "src"))
    with open(os.path.join(tmpdir, "src", "main.py"), "w") as f:
        f.write("def hello():\n    print('hello world')\n")
    with open(os.path.join(tmpdir, "README.md"), "w") as f:
        f.write("# Test Repo\n")
    return tmpdir

def test_list_files():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="list_files", arguments={"path": "."}))
    assert result.success
    assert "main.py" in result.output
    assert "README.md" in result.output

def test_read_file():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="read_file", arguments={"path": "README.md"}))
    assert result.success
    assert "Test Repo" in result.output

def test_search_code():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="search_code", arguments={"pattern": "hello", "file_glob": "*.py"}))
    assert result.success
    assert "hello" in result.output

def test_analyze_structure():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="analyze_structure", arguments={"path": "."}))
    assert result.success
    assert "python" in result.output.lower() or "py" in result.output.lower()

def test_read_file_not_found():
    repo = _make_repo()
    reg = ToolRegistry()
    register_file_tools(reg, repo)
    result = reg.execute(ToolCall(name="read_file", arguments={"path": "nonexistent.py"}))
    assert result.success is False
    assert "not found" in result.error.lower() or "no such file" in result.error.lower()
