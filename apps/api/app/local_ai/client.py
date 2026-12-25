import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from app.core.config import get_settings

MAX_RESPONSE_BYTES = 1_000_000
TIMEOUT_SECONDS = 2.5


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def validate_ollama_base_url(value: str) -> str:
    """Allow only explicitly local Ollama endpoints; never accept arbitrary remote hosts."""
    parsed = urlsplit(value)
    hostname = (parsed.hostname or "").lower()
    allowed_hosts = {"localhost", "127.0.0.1", "::1", "host.docker.internal", "ollama"}
    if (
        parsed.scheme != "http"
        or hostname not in allowed_hosts
        or parsed.username is not None
        or parsed.password is not None
        or parsed.query
        or parsed.fragment
        or parsed.path not in ("", "/")
    ):
        raise ValueError("Ollama must use an approved local HTTP address.")
    try:
        port = parsed.port
    except ValueError:
        raise ValueError("Ollama URL contains an invalid port.") from None
    if port is not None and not 1 <= port <= 65535:
        raise ValueError("Ollama URL contains an invalid port.")
    return value.rstrip("/")


def _request_tags(base_url: str) -> dict:
    url = validate_ollama_base_url(base_url) + "/api/tags"
    request = Request(url, headers={"Accept": "application/json"}, method="GET")
    opener = build_opener(_NoRedirect())
    try:
        with opener.open(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except (HTTPError, URLError, TimeoutError, OSError):
        raise RuntimeError("Ollama is unavailable or did not respond safely.") from None
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("Ollama response exceeded the allowed size.")
    try:
        payload = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Ollama returned an invalid response.") from None
    if not isinstance(payload, dict) or not isinstance(payload.get("models", []), list):
        raise RuntimeError("Ollama returned an unexpected model-list format.")
    return payload


def list_local_models() -> dict:
    settings = get_settings()
    try:
        payload = _request_tags(settings.ollama_base_url)
    except (RuntimeError, ValueError):
        return {
            "available": False,
            "runtime": "ollama",
            "models": [],
            "message": "Ollama is not reachable at the configured local address.",
        }

    models = []
    for item in payload.get("models", []):
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name.strip() or len(name) > 200:
            continue
        size = item.get("size")
        modified_at = item.get("modified_at")
        digest = item.get("digest")
        models.append({
            "name": name,
            "size_bytes": size if isinstance(size, int) and size >= 0 else None,
            "modified_at": modified_at if isinstance(modified_at, str) else None,
            "digest": digest if isinstance(digest, str) and len(digest) <= 128 else None,
        })
    return {
        "available": True,
        "runtime": "ollama",
        "models": models,
        "message": "Connected to the configured local Ollama runtime.",
    }
