"""BaseAgent with ReAct (Reason-Act-Observe) main loop."""
import json
import time
import uuid
from abc import abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional

import structlog

from agentos.config import MAX_ITERATIONS
from agentos.core.llm_client import LLMClient, LLMResponse
from agentos.core.tool_registry import ToolRegistry, ToolCall, ToolResult
from agentos.core.guardrails import Guardrails
from agentos.storage.models import AgentRun, Message, ToolCallRecord
from agentos.storage.database import Database

logger = structlog.get_logger()


@dataclass
class TaskContext:
    repo_path: str
    agent_type: str
    task_id: str = ""


@dataclass
class AgentResult:
    final_report: str = ""
    iterations: int = 0
    status: str = "done"  # done | timeout | failed | guardrail_violation
    tool_calls: list = field(default_factory=list)


class BaseAgent:
    def __init__(self, llm_client: LLMClient, tool_registry: ToolRegistry, db: Database,
                 max_iterations: int = MAX_ITERATIONS):
        self.llm = llm_client
        self.registry = tool_registry
        self.db = db
        self.max_iterations = max_iterations

    @abstractmethod
    def build_system_prompt(self) -> str:
        ...

    @abstractmethod
    def get_allowed_tools(self) -> list:
        ...

    def run(self, ctx: TaskContext) -> AgentResult:
        run = AgentRun(task_id=ctx.task_id, agent_type=ctx.agent_type, status="running",
                       started_at=datetime.now(timezone.utc))
        self.db.create_agent_run(run)

        base_log = logger.bind(task_id=ctx.task_id, agent_run_id=run.id)

        guardrails = Guardrails(
            allowed_tools=self.get_allowed_tools(),
            repo_path=ctx.repo_path,
            max_iterations=self.max_iterations,
        )

        messages = [{"role": "system", "content": self.build_system_prompt()},
                    {"role": "user", "content": f"Analyze the repository at {ctx.repo_path}. Use tools as needed, then provide a final report."}]

        self.db.create_message(Message(agent_run_id=run.id, role="system", content=messages[0]["content"], iteration=0))
        self.db.create_message(Message(agent_run_id=run.id, role="user", content=messages[1]["content"], iteration=0))

        tool_schemas = [s for s in self.registry.get_schemas() if s["name"] in self.get_allowed_tools()]
        all_tool_calls = []
        tool_call_history = []
        iteration = 0

        try:
            while iteration < self.max_iterations:
                iteration += 1
                log = base_log.bind(iteration=iteration)

                if (len(tool_call_history) >= 3
                        and tool_call_history[-1] == tool_call_history[-2] == tool_call_history[-3]):
                    run.status = "guardrail_violation"
                    run.guardrail_log = json.dumps(
                        {"violation": "repetition",
                         "reason": "Repetition detected: same tool call 3 times"})
                    run.completed_at = datetime.now(timezone.utc)
                    self.db.update_agent_run(run)
                    log.warning("repetition_detected", agent=ctx.agent_type)
                    return AgentResult(final_report="Repetition detected: same tool call 3 times",
                                       iterations=iteration - 1, status="guardrail_violation",
                                       tool_calls=all_tool_calls)

                response = None
                last_error = None
                backoff_seconds = [1, 2, 4]
                for attempt in range(3):
                    try:
                        response = self.llm.chat(messages, tools=tool_schemas)
                        break
                    except Exception as e:
                        last_error = e
                        log.warning("llm_call_failed", attempt=attempt + 1, error=str(e))
                        if attempt < 2:
                            time.sleep(backoff_seconds[attempt])
                if response is None:
                    run.status = "failed"
                    run.error = f"LLM call failed after 3 retries: {last_error}"
                    run.completed_at = datetime.now(timezone.utc)
                    self.db.update_agent_run(run)
                    log.error("llm_retry_exhausted", agent=ctx.agent_type, error=str(last_error))
                    return AgentResult(final_report=f"LLM call failed after 3 retries: {last_error}",
                                       iterations=iteration, status="failed", tool_calls=all_tool_calls)

                run.iterations = iteration
                self.db.update_agent_run(run)

                estimated_tokens = len(str(messages)) // 4
                if not guardrails.check_token_budget(estimated_tokens):
                    run.status = "guardrail_violation"
                    run.guardrail_log = json.dumps(
                        {"violation": "token_budget",
                         "reason": f"estimated {estimated_tokens} exceeds {guardrails.max_total_tokens}"})
                    run.completed_at = datetime.now(timezone.utc)
                    self.db.update_agent_run(run)
                    log.warning("token_budget_exceeded", agent=ctx.agent_type,
                                estimated=estimated_tokens, budget=guardrails.max_total_tokens)
                    return AgentResult(
                        final_report=f"Token budget exceeded: estimated {estimated_tokens} tokens",
                        iterations=iteration, status="guardrail_violation", tool_calls=all_tool_calls)

                if response.has_tool_call:
                    tool_call_ids = []
                    for tc in response.tool_calls:
                        call = ToolCall(name=tc["name"], arguments=tc.get("arguments", {}))
                        tc_id = tc.get("id", str(uuid.uuid4()))
                        tool_call_ids.append(tc_id)
                        assistant_msg = Message(agent_run_id=run.id, role="assistant",
                                                content=response.content, iteration=iteration)
                        self.db.create_message(assistant_msg)

                        gr = guardrails.check(call, iteration - 1)
                        if not gr.allowed:
                            run.status = "guardrail_violation"
                            run.guardrail_log = json.dumps({"violation": gr.violation_type, "reason": gr.reason})
                            run.completed_at = datetime.now(timezone.utc)
                            self.db.update_agent_run(run)
                            log.warning("guardrail_violation", agent=ctx.agent_type, violation=gr.violation_type)
                            return AgentResult(final_report=f"Guardrail violation: {gr.reason}",
                                               iterations=iteration, status="guardrail_violation",
                                               tool_calls=all_tool_calls)

                        result = self.registry.execute(call)
                        all_tool_calls.append({"name": call.name, "arguments": call.arguments,
                                               "success": result.success})
                        tool_call_history.append((call.name, json.dumps(call.arguments, sort_keys=True)))

                        tc_record = ToolCallRecord(message_id=assistant_msg.id, tool_name=call.name,
                                                    input=call.arguments, output=result.output,
                                                    success=result.success, error=result.error)
                        self.db.create_tool_call(tc_record)

                        tool_msg = Message(agent_run_id=run.id, role="tool",
                                           content=result.output or result.error, iteration=iteration)
                        self.db.create_message(tool_msg)

                        messages.append({"role": "tool", "content": result.output or result.error,
                                         "tool_call_id": tc_id, "name": call.name})

                    messages.append({"role": "assistant", "content": response.content,
                                     "tool_calls": [{"id": tc_id, "type": "function",
                                                     "function": {"name": tc["name"],
                                                                   "arguments": json.dumps(tc.get("arguments", {}))}}
                                                    for tc, tc_id in zip(response.tool_calls, tool_call_ids)]})
                else:
                    run.final_report = response.content
                    run.status = "done"
                    run.completed_at = datetime.now(timezone.utc)
                    self.db.update_agent_run(run)
                    self.db.create_message(Message(agent_run_id=run.id, role="assistant",
                                                   content=response.content, iteration=iteration))
                    return AgentResult(final_report=response.content, iterations=iteration,
                                       status="done", tool_calls=all_tool_calls)

            run.status = "timeout"
            run.completed_at = datetime.now(timezone.utc)
            self.db.update_agent_run(run)
            return AgentResult(final_report="Agent timed out without producing final report",
                               iterations=iteration, status="timeout", tool_calls=all_tool_calls)

        except Exception as e:
            run.status = "failed"
            run.error = str(e)
            run.completed_at = datetime.now(timezone.utc)
            self.db.update_agent_run(run)
            log = base_log.bind(iteration=iteration)
            log.error("agent_failed", agent=ctx.agent_type, error=str(e))
            return AgentResult(final_report=f"Agent failed: {e}", iterations=iteration,
                               status="failed", tool_calls=all_tool_calls)
