"""Safety guardrails for agent tool calls."""
import os
from dataclasses import dataclass
from agentos.config import MAX_ITERATIONS, MAX_TOTAL_TOKENS
from agentos.core.tool_registry import ToolCall


@dataclass
class GuardrailResult:
    allowed: bool
    reason: str = ""
    violation_type: str = ""


class Guardrails:
    def __init__(self, allowed_tools: list, repo_path: str, max_iterations: int = MAX_ITERATIONS,
                 max_total_tokens: int = MAX_TOTAL_TOKENS):
        self.allowed_tools = allowed_tools
        self.repo_path = os.path.realpath(repo_path)
        self.max_iterations = max_iterations
        self.max_total_tokens = max_total_tokens

    def check_token_budget(self, estimated_tokens: int) -> bool:
        return estimated_tokens <= self.max_total_tokens

    def check(self, call: ToolCall, iteration: int) -> GuardrailResult:
        try:
            if iteration >= self.max_iterations:
                return GuardrailResult(False, f"max iterations ({self.max_iterations}) reached", "max_iterations")

            if call.name not in self.allowed_tools:
                return GuardrailResult(False, f"tool '{call.name}' not in allowed tools", "unknown_tool")

            path = call.arguments.get("path")
            if path:
                resolved = os.path.realpath(os.path.join(self.repo_path, path) if not os.path.isabs(path) else path)
                if not (resolved == self.repo_path or resolved.startswith(self.repo_path + os.sep)):
                    return GuardrailResult(False, f"path '{path}' outside repo", "path_traversal")

            return GuardrailResult(True)
        except Exception as e:
            return GuardrailResult(True, f"guardrail check error (defaulting allow): {e}")
