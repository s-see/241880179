"""Web search tools for vulnerability research."""
import json
from urllib.parse import quote
from agentos.core.tool_registry import ToolRegistry


def register_web_tools(registry: ToolRegistry, http_client=None):
    if http_client is None:
        try:
            import httpx
            http_client = httpx.Client(timeout=15)
        except ImportError:
            http_client = None

    def search_web(args: dict) -> str:
        query = args["query"]
        results = []
        if http_client:
            try:
                resp = http_client.get(f"https://api.duckduckgo.com/?q={quote(query)}&format=json")
                if resp.status_code == 200:
                    data = resp.json()
                    results.append({"title": data.get("Heading", ""), "url": data.get("AbstractURL", ""), "snippet": data.get("Abstract", "")})
            except Exception:
                pass
        if not results:
            results = [{"title": "Search results unavailable", "url": "", "snippet": f"Manual search recommended for: {query}"}]
        return json.dumps({"results": results})

    registry.register_tool("search_web", search_web, {
        "name": "search_web", "description": "Search the web for information",
        "parameters": {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}
    })
