"""Package registry tools for dependency analysis."""
import json
from agentos.core.tool_registry import ToolRegistry


def register_package_tools(registry: ToolRegistry, http_client=None):
    if http_client is None:
        try:
            import httpx
            http_client = httpx.Client(timeout=15)
        except ImportError:
            http_client = None

    def check_package(args: dict) -> str:
        name = args["name"]
        version = args.get("version", "")
        ecosystem = args.get("ecosystem", "pypi")

        if ecosystem == "pypi":
            url = f"https://pypi.org/pypi/{name}/json"
        elif ecosystem == "npm":
            url = f"https://registry.npmjs.org/{name}"
        else:
            raise ValueError(f"Unknown ecosystem: {ecosystem}")

        latest_version = version
        vulnerabilities = []

        if http_client:
            try:
                resp = http_client.get(url)
                if resp.status_code == 200:
                    data = resp.json()
                    if ecosystem == "pypi":
                        latest_version = data.get("info", {}).get("version", version)
                    elif ecosystem == "npm":
                        latest_version = data.get("dist-tags", {}).get("latest", version)

                osv_resp = http_client.post("https://api.osv.dev/v1/query", json={
                    "package": {"name": name, "ecosystem": "PyPI" if ecosystem == "pypi" else "npm"},
                    "version": version,
                })
                if osv_resp.status_code == 200:
                    osv_data = osv_resp.json()
                    for vuln in osv_data.get("vulns", []):
                        vulnerabilities.append({
                            "cve": vuln.get("id", ""),
                            "severity": vuln.get("database_specific", {}).get("severity", "unknown"),
                        })
            except Exception as e:
                return json.dumps({"error": f"query failed: {e}", "latest_version": latest_version, "vulnerabilities": []})

        return json.dumps({
            "name": name, "current_version": version, "latest_version": latest_version,
            "vulnerabilities": vulnerabilities, "outdated": latest_version != version,
        })

    registry.register_tool("check_package", check_package, {
        "name": "check_package", "description": "Check package latest version and known vulnerabilities",
        "parameters": {"type": "object", "properties": {
            "name": {"type": "string"}, "version": {"type": "string"}, "ecosystem": {"type": "string", "default": "pypi"}
        }, "required": ["name"]}
    })
