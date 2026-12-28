"""Offline motion provider: the studio page renders the video in your browser.

The page draws an animated scene on a canvas (sky, land, water, city, weather and light chosen
from the prompt's words, the camera move, and the style's look) and records it to an MP4 or
WebM file with the browser's MediaRecorder, then uploads the file to the local server. No key,
no network and no GPU are needed. It is motion graphics, not a photoreal AI model.
"""

from __future__ import annotations

from .base import GenRequest, ModelInfo, PollResult, Provider


class LocalProvider(Provider):
    id = "local"
    name = "Offline motion"
    key_label = ""
    key_help = (
        "No key needed. Your browser renders an HD animated scene from the prompt and records it as a video. "
        "Animated illustration, not photoreal AI."
    )
    verified_note = "Runs on this computer."
    needs_key = False
    client_side = True

    def models(self) -> list[ModelInfo]:
        return [
            ModelInfo(
                id="motion",
                label="Motion scene",
                modes=("text",),
                durations=(4, 6, 8, 10),
                aspects=("16:9", "9:16", "1:1"),
                resolutions=("720p", "1080p"),
                note="Rendered in your browser at 30 fps from scene words like dusk, mountains, river, city, "
                "rain or lanterns. Animated illustration, not photoreal AI.",
            )
        ]

    def submit(self, key: str, req: GenRequest) -> dict:
        raise NotImplementedError("Offline motion videos are rendered by the studio page.")

    def poll(self, key: str, handle: dict) -> PollResult:
        raise NotImplementedError("Offline motion videos are rendered by the studio page.")
