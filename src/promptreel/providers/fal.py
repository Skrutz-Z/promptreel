"""fal.ai queue API: run any fal video model by its ID.

POST https://queue.fal.run/{model_id} with the model's input JSON and Authorization: Key <key>.
The response carries status_url and response_url; poll status until COMPLETED, then read the
response, whose video is usually at video.url.
"""

from __future__ import annotations

from ..http import ProviderError, error_message
from .base import GenRequest, ModelInfo, PollResult, Provider

QUEUE = "https://queue.fal.run"


class FalProvider(Provider):
    id = "fal"
    name = "fal.ai (any model)"
    key_label = "fal API key"
    key_help = "Create one in the fal dashboard under API keys."
    docs_url = "https://fal.ai/docs/api-reference/inference-api"
    verified_note = "Built from fal's Queue API reference. Input names differ per model."

    def models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="fal-ai/luma-dream-machine/ray-2",
                label="Luma Ray 2 on fal",
                modes=("text",),
                durations=(5, 9),
                aspects=("16:9", "9:16", "1:1"),
                resolutions=("540p", "720p", "1080p"),
            ),
            ModelInfo(
                id="fal-ai/kandinsky5/text-to-video",
                label="Kandinsky 5 text-to-video",
                modes=("text",),
                durations=(5,),
                aspects=("16:9", "9:16"),
                resolutions=("720p",),
            ),
            ModelInfo(
                id="",
                label="Any model: type its fal ID",
                modes=("text", "image"),
                durations=(5, 10),
                aspects=("16:9", "9:16", "1:1"),
                resolutions=("720p", "1080p"),
                custom=True,
                note="Add model-specific inputs in Advanced JSON.",
            ),
        ]

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Key {key}"}

    def submit(self, key: str, req: GenRequest) -> dict:
        if not req.model or "/" not in req.model:
            raise ProviderError("Type a fal model ID, for example fal-ai/luma-dream-machine/ray-2.")
        body = {"prompt": req.prompt, "aspect_ratio": req.aspect}
        if req.image_data_uri:
            body["image_url"] = req.image_data_uri
        if req.negative_prompt:
            body["negative_prompt"] = req.negative_prompt
        if req.seed is not None:
            body["seed"] = req.seed
        body.update(req.extra or {})
        resp = self.http.post(f"{QUEUE}/{req.model}", self._headers(key), body)
        if not resp.ok:
            raise ProviderError(error_message(resp, "fal rejected the request"))
        data = resp.json()
        return {
            "id": data.get("request_id", ""),
            "status_url": data["status_url"],
            "response_url": data["response_url"],
        }

    def poll(self, key: str, handle: dict) -> PollResult:
        resp = self.http.get(handle["status_url"], self._headers(key))
        if resp.status not in (200, 202):
            return PollResult("failed", error=error_message(resp, "fal status check failed"))
        status = resp.json().get("status", "")
        if status != "COMPLETED":
            return PollResult("queued" if status == "IN_QUEUE" else "running")
        result = self.http.get(handle["response_url"], self._headers(key))
        if not result.ok:
            return PollResult("failed", error=error_message(result, "fal job failed"))
        data = result.json()
        video = data.get("video") or {}
        url = video.get("url") if isinstance(video, dict) else (video if isinstance(video, str) else "")
        if not url and isinstance(data.get("videos"), list) and data["videos"]:
            url = data["videos"][0].get("url", "")
        if not url:
            return PollResult("failed", error="fal finished without a video URL in the result.")
        return PollResult("succeeded", 1.0, video_url=url)
