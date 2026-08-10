"""Tool registration and dispatch manager."""
import json
import threading
from dataclasses import dataclass, field
from typing import Callable, Any
from agentos.config import TOOL_TIMEOUT_SECONDS, MAX_TOOL_OUTPUT_CHARS


@dataclass
class ToolDef:
    name: str
    func: Callable
    schema: dict


@dataclass
class ToolCall:
    name: str
    arguments: dict = field(default_factory=dict)


@dataclass
class ToolResult:
    success: bool
    output: str = ""
    error: str = ""


class ToolRegistry:
    def __init__(self, timeout_seconds: int = TOOL_TIMEOUT_SECONDS):
        self._tools: dict[str, ToolDef] = {}
        self.timeout_seconds = timeout_seconds

    def register_tool(self, name: str, func: Callable, schema: dict):
        self._tools[name] = ToolDef(name=name, func=func, schema=schema)

    def execute(self, call: ToolCall) -> ToolResult:
        tool = self._tools.get(call.name)
        if not tool:
            return ToolResult(success=False, error=f"unknown tool: {call.name}")

        params = tool.schema.get("parameters", {})
        required = params.get("required", [])
        if required:
            args = call.arguments or {}
            missing = [f for f in required if f not in args]
            if missing:
                return ToolResult(success=False,
                                  error=f"Schema validation failed: missing required fields: {', '.join(missing)}")

        result_holder = {}

        def _run():
            try:
                output = tool.func(call.arguments)
                output_str = str(output) if not isinstance(output, str) else output
                if len(output_str) > MAX_TOOL_OUTPUT_CHARS:
                    output_str = output_str[:MAX_TOOL_OUTPUT_CHARS] + "\n[truncated]"
                result_holder["result"] = ToolResult(success=True, output=output_str)
            except Exception as e:
                result_holder["result"] = ToolResult(success=False, error=str(e))

        thread = threading.Thread(target=_run, daemon=True)
        thread.start()
        thread.join(timeout=self.timeout_seconds)

        if thread.is_alive():
            return ToolResult(success=False, error=f"tool '{call.name}' timeout after {self.timeout_seconds}s")
        return result_holder.get("result", ToolResult(success=False, error="unknown error"))

    def get_schemas(self) -> list:
        return [t.schema for t in self._tools.values()]

    def get_tool_names(self) -> list:
        return list(self._tools.keys())
