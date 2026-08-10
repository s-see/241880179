"""LLM client interface, OpenAI implementation, and MockLLM for testing."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Optional
import structlog

from agentos.config import MAX_TOKENS_PER_CALL

logger = structlog.get_logger()


@dataclass
class LLMResponse:
    content: str = ""
    tool_calls: list = field(default_factory=list)

    @property
    def has_tool_call(self) -> bool:
        return len(self.tool_calls) > 0


class LLMClient(ABC):
    @abstractmethod
    def chat(self, messages: list, tools: list) -> LLMResponse:
        ...


class OpenAIClient(LLMClient):
    def __init__(self, api_key: str, model: str = "gpt-4o-mini"):
        from openai import OpenAI
        self.client = OpenAI(api_key=api_key)
        self.model = model

    def chat(self, messages: list, tools: list) -> LLMResponse:
        kwargs = {"model": self.model, "messages": messages, "max_tokens": MAX_TOKENS_PER_CALL}
        if tools:
            kwargs["tools"] = [{"type": "function", "function": t} for t in tools]
        response = self.client.chat.completions.create(**kwargs)
        choice = response.choices[0].message
        tool_calls = []
        if choice.tool_calls:
            import json
            for tc in choice.tool_calls:
                tool_calls.append({
                    "name": tc.function.name,
                    "arguments": json.loads(tc.function.arguments),
                })
        return LLMResponse(content=choice.content or "", tool_calls=tool_calls)


class MockLLM(LLMClient):
    """Deterministic mock LLM for unit testing."""

    def __init__(self):
        self._responses: list = []
        self._patterns: list = []

    def add_response(self, resp: LLMResponse):
        self._responses.append(resp)

    def add_pattern(self, pattern: str, resp: LLMResponse):
        self._patterns.append((pattern, resp))

    def chat(self, messages: list, tools: list) -> LLMResponse:
        last_content = messages[-1]["content"] if messages else ""
        for pattern, resp in self._patterns:
            if pattern in last_content:
                return resp
        if self._responses:
            return self._responses.pop(0)
        raise RuntimeError("MockLLM exhausted: no more scripted responses")
