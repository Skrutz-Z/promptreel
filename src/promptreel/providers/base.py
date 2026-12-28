"""The contract every video provider implements.

A provider turns a GenRequest into a provider job (submit), reports its state (poll), and
returns the finished video, either as bytes or as a URL to download with the same key.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

from ..http import Http


@dataclass
class ModelInfo:
    id: str
    label: str
    modes: tuple[str, ...] = ("text",)  # "text" and/or "image"
    durations: tuple[int, ...] = (5,)
    aspects: tuple[str, ...] = ("16:9", "9:16")
    resolutions: tuple[str, ...] = ("720p",)
    note: str = ""
    custom: bool = False  # the user types a model slug (Replicate, fal)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class GenRequest:
    prompt: str
    model: str
    duration: int = 5
    aspect: str = "16:9"
    resolution: str = "720p"
    negative_prompt: str = ""
    image_data_uri: str = ""  # optional start frame for image-to-video
    seed: int | None = None
    extra: dict = field(default_factory=dict)  # advanced model-specific inputs (Replicate, fal)


@dataclass
class PollResult:
    state: str  # queued | running | succeeded | failed
    progress: float | None = None  # 0..1 when the provider reports it
    video_url: str = ""
    video_bytes: bytes = b""
    error: str = ""


class Provider:
    id = "base"
    name = "Base"
    key_label = "API key"
    key_help = ""
    docs_url = ""
    verified_note = ""
    needs_key = True
    client_side = False  # True when the studio page renders the video itself

    def __init__(self, http: Http | None = None) -> None:
        self.http = http or Http()

    def models(self) -> list[ModelInfo]:
        raise NotImplementedError

    def model(self, model_id: str) -> ModelInfo:
        for m in self.models():
            if m.id == model_id:
                return m
        custom = [m for m in self.models() if m.custom]
        if custom:
            return ModelInfo(
                id=model_id,
                label=model_id,
                modes=custom[0].modes,
                durations=custom[0].durations,
                aspects=custom[0].aspects,
                resolutions=custom[0].resolutions,
                custom=True,
            )
        raise ValueError(f"{self.name} has no model {model_id!r}")

    def submit(self, key: str, req: GenRequest) -> dict:
        """Start a job. Returns a small JSON-safe handle used by poll()."""
        raise NotImplementedError

    def poll(self, key: str, handle: dict) -> PollResult:
        raise NotImplementedError

    def download(self, key: str, url: str) -> bytes:
        resp = self.http.get(url, self.download_headers(key))
        if not resp.ok:
            from ..http import ProviderError

            raise ProviderError(f"Could not download the video (HTTP {resp.status})")
        return resp.body

    def download_headers(self, key: str) -> dict:
        return {}

    def test_key(self, key: str) -> tuple[bool, str]:
        return True, "Saved. This provider has no free key check; the first generation will confirm it."

    def describe(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "key_label": self.key_label,
            "key_help": self.key_help,
            "docs_url": self.docs_url,
            "verified_note": self.verified_note,
            "needs_key": self.needs_key,
            "client_side": self.client_side,
            "models": [m.to_dict() for m in self.models()],
        }
