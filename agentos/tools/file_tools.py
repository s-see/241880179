"""File system tools for agent repository analysis."""
import fnmatch
import json
import os
from pathlib import Path

from agentos.core.tool_registry import ToolRegistry


def register_file_tools(registry: ToolRegistry, repo_path: str):
    repo = Path(repo_path).resolve()

    def list_files(args: dict) -> str:
        path = repo / args.get("path", ".")
        entries = []
        for p in sorted(path.rglob("*")):
            if ".git" in p.parts:
                continue
            rel = p.relative_to(repo)
            entries.append({"path": str(rel), "type": "dir" if p.is_dir() else "file", "size": p.stat().st_size if p.is_file() else 0})
        return json.dumps({"files": entries[:200]})

    def read_file(args: dict) -> str:
        path = repo / args["path"]
        if not path.exists():
            raise FileNotFoundError(f"File not found: {args['path']}")
        max_lines = args.get("max_lines", 200)
        content = path.read_text(encoding="utf-8", errors="replace")
        lines = content.splitlines()
        truncated = len(lines) > max_lines
        return json.dumps({"content": "\n".join(lines[:max_lines]), "total_lines": len(lines), "truncated": truncated})

    def search_code(args: dict) -> str:
        pattern = args["pattern"]
        file_glob = args.get("file_glob", "*")
        matches = []
        for p in repo.rglob("*"):
            if ".git" in p.parts or not p.is_file():
                continue
            if not fnmatch.fnmatch(p.name, file_glob):
                continue
            try:
                for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                    if pattern in line:
                        matches.append({"file": str(p.relative_to(repo)), "line": i, "content": line.strip()})
            except Exception:
                continue
        return json.dumps({"matches": matches[:50]})

    def analyze_structure(args: dict) -> str:
        path = repo / args.get("path", ".")
        entry_files = []
        languages = set()
        dirs = []
        for p in path.rglob("*"):
            if ".git" in p.parts:
                continue
            if p.is_dir():
                dirs.append(str(p.relative_to(repo)))
            elif p.is_file():
                ext = p.suffix.lower()
                if ext in (".py", ".js", ".ts", ".go", ".java", ".rs"):
                    languages.add(ext.lstrip("."))
                if p.name in ("main.py", "index.js", "index.ts", "main.go", "main.rs", "App.tsx", "app.py"):
                    entry_files.append(str(p.relative_to(repo)))
        return json.dumps({"entry_files": entry_files, "directories": dirs[:50], "languages": list(languages)})

    registry.register_tool("list_files", list_files, {
        "name": "list_files", "description": "List files in a directory within the repo",
        "parameters": {"type": "object", "properties": {"path": {"type": "string", "default": "."}}, "required": []}
    })
    registry.register_tool("read_file", read_file, {
        "name": "read_file", "description": "Read content of a file in the repo",
        "parameters": {"type": "object", "properties": {"path": {"type": "string"}, "max_lines": {"type": "integer", "default": 200}}, "required": ["path"]}
    })
    registry.register_tool("search_code", search_code, {
        "name": "search_code", "description": "Search code for a pattern",
        "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "file_glob": {"type": "string", "default": "*"}}, "required": ["pattern"]}
    })
    registry.register_tool("analyze_structure", analyze_structure, {
        "name": "analyze_structure", "description": "Analyze project structure, entry files, languages",
        "parameters": {"type": "object", "properties": {"path": {"type": "string", "default": "."}}, "required": []}
    })
