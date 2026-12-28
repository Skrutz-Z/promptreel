"""Replicate: run any video model by its slug.

POST /v1/models/{owner}/{name}/predictions with {"input": {...}}, then GET /v1/predictions/{id}.
Each model has its own input names; Promptreel sends "prompt" plus anything in the advanced
JSON box, so any Replicate video model works.
"""

from __future__ import annotations

from ..http import ProviderError, error_message
from .base import GenRequest, ModelInfo, PollResult, Provider

BASE = "https://api.replicate.com/v1"


class ReplicateProvider(Provider):
    id = "replicate"
    name = "Replicate (any model)"
    key_label = "Replicate API token"
    key_help = "Create one at replicate.com/account/api-tokens. Billing is per model."
    docs_url = "https://replicate.com/docs/reference/http"
    verified_note = "Built from Replicate's HTTP API reference. Input names differ per model."

    def models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="minimax/video-01",
                label="MiniMax Hailuo video-01",
                modes=("text", "image"),
                durations=(6,),
                aspects=("16:9",),
                resolutions=("720p",),
                note="Image goes in as first_frame_image.",
            ),
            ModelInfo(
                id="",
                label="Any model: type owner/name",
                modes=("text", "image"),
                durations=(5, 10),
                aspects=("16:9", "9:16", "1:1"),
                resolutions=("720p", "1080p"),
                custom=True,
                note="Add model-specific inputs in Advanced JSON.",
            ),
        ]

    def _headers(self, key: str) -> dict:
        return {"Authorization": f"Bearer {key}"}

    def submit(self, key: str, req: GenRequest) -> dict:
        if req.model.count("/") != 1:
            raise ProviderError("Type a Replicate model as owner/name, for example minimax/video-01.")
        model_input = {"prompt": req.prompt}
        if req.image_data_uri:
            model_input["first_frame_image" if req.model == "minimax/video-01" else "image"] = req.image_data_uri
        if req.negative_prompt:
            model_input["negative_prompt"] = req.negative_prompt
        if req.seed is not None:
            model_input["seed"] = req.seed
        model_input.update(req.extra or {})
        resp = self.http.post(f"{BASE}/models/{req.model}/predictions", self._headers(key), {"input": model_input})
        if not resp.ok:
            raise ProviderError(error_message(resp, "Replicate rejected the request"))
        return {"id": resp.json()["id"]}

    def poll(self, key: str, handle: dict) -> PollResult:
        resp = self.http.get(f"{BASE}/predictions/{handle['id']}", self._headers(key))
        if not resp.ok:
            return PollResult("failed", error=error_message(resp, "Replicate status check failed"))
        data = resp.json()
        status = data.get("status", "")
        if status == "succeeded":
            output = data.get("output")
            url = output if isinstance(output, str) else (output[0] if isinstance(output, list) and output else "")
            if isinstance(output, dict):
                url = output.get("video") or output.get("url") or ""
            return PollResult("succeeded", 1.0, video_url=url)
        if status in ("failed", "canceled"):
            return PollResult("failed", error=str(data.get("error") or status))
        return PollResult("queued" if status == "starting" else "running")

    def test_key(self, key: str) -> tuple[bool, str]:
        resp = self.http.get(f"{BASE}/account", self._headers(key))
        return (True, "Key works.") if resp.ok else (False, error_message(resp, "Key check failed"))
