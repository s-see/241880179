"""Documentation generation agent."""
from agentos.core.base_agent import BaseAgent


class DocumentationAgent(BaseAgent):
    def build_system_prompt(self) -> str:
        return (
            "You are a technical documentation engineer. Analyze the repository and generate "
            "comprehensive documentation in Markdown format. Include sections: "
            "Project Overview, Installation, Usage, API Reference. "
            "Use tools to explore the codebase structure and read key files. "
            "Output the final documentation as Markdown text."
        )

    def get_allowed_tools(self) -> list:
        return ["list_files", "read_file", "search_code"]
