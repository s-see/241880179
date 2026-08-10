from agentos.core.tool_registry import ToolRegistry, ToolDef, ToolCall, ToolResult

def test_register_and_execute():
    reg = ToolRegistry()
    reg.register_tool("echo", lambda x: f"echoed: {x['msg']}", {
        "name": "echo", "description": "echo", "parameters": {"type": "object", "properties": {"msg": {"type": "string"}}}
    })
    result = reg.execute(ToolCall(name="echo", arguments={"msg": "hello"}))
    assert result.success is True
    assert "echoed: hello" in result.output

def test_unknown_tool():
    reg = ToolRegistry()
    result = reg.execute(ToolCall(name="nonexistent", arguments={}))
    assert result.success is False
    assert "unknown tool" in result.error

def test_get_schemas():
    reg = ToolRegistry()
    reg.register_tool("echo", lambda x: "ok", {"name": "echo", "description": "test", "parameters": {}})
    schemas = reg.get_schemas()
    assert len(schemas) == 1
    assert schemas[0]["name"] == "echo"

def test_tool_exception_caught():
    reg = ToolRegistry()
    def boom(args): raise ValueError("kaboom")
    reg.register_tool("boom", boom, {"name": "boom", "description": "", "parameters": {}})
    result = reg.execute(ToolCall(name="boom", arguments={}))
    assert result.success is False
    assert "kaboom" in result.error

def test_tool_timeout():
    import time
    reg = ToolRegistry(timeout_seconds=1)
    def slow(args): time.sleep(5)
    reg.register_tool("slow", slow, {"name": "slow", "description": "", "parameters": {}})
    result = reg.execute(ToolCall(name="slow", arguments={}))
    assert result.success is False
    assert "timeout" in result.error.lower()
