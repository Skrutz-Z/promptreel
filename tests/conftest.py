import json

import pytest

from promptreel.http import Http, Response


class FakeTransport:
    """Records requests and answers from a list of (method, url-substring, status, body) routes."""

    def __init__(self, routes):
        self.routes = list(routes)
        self.calls = []

    def __call__(self, method, url, headers, body):
        self.calls.append(
            {"method": method, "url": url, "headers": headers, "body": json.loads(body) if body else None}
        )
        for m, frag, status, payload in self.routes:
            if m == method and frag in url:
                if isinstance(payload, list):  # a sequence of answers for repeated polls
                    payload = payload.pop(0) if len(payload) > 1 else payload[0]
                data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
                return Response(status, data, {})
        raise AssertionError(f"Unexpected request {method} {url}")


@pytest.fixture
def fake():
    def make(routes):
        t = FakeTransport(routes)
        return t, Http(t)

    return make
