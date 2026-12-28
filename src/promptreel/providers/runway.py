"""Runway API: POST /v1/text_to_video or /v1/image_to_video, then GET /v1/tasks/{id}.

Headers: Authorization: Bearer <key>, X-Runway-Version: 2024-11-06.
"""

from __future__ import annotations

from ..http import ProviderError, error_message
from .base import GenRequest, ModelInfo, PollResult, Provider

BASE = "https://api.dev.runwayml.com/v1"
VERSION = "2024-11-06"
RATIOS = {"16:9": "1280:720", "9:16": "720:1280"}


class RunwayProvider(Provider):
    id = "runway"
    name = "Runway"
    key_label = "Runway API secret"
    key_help = "Create one in the Runway developer portal. Usage is billed in Runway credits."
    docs_url = "https://docs.dev.runwayml.com/api"
    verified_note = "Built from Runway's API reference."

    def models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="gen4.5",
                label="Gen-4.5",
                modes=("text", "image"),
                durations=(5, 10),
                aspects=("16:9", "9:16"),
                resolutions=("720p",),
                note="Text or image to video.",
            ),
            ModelInfo(
                id="gen4_turbo",
                label="Gen-4 Turbo",
                modes=("image",),
                durations=(5, 10),
                aspects=("16:9", "9:16"),
                resolutions=("720p",),
                note="Needs a start image.",
            ),
        ]

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}", "X-Runway-Version": VERSION}

    def submit(self, key: str, req: GenRequest) -> dict:
        body = {
            "model": req.model,
            "promptText": req.prompt[:1000],
            "ratio": RATIOS.get(req.aspect, "1280:720"),
            "duration": req.duration,
        }
        if req.seed is not None:
            body["seed"] = req.seed
        if req.image_data_uri:
            body["promptImage"] = req.image_data_uri
            endpoint = "image_to_video"
        else:
            if "text" not in self.model(req.model).modes:
                raise ProviderError(f"{req.model} needs a start image.")
            endpoint = "text_to_video"
        resp = self.http.post(f"{BASE}/{endpoint}", self._headers(key), body)
        if not resp.ok:
            raise ProviderError(error_message(resp, "Runway rejected the request"))
        return {"id": resp.json()["id"]}

    def poll(self, key: str, handle: dict) -> PollResult:
        resp = self.http.get(f"{BASE}/tasks/{handle['id']}", self._headers(key))
        if not resp.ok:
            return PollResult("failed", error=error_message(resp, "Runway status check failed"))
        data = resp.json()
        status = data.get("status", "")
        if status == "SUCCEEDED":
            output = data.get("output") or []
            return PollResult("succeeded", 1.0, video_url=output[0] if output else "")
        if status in ("FAILED", "CANCELLED"):
            return PollResult("failed", error=str(data.get("failure") or data.get("failureCode") or status))
        progress = data.get("progress")
        return PollResult(
            "queued" if status in ("PENDING", "THROTTLED") else "running",
            float(progress) if isinstance(progress, (int, float)) else None,
        )

    def test_key(self, key: str) -> tuple[bool, str]:
        resp = self.http.get(f"{BASE}/organization", self._headers(key))
        return (True, "Key works.") if resp.ok else (False, error_message(resp, "Key check failed"))
