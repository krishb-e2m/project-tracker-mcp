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
    token: str,
    params: dict[str, str] | None = None,
    payload: dict[str, object] | None = None,
    allow_confirmation_preview: bool = False,
) -> object:
    """Call a protected backend endpoint with the caller's Bearer token."""
    base_url = os.environ.get("API_BASE_URL", "http://backend:8000").rstrip("/")
    if not base_url:
        raise ToolError("API_BASE_URL is required")
    if not token or not token.strip():
        raise ToolError("Authentication required: provide a personal MCP key.")

    query = f"?{urlencode(params)}" if params else ""
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {
        "Accept": "application/json",
        "Authorization": f"Bearer {token.strip()}",
    }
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
        if exc.code == 403 and not detail:
            detail = "Forbidden: your role does not have permission for this action."
        if exc.code == 401 and not detail:
            detail = "Unauthorized: personal MCP key is invalid or revoked."
        raise ToolError(detail or f"Tracker API returned HTTP {exc.code}") from exc
    except (TimeoutError, URLError) as exc:
        reason = getattr(exc, "reason", exc)
        raise ToolError(f"Tracker API request failed: {reason}") from exc

    try:
        return json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise ToolError("Tracker API returned invalid JSON") from exc


def get_json(
    path: str, params: dict[str, str] | None = None, *, token: str
) -> object:
    """Call a protected backend GET endpoint with the caller's token."""
    return _request_json("GET", path, token=token, params=params)


def post_json(path: str, payload: dict[str, object], *, token: str) -> object:
    """Call a protected backend POST endpoint with the caller's token."""
    return _request_json("POST", path, token=token, payload=payload)


def patch_json(path: str, payload: dict[str, object], *, token: str) -> object:
    """Call a protected backend PATCH endpoint with the caller's token."""
    return _request_json("PATCH", path, token=token, payload=payload)


def delete_json(path: str, params: dict[str, str], *, token: str) -> object:
    """Delete through the API, returning a safe preview response when unconfirmed."""
    return _request_json(
        "DELETE",
        path,
        token=token,
        params=params,
        allow_confirmation_preview=params.get("confirm") == "false",
    )
