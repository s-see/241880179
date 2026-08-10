"""Dependency audit agent."""
from agentos.core.base_agent import BaseAgent


class DependencyAgent(BaseAgent):
    def build_system_prompt(self) -> str:
        return (
            "You are a dependency security auditor. Find dependency manifest files "
            "(requirements.txt, package.json, go.mod, Cargo.toml), read them, and check "
            "each dependency for known vulnerabilities and outdated versions. "
            "Use check_package to query package info and search_web for vulnerability details. "
            "Output a JSON report with keys: summary, dependencies (list of "
            "{name, current_version, latest_version, vulnerabilities, risk_level, recommendation}), metrics."
        )

    def get_allowed_tools(self) -> list:
        return ["list_files", "read_file", "check_package", "search_web"]
