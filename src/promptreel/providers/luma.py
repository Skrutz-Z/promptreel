"""Luma Dream Machine API: POST /dream-machine/v1/generations, GET /generations/{id}.

Luma documents this as its Dream Machine API and mentions a newer platform API; this adapter
targets the documented Dream Machine endpoints.
"""

from __future__ import annotations

from ..http import ProviderError, error_message
from .base import GenRequest, ModelInfo, PollResult, Provider

BASE = "https://api.lumalabs.ai/dream-machine/v1"


class LumaProvider(Provider):
    id = "luma"
    name = "Luma Dream Machine"
    key_label = "Luma API key"
    key_help = "Create one at lumalabs.ai/dream-machine/api/keys."
    docs_url = "https://docs.lumalabs.ai/docs/video-generation"
    verified_note = "Built from Luma's Dream Machine API docs. Luma mentions a newer platform API; check your account."

    def models(self) -> list[ModelInfo]:
        common = dict(
            modes=("text",), durations=(5, 9), aspects=("16:9", "9:16", "1:1"), resolutions=("540p", "720p", "1080p")
        )
        return [
            ModelInfo(id="ray-2", label="Ray 2", note="Natural motion, realistic scenes.", **common),
            ModelInfo(id="ray-flash-2", label="Ray 2 Flash", note="Faster and cheaper.", **common),
        ]

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}", "accept": "application/json"}

    def submit(self, key: str, req: GenRequest) -> dict:
        body = {
            "prompt": req.prompt,
            "model": req.model,
            "aspect_ratio": req.aspect,
            "duration": f"{req.duration}s",
            "resolution": req.resolution,
        }
        resp = self.http.post(f"{BASE}/generations", self._headers(key), body)
        if not resp.ok:
            raise ProviderError(error_message(resp, "Luma rejected the request"))
        return {"id": resp.json()["id"]}

    def poll(self, key: str, handle: dict) -> PollResult:
        resp = self.http.get(f"{BASE}/generations/{handle['id']}", self._headers(key))
        if not resp.ok:
            return PollResult("failed", error=error_message(resp, "Luma status check failed"))
        data = resp.json()
        state = data.get("state", "")
        if state == "completed":
            return PollResult("succeeded", 1.0, video_url=(data.get("assets") or {}).get("video", ""))
        if state == "failed":
            return PollResult("failed", error=str(data.get("failure_reason") or "Luma reported the job failed."))
        return PollResult("queued" if state == "queued" else "running")

    def test_key(self, key: str) -> tuple[bool, str]:
        resp = self.http.get(f"{BASE}/credits", self._headers(key))
        return (True, "Key works.") if resp.ok else (False, error_message(resp, "Key check failed"))
