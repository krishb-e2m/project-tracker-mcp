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


def _confirmation_preview(body: bytes) -> dict[str, object] | None:
    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    if not isinstance(payload, dict):
        return None
    detail = payload.get("detail")
    if (
        isinstance(detail, dict)
        and detail.get("confirmation_required") is True
        and detail.get("deleted") is False
    ):
        return detail
    return None


def _request_json(
    method: str,
    path: str,
    *,
    params: dict[str, str] | None = None,
    payload: dict[str, object] | None = None,
    allow_confirmation_preview: bool = False,
) -> object:
    """Call a protected backend endpoint and return its JSON response."""
    base_url = os.environ.get("API_BASE_URL", "http://backend:8000").rstrip("/")
    api_key = os.environ.get("MCP_API_KEY")
    if not base_url:
        raise ToolError("API_BASE_URL is required")
    if not api_key:
        raise ToolError("MCP_API_KEY is required")

    query = f"?{urlencode(params)}" if params else ""
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"Accept": "application/json", "X-API-Key": api_key}
    if body is not None:
        headers["Content-Type"] = "application/json"
    request = Request(
        f"{base_url}{path}{query}",
        data=body,
        headers=headers,
        method=method,
    )

    try:
        with urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            body = response.read()
    except HTTPError as exc:
        error_body = exc.read()
        if exc.code == 409 and allow_confirmation_preview:
            preview = _confirmation_preview(error_body)
            if preview is not None:
                return preview
        detail = _error_detail(error_body)
        raise ToolError(detail or f"Tracker API returned HTTP {exc.code}") from exc
    except (TimeoutError, URLError) as exc:
        reason = getattr(exc, "reason", exc)
        raise ToolError(f"Tracker API request failed: {reason}") from exc

    try:
        return json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ToolError("Tracker API returned invalid JSON") from exc


def get_json(path: str, params: dict[str, str] | None = None) -> object:
    """Call a protected backend GET endpoint and return its JSON response."""
    return _request_json("GET", path, params=params)


def post_json(path: str, payload: dict[str, object]) -> object:
    """Call a protected backend POST endpoint and return its JSON response."""
    return _request_json("POST", path, payload=payload)


def patch_json(path: str, payload: dict[str, object]) -> object:
    """Call a protected backend PATCH endpoint and return its JSON response."""
    return _request_json("PATCH", path, payload=payload)


def delete_json(path: str, params: dict[str, str]) -> object:
    """Delete through the API, returning a safe preview response when unconfirmed."""
    return _request_json(
        "DELETE",
        path,
        params=params,
        allow_confirmation_preview=params.get("confirm") == "false",
    )
