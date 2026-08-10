from unittest.mock import patch, MagicMock
from agentos.tools.package_tools import register_package_tools
from agentos.core.tool_registry import ToolRegistry, ToolCall


def test_check_package_success():
    reg = ToolRegistry()
    register_package_tools(reg, http_client=MagicMock())
    assert "check_package" in reg._tools  # check exists
    result = reg.execute(ToolCall(name="check_package", arguments={"name": "requests", "version": "2.20.0", "ecosystem": "pypi"}))
    assert result.success


def test_check_package_unknown_ecosystem():
    reg = ToolRegistry()
    register_package_tools(reg, http_client=MagicMock())
    result = reg.execute(ToolCall(name="check_package", arguments={"name": "foo", "version": "1.0", "ecosystem": "unknown"}))
    assert result.success is False
