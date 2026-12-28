import base64

import pytest

from promptreel.http import ProviderError
from promptreel.providers import GenRequest, build_registry
from promptreel.providers.demo import render_gif
from promptreel.providers.fal import FalProvider
from promptreel.providers.google import GoogleProvider
from promptreel.providers.luma import LumaProvider
from promptreel.providers.replicate import ReplicateProvider
from promptreel.providers.runway import RunwayProvider

MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 20


def test_google_inline_video_from_steps(fake):
    video = base64.b64encode(MP4).decode()
    body = {
        "id": "int-1",
        "status": "completed",
        "steps": [{"content": [{"type": "text", "text": "ok"}, {"mime_type": "video/mp4", "data": video}]}],
    }
    t, http = fake([("POST", "/v1beta/interactions", 200, body)])
    p = GoogleProvider(http)
    handle = p.submit(
        "KEY", GenRequest(prompt="a fox", model="gemini-omni-1.1-flash", aspect="9:16", resolution="1080p")
    )
    sent = t.calls[0]
    assert sent["headers"]["x-goog-api-key"] == "KEY"
    assert "KEY" not in sent["url"]
    assert sent["body"] == {
        "model": "gemini-omni-1.1-flash",
        "input": "a fox",
        "response_format": {"type": "video", "resolution": "1080p", "aspect_ratio": "9:16"},
    }
    assert p.poll("KEY", handle).video_bytes == MP4


def test_google_polls_until_video(fake):
    video = base64.b64encode(MP4).decode()
    t, http = fake(
        [
            ("POST", "/interactions", 200, {"id": "int-2", "status": "in_progress"}),
            (
                "GET",
                "/interactions/int-2",
                200,
                [
                    {"status": "in_progress"},
                    {"status": "completed", "steps": [{"content": [{"mime_type": "video/mp4", "data": video}]}]},
                ],
            ),
        ]
    )
    p = GoogleProvider(http)
    h = p.submit("K", GenRequest(prompt="x", model="gemini-omni-1.1-flash"))
    assert p.poll("K", h).state == "running"
    assert p.poll("K", h).state == "succeeded"


def test_google_error_is_readable(fake):
    _, http = fake([("POST", "/interactions", 400, {"error": {"message": "API key not valid"}})])
    with pytest.raises(ProviderError, match="API key not valid"):
        GoogleProvider(http).submit("bad", GenRequest(prompt="x", model="gemini-omni-1.1-flash"))


def test_runway_text_and_image_routes(fake):
    t, http = fake(
        [
            ("POST", "/v1/text_to_video", 200, {"id": "task-1"}),
            ("POST", "/v1/image_to_video", 200, {"id": "task-2"}),
            (
                "GET",
                "/v1/tasks/task-1",
                200,
                [{"status": "RUNNING", "progress": 0.4}, {"status": "SUCCEEDED", "output": ["https://cdn/x.mp4"]}],
            ),
        ]
    )
    p = RunwayProvider(http)
    h = p.submit("rk", GenRequest(prompt="city", model="gen4.5", aspect="9:16", duration=10))
    call = t.calls[0]
    assert call["headers"]["Authorization"] == "Bearer rk"
    assert call["headers"]["X-Runway-Version"] == "2024-11-06"
    assert call["body"] == {"model": "gen4.5", "promptText": "city", "ratio": "720:1280", "duration": 10}
    p.submit("rk", GenRequest(prompt="city", model="gen4_turbo", image_data_uri="data:image/png;base64,AAAA"))
    assert t.calls[1]["body"]["promptImage"].startswith("data:image/png")
    r = p.poll("rk", h)
    assert (r.state, r.progress) == ("running", 0.4)
    assert p.poll("rk", h).video_url == "https://cdn/x.mp4"


def test_runway_image_only_model_needs_image(fake):
    _, http = fake([])
    with pytest.raises(ProviderError, match="start image"):
        RunwayProvider(http).submit("k", GenRequest(prompt="x", model="gen4_turbo"))


def test_luma_flow(fake):
    t, http = fake(
        [
            ("POST", "/generations", 201, {"id": "g1", "state": "queued"}),
            (
                "GET",
                "/generations/g1",
                200,
                [{"state": "dreaming"}, {"state": "completed", "assets": {"video": "https://l/v.mp4"}}],
            ),
        ]
    )
    p = LumaProvider(http)
    h = p.submit("lk", GenRequest(prompt="waves", model="ray-2", duration=9, resolution="1080p"))
    assert t.calls[0]["body"] == {
        "prompt": "waves",
        "model": "ray-2",
        "aspect_ratio": "16:9",
        "duration": "9s",
        "resolution": "1080p",
    }
    assert p.poll("lk", h).state == "running"
    assert p.poll("lk", h).video_url == "https://l/v.mp4"


def test_luma_failure_reason(fake):
    _, http = fake([("GET", "/generations/g", 200, {"state": "failed", "failure_reason": "prompt rejected"})])
    r = LumaProvider(http).poll("k", {"id": "g"})
    assert r.state == "failed" and "prompt rejected" in r.error


def test_replicate_any_model_with_extra_inputs(fake):
    t, http = fake(
        [
            ("POST", "/v1/models/acme/vid/predictions", 201, {"id": "p1", "status": "starting"}),
            ("GET", "/v1/predictions/p1", 200, {"status": "succeeded", "output": ["https://r/out.mp4"]}),
        ]
    )
    p = ReplicateProvider(http)
    h = p.submit("tok", GenRequest(prompt="robot", model="acme/vid", seed=7, extra={"fps": 24}))
    assert t.calls[0]["body"] == {"input": {"prompt": "robot", "seed": 7, "fps": 24}}
    assert p.poll("tok", h).video_url == "https://r/out.mp4"
    assert p.model("acme/vid").custom


def test_replicate_rejects_bad_slug(fake):
    _, http = fake([])
    with pytest.raises(ProviderError, match="owner/name"):
        ReplicateProvider(http).submit("t", GenRequest(prompt="x", model="nope"))


def test_fal_queue_flow(fake):
    t, http = fake(
        [
            (
                "POST",
                "queue.fal.run/fal-ai/some/model",
                200,
                {
                    "request_id": "r1",
                    "status_url": "https://queue.fal.run/fal-ai/some/requests/r1/status",
                    "response_url": "https://queue.fal.run/fal-ai/some/requests/r1",
                },
            ),
            ("GET", "/requests/r1/status", 200, [{"status": "IN_PROGRESS"}, {"status": "COMPLETED"}]),
            ("GET", "/requests/r1", 200, {"video": {"url": "https://fal.media/v.mp4"}}),
        ]
    )
    p = FalProvider(http)
    h = p.submit("fk", GenRequest(prompt="clouds", model="fal-ai/some/model"))
    assert t.calls[0]["headers"]["Authorization"] == "Key fk"
    assert p.poll("fk", h).state == "running"
    assert p.poll("fk", h).video_url == "https://fal.media/v.mp4"


def test_registry_lists_all_providers():
    reg = build_registry()
    assert set(reg) == {"google", "runway", "luma", "replicate", "fal", "demo"}
    for p in reg.values():
        info = p.describe()
        assert info["models"], p.id


def test_demo_gif_is_valid():
    gif = render_gif("lanterns on a river", "9:16", 2)
    assert gif[:6] == b"GIF89a" and gif.endswith(b"\x3b")
    assert int.from_bytes(gif[6:8], "little") == 108 and int.from_bytes(gif[8:10], "little") == 192
    assert render_gif("a", "1:1", 2) != render_gif("b", "1:1", 2)
