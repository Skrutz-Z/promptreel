import json
import threading
import urllib.request

import pytest

from promptreel.http import Http, Response
from promptreel.providers import build_registry
from promptreel.server import App, serve
from promptreel.store import Store, mask
from promptreel.styles import build_prompt, check_prompt
from promptreel.worker import Worker, sniff_mime


@pytest.fixture
def setup(tmp_path):
    store = Store(tmp_path / "db.sqlite")
    providers = build_registry()
    worker = Worker(store, providers, tmp_path / "lib")
    app = App(store, providers, worker, tmp_path / "lib", token="tok")
    yield store, providers, worker, app, tmp_path
    store.close()


def test_prompt_builder_and_check():
    assert build_prompt("a fox.", "anime", "orbit").startswith("a fox. camera slowly orbits")
    assert build_prompt("a fox", "none", "auto") == "a fox."
    assert check_prompt("") and check_prompt("x" * 5000)
    assert check_prompt("a naked teen") and not check_prompt("a teen skateboarding at sunset")


def test_keys_masked_and_env_fallback(setup, monkeypatch):
    store, *_ = setup
    assert mask("sk-abcdefgh1234").endswith("1234") and "abcd" not in mask("sk-abcdefgh1234")
    monkeypatch.setenv("PROMPTREEL_LUMA_KEY", "env-key-9999")
    assert store.key("luma") == "env-key-9999" and store.key_status("luma")["source"] == "environment"
    store.save_key("luma", "saved-key-0000")
    assert store.key("luma") == "saved-key-0000"
    store.delete_key("luma")
    assert store.key("luma") == "env-key-9999"


def test_state_never_exposes_keys(setup):
    store, _, _, app, _ = setup
    store.save_key("runway", "secret-runway-key-1234")
    assert "secret-runway-key" not in json.dumps(app.state())


def test_demo_job_end_to_end(setup):
    store, _, worker, app, tmp = setup
    r = app.generate(
        {
            "provider": "demo",
            "model": "procedural",
            "prompt": "paper boats",
            "duration": 2,
            "aspect": "1:1",
            "style": "watercolor",
            "count": 2,
            "seed": 5,
        }
    )
    assert len(r["ids"]) == 2 and "watercolor" in r["prompt"]
    worker.tick()
    jobs = store.jobs()
    assert all(j["status"] == "succeeded" and j["mime"] == "image/gif" for j in jobs)
    assert sorted(j["params"]["seed"] for j in jobs) == [5, 6]
    assert (tmp / "lib" / jobs[0]["file"]).exists()
    app.delete_job({"id": jobs[0]["id"]})
    assert not (tmp / "lib" / jobs[0]["file"]).exists()


def test_generate_validation(setup):
    _, _, _, app, _ = setup
    from promptreel.server import AppError

    with pytest.raises(AppError, match="Runway API secret"):
        app.generate({"provider": "runway", "model": "gen4.5", "prompt": "x"})
    with pytest.raises(AppError, match="supports"):
        app.generate({"provider": "demo", "model": "procedural", "prompt": "x", "duration": 9})
    with pytest.raises(AppError, match="doesn't take a start image"):
        app.generate(
            {
                "provider": "demo",
                "model": "procedural",
                "prompt": "x",
                "duration": 2,
                "image": "data:image/png;base64,AAAA",
            }
        )


def test_worker_downloads_remote_video_and_handles_failure(setup):
    store, providers, worker, app, tmp = setup
    mp4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 30

    def transport(method, url, headers, body):
        if url.endswith("/v1/text_to_video"):
            return Response(200, b'{"id":"t1"}', {})
        if url.endswith("/v1/tasks/t1"):
            return Response(200, b'{"status":"SUCCEEDED","output":["https://cdn.example/v.mp4"]}', {})
        if url == "https://cdn.example/v.mp4":
            return Response(200, mp4, {})
        if url.endswith("/v1/image_to_video"):
            return Response(400, b'{"error":"Image too small"}', {})
        raise AssertionError(url)

    http = Http(transport)
    for p in providers.values():
        p.http = http
    store.save_key("runway", "rk-123456789")
    ok = app.generate({"provider": "runway", "model": "gen4.5", "prompt": "rain on neon", "duration": 5})
    bad = app.generate(
        {
            "provider": "runway",
            "model": "gen4_turbo",
            "prompt": "x",
            "duration": 5,
            "image": "data:image/png;base64,iVBORw0KGgo=",
        }
    )
    worker.tick()
    good = store.job(ok["ids"][0])
    assert good["status"] == "succeeded" and good["mime"] == "video/mp4"
    assert (tmp / "lib" / good["file"]).read_bytes() == mp4
    failed = store.job(bad["ids"][0])
    assert failed["status"] == "failed" and "Image too small" in failed["error"]


def test_sniff_mime():
    assert sniff_mime(b"GIF89a....") == "image/gif"
    assert sniff_mime(b"\x00\x00\x00\x18ftypmp42") == "video/mp4"


def test_http_server_auth_and_media_ranges(setup):
    store, _, worker, app, _ = setup
    httpd = serve(app, 0)
    port = httpd.server_address[1]
    from promptreel.server import make_handler

    httpd.RequestHandlerClass = make_handler(app, port)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{port}"
    try:

        def req(path, body=None, token="tok", headers=None):
            h = {"x-token": token, **(headers or {})}
            data = json.dumps(body).encode() if body is not None else None
            if data:
                h["Content-Type"] = "application/json"
            r = urllib.request.Request(base + path, data=data, headers=h, method="POST" if data else "GET")
            try:
                with urllib.request.urlopen(r) as resp:
                    return resp.status, resp.read(), dict(resp.headers)
            except urllib.error.HTTPError as e:
                return e.code, e.read(), dict(e.headers)

        status, page, headers = req("/")
        assert status == 200 and b'const TOKEN = "tok"' in page and "Content-Security-Policy" in headers
        assert req("/api/state", token="wrong")[0] == 403
        assert req("/api/generate", {"provider": "demo"}, token="wrong")[0] == 403
        status, body, _ = req("/api/generate", {"provider": "demo", "model": "procedural", "prompt": "", "duration": 2})
        assert status == 400 and b"Write a prompt" in body
        status, body, _ = req(
            "/api/generate", {"provider": "demo", "model": "procedural", "prompt": "kites", "duration": 2}
        )
        assert status == 200
        worker.tick()
        job = store.jobs()[0]
        assert req(f"/media/{job['file']}?t=nope")[0] == 403
        status, part, h = req(f"/media/{job['file']}?t=tok", headers={"Range": "bytes=0-9"})
        assert status == 206 and part == b"GIF89a" + part[6:] and len(part) == 10
        assert req("/media/../db.sqlite?t=tok")[0] == 404
    finally:
        httpd.shutdown()


def test_network_blip_during_poll_is_retried(setup):
    from promptreel.http import NetworkError

    store, providers, worker, app, _ = setup
    calls = {"n": 0}

    def transport(method, url, headers, body):
        if url.endswith("/generations"):
            return Response(201, b'{"id":"g9"}', {})
        calls["n"] += 1
        if calls["n"] == 1:
            raise NetworkError("Couldn't reach api.lumalabs.ai: timed out")
        return Response(200, b'{"state":"dreaming"}', {})

    providers["luma"].http = Http(transport)
    store.save_key("luma", "lk-123456789")
    job_id = app.generate({"provider": "luma", "model": "ray-2", "prompt": "tide pools", "duration": 5})["ids"][0]
    worker.tick()
    assert store.job(job_id)["status"] == "running"
    worker.tick()
    assert store.job(job_id)["status"] == "running"
