"""Google Gemini API: Gemini Omni Flash video generation through the Interactions API.

The Veo 3.1 preview model IDs in the Gemini API were retired on October 22, 2026; Google's
documentation points to Gemini Omni Flash (gemini-omni-1.1-flash) for video generation.
REST: POST https://generativelanguage.googleapis.com/v1beta/interactions with
{"model", "input", "response_format": {"type": "video", "resolution", "aspect_ratio"}}.
The finished video is returned base64-encoded inside the response's "steps" array.
"""

from __future__ import annotations

import base64

from ..http import ProviderError, error_message
from .base import GenRequest, ModelInfo, PollResult, Provider

BASE = "https://generativelanguage.googleapis.com/v1beta"


class GoogleProvider(Provider):
    id = "google"
    name = "Google Gemini (Omni Flash)"
    key_label = "Gemini API key"
    key_help = "Create one in Google AI Studio. Video generation needs a paid Gemini API plan."
    docs_url = "https://ai.google.dev/gemini-api/docs/omni"
    verified_note = "Built from Google's REST documentation for the Interactions API."

    def models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="gemini-omni-1.1-flash",
                label="Gemini Omni Flash 1.1",
                modes=("text",),
                durations=(8,),
                aspects=("16:9", "9:16"),
                resolutions=("720p", "1080p", "4k"),
                note="Videos with generated audio.",
            )
        ]

    def _headers(self, key: str) -> dict:
        return {"x-goog-api-key": key}

    def submit(self, key: str, req: GenRequest) -> dict:
        prompt = req.prompt if not req.negative_prompt else f"{req.prompt}\nAvoid: {req.negative_prompt}"
        body = {
            "model": req.model,
            "input": prompt,
            "response_format": {"type": "video", "resolution": req.resolution, "aspect_ratio": req.aspect},
        }
        resp = self.http.post(f"{BASE}/interactions", self._headers(key), body)
        if not resp.ok:
            raise ProviderError(error_message(resp, "Google rejected the request"))
        data = resp.json()
        video = _video_from_steps(data)
        if video:
            return {"id": data.get("id", ""), "inline": base64.b64encode(video).decode("ascii")}
        return {"id": data.get("id", "")}

    def poll(self, key: str, handle: dict) -> PollResult:
        if handle.get("inline"):
            return PollResult("succeeded", 1.0, video_bytes=base64.b64decode(handle["inline"]))
        resp = self.http.get(f"{BASE}/interactions/{handle['id']}", self._headers(key))
        if not resp.ok:
            return PollResult("failed", error=error_message(resp, "Google status check failed"))
        data = resp.json()
        status = str(data.get("status", "")).lower()
        if status in ("failed", "cancelled", "canceled"):
            return PollResult("failed", error=str(data.get("error") or "Google reported the job failed."))
        video = _video_from_steps(data)
        if video:
            return PollResult("succeeded", 1.0, video_bytes=video)
        if status == "completed":
            return PollResult("failed", error="Google finished without returning a video (it may have been filtered).")
        return PollResult("running")

    def test_key(self, key: str) -> tuple[bool, str]:
        resp = self.http.get(f"{BASE}/models?pageSize=1", self._headers(key))
        return (True, "Key works.") if resp.ok else (False, error_message(resp, "Key check failed"))


def _video_from_steps(data: dict) -> bytes:
    for step in data.get("steps", []) or []:
        for part in step.get("content", []) or []:
            mime = str(part.get("mime_type") or part.get("mimeType") or "")
            if mime.startswith("video/") and part.get("data"):
                return base64.b64decode(part["data"])
    return b""
