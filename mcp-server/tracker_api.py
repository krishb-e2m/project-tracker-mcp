import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from mcp.server.mcpserver.exceptions import ToolError

REQUEST_TIMEOUT_SECONDS = 10


def _error_detail(body: bytes) -> str:
    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return body.decode("utf-8", errors="replace").strip()

    if isinstance(payload, dict) and "detail" in payload:
        detail = payload["detail"]
        return detail if isinstance(detail, str) else json.dumps(detail, ensure_ascii=False)
    return body.decode("utf-8", errors="replace").strip()


def get_json(path: str, params: dict[str, str] | None = None) -> object:
    """Call a protected backend GET endpoint and return its JSON response."""
    base_url = os.environ.get("API_BASE_URL", "http://backend:8000").rstrip("/")
    api_key = os.environ.get("MCP_API_KEY")
    if not base_url:
        raise ToolError("API_BASE_URL is required")
    if not api_key:
        raise ToolError("MCP_API_KEY is required")

    query = f"?{urlencode(params)}" if params else ""
    request = Request(
        f"{base_url}{path}{query}",
        headers={"Accept": "application/json", "X-API-Key": api_key},
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            body = response.read()
    except HTTPError as exc:
        detail = _error_detail(exc.read())
        raise ToolError(detail or f"Tracker API returned HTTP {exc.code}") from exc
    except (TimeoutError, URLError) as exc:
        reason = getattr(exc, "reason", exc)
        raise ToolError(f"Tracker API request failed: {reason}") from exc

    try:
        return json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ToolError("Tracker API returned invalid JSON") from exc
