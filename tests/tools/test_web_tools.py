from unittest.mock import patch, MagicMock
from agentos.tools.web_tools import register_web_tools
from agentos.core.tool_registry import ToolRegistry, ToolCall


def test_search_web_success():
    reg = ToolRegistry()
    register_web_tools(reg, http_client=MagicMock())
    result = reg.execute(ToolCall(name="search_web", arguments={"query": "CVE-2023 test"}))
    assert result.success
