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


def test_local_job_claim_and_upload(setup):
    store, _, worker, app, tmp = setup
    from promptreel.server import AppError

    r = app.generate(
        {
            "provider": "local",
            "model": "motion",
            "prompt": "paper boats",
            "duration": 4,
            "aspect": "9:16",
            "resolution": "1080p",
            "style": "watercolor",
            "count": 2,
        }
    )
    assert len(r["ids"]) == 2 and "watercolor" in r["prompt"]
    seeds = {store.job(i)["params"]["seed"] for i in r["ids"]}
    assert len(seeds) == 2  # each take renders differently
    worker.tick()  # the worker leaves browser-rendered jobs alone
    assert {j["status"] for j in store.jobs()} == {"queued"}
    spec = app.claim({"id": r["ids"][0]})
    assert spec["prompt"] == "paper boats" and spec["params"]["aspect"] == "9:16"
    with pytest.raises(AppError, match="MP4 or WebM"):
        app.upload(r["ids"][0], b"not a video")
    webm = b"\x1a\x45\xdf\xa3" + b"\x00" * 64
    app.upload(r["ids"][0], webm)
    job = store.job(r["ids"][0])
    assert job["status"] == "succeeded" and job["mime"] == "video/webm"
    assert (tmp / "lib" / job["file"]).read_bytes() == webm
    app.delete_job({"id": job["id"]})
    assert not (tmp / "lib" / job["file"]).exists()


def test_generate_validation(setup):
    _, _, _, app, _ = setup
    from promptreel.server import AppError

    with pytest.raises(AppError, match="Runway API secret"):
        app.generate({"provider": "runway", "model": "gen4.5", "prompt": "x"})
    with pytest.raises(AppError, match="supports"):
        app.generate({"provider": "local", "model": "motion", "prompt": "x", "duration": 9})
    with pytest.raises(AppError, match="doesn't take a start image"):
        app.generate(
            {
                "provider": "local",
                "model": "motion",
                "prompt": "x",
                "duration": 4,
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
        assert b"const Motion" in page
        assert req("/api/generate", {"provider": "local"}, token="wrong")[0] == 403
        status, body, _ = req("/api/generate", {"provider": "local", "model": "motion", "prompt": "", "duration": 4})
        assert status == 400 and b"Write a prompt" in body
        status, body, _ = req("/api/generate", {"provider": "local", "model": "motion", "prompt": "fox", "duration": 4})
        assert status == 200
        job_id = json.loads(body)["ids"][0]
        up = urllib.request.Request(
            f"{base}/api/jobs/upload?id={job_id}",
            data=b"\x1a\x45\xdf\xa3" + b"0" * 20,
            headers={"x-token": "tok"},
            method="POST",
        )
        assert urllib.request.urlopen(up).status == 200
        job = store.jobs()[0]
        assert req(f"/media/{job['file']}?t=nope")[0] == 403
        status, part, h = req(f"/media/{job['file']}?t=tok", headers={"Range": "bytes=0-9"})
        assert status == 206 and part[:4] == b"\x1a\x45\xdf\xa3" and len(part) == 10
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
