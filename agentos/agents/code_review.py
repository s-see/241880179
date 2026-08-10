"""Code review agent."""
from agentos.core.base_agent import BaseAgent


class CodeReviewAgent(BaseAgent):
    def build_system_prompt(self) -> str:
        return (
            "You are a code review expert. Analyze the repository for code quality issues, "
            "code smells, security risks, and improvement opportunities. "
            "Use the available tools to explore files and search code. "
            "When done, output a JSON report with keys: summary, issues (list of "
            "{severity, file, line, category, description, suggestion}), metrics."
        )

    def get_allowed_tools(self) -> list:
        return ["list_files", "read_file", "search_code", "analyze_structure"]
