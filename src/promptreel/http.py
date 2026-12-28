"""A tiny HTTP helper so every provider can be tested with a fake transport."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlparse

USER_AGENT = "promptreel/0.1 (+https://github.com/Skrutz-Z/promptreel)"
TIMEOUT = 60.0


@dataclass
class Response:
    status: int
    body: bytes
    headers: dict

    def json(self) -> dict:
        return json.loads(self.body or b"{}")

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300


Transport = Callable[[str, str, dict, bytes | None], Response]


def urllib_transport(method: str, url: str, headers: dict, body: bytes | None) -> Response:
    req = urllib.request.Request(url, data=body, method=method, headers={"User-Agent": USER_AGENT, **headers})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return Response(resp.status, resp.read(), dict(resp.headers))
    except urllib.error.HTTPError as err:
        return Response(err.code, err.read(), dict(err.headers or {}))
    except (urllib.error.URLError, TimeoutError, ConnectionError) as err:
        host = urlparse(url).hostname
        reason = getattr(err, "reason", err)
        raise NetworkError(f"Couldn't reach {host or url}: {reason}") from err


class Http:
    def __init__(self, transport: Transport = urllib_transport) -> None:
        self.transport = transport

    def request(
        self, method: str, url: str, headers: dict | None = None, json_body=None, raw: bytes | None = None
    ) -> Response:
        headers = dict(headers or {})
        body = raw
        if json_body is not None:
            body = json.dumps(json_body).encode("utf-8")
            headers.setdefault("Content-Type", "application/json")
        return self.transport(method, url, headers, body)

    def get(self, url: str, headers: dict | None = None) -> Response:
        return self.request("GET", url, headers)

    def post(self, url: str, headers: dict | None = None, json_body=None) -> Response:
        return self.request("POST", url, headers, json_body)


class ProviderError(Exception):
    """A provider refused or failed a request. The message is shown to the user."""


class NetworkError(ProviderError, OSError):
    """The provider couldn't be reached. Polling retries these instead of failing the job."""


def error_message(resp: Response, fallback: str) -> str:
    try:
        data = resp.json()
    except ValueError:
        text = resp.body[:300].decode("utf-8", "replace").strip()
        return f"{fallback} (HTTP {resp.status}) {text}".strip()
    for path in (("error", "message"), ("error",), ("detail",), ("message",), ("failure_reason",)):
        cur = data
        for key in path:
            cur = cur.get(key) if isinstance(cur, dict) else None
        if isinstance(cur, str) and cur:
            return f"{fallback}: {cur} (HTTP {resp.status})"
        if isinstance(cur, list) and cur:
            return f"{fallback}: {json.dumps(cur)[:300]} (HTTP {resp.status})"
    return f"{fallback} (HTTP {resp.status})"
