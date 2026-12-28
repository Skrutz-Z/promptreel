"""Local web server for the studio. Binds to 127.0.0.1 only and requires a per-run token."""

from __future__ import annotations

import json
import re
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from .http import ProviderError
from .providers import Provider
from .render_js import RENDER_JS
from .store import Store
from .styles import CAMERAS, STYLES, build_prompt, check_prompt
from .ui import PAGE
from .worker import EXT, Worker, sniff_mime

MAX_BODY = 20 * 1024 * 1024  # room for one start image as a data URI
MAX_IMAGE = 15 * 1024 * 1024
IMAGE_URI = re.compile(r"^data:image/(png|jpeg|jpg|webp);base64,[A-Za-z0-9+/=]+$")
FILE_NAME = re.compile(r"^[a-f0-9]{12}\.(mp4|gif|webm|mov|bin)$")
MAX_BATCH = 4
MAX_UPLOAD = 400 * 1024 * 1024


class AppError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


class App:
    def __init__(
        self, store: Store, providers: dict[str, Provider], worker: Worker, library: Path, token: str | None = None
    ) -> None:
        self.store = store
        self.providers = providers
        self.worker = worker
        self.library = Path(library)
        self.token = token or secrets.token_urlsafe(24)
        self.shutdown_hook = None

    # state ------------------------------------------------------------------------------

    def state(self) -> dict:
        providers = []
        for p in self.providers.values():
            info = p.describe()
            info["key"] = self.store.key_status(p.id) if p.needs_key else {"set": True, "source": "none"}
            providers.append(info)
        return {"providers": providers, "styles": STYLES, "cameras": CAMERAS, "jobs": self.jobs()}

    def jobs(self) -> list[dict]:
        out = []
        for job in self.store.jobs():
            params = dict(job["params"])
            params.pop("image", None)
            params["has_image"] = bool(job["params"].get("image"))
            out.append(
                {
                    k: job[k]
                    for k in (
                        "id",
                        "created",
                        "updated",
                        "provider",
                        "model",
                        "user_prompt",
                        "prompt",
                        "style",
                        "camera",
                        "status",
                        "progress",
                        "error",
                        "file",
                        "mime",
                        "bytes",
                        "favorite",
                    )
                }
                | {"params": params}
            )
        return out

    # actions ----------------------------------------------------------------------------

    def provider(self, provider_id: str) -> Provider:
        p = self.providers.get(str(provider_id))
        if not p:
            raise AppError("Unknown provider.")
        return p

    def save_key(self, body: dict) -> dict:
        p = self.provider(body.get("provider"))
        key = str(body.get("key", "")).strip()
        if not key or len(key) > 400 or any(c.isspace() for c in key):
            raise AppError("Paste the key exactly, with no spaces.")
        self.store.save_key(p.id, key)
        return {"ok": True, "key": self.store.key_status(p.id)}

    def delete_key(self, body: dict) -> dict:
        p = self.provider(body.get("provider"))
        self.store.delete_key(p.id)
        return {"ok": True, "key": self.store.key_status(p.id)}

    def test_key(self, body: dict) -> dict:
        p = self.provider(body.get("provider"))
        key = self.store.key(p.id)
        if not key:
            raise AppError(f"Add your {p.key_label} first.")
        try:
            ok, message = p.test_key(key)
        except (ProviderError, OSError) as exc:
            ok, message = False, str(exc)
        return {"ok": ok, "message": message}

    def generate(self, body: dict) -> dict:
        p = self.provider(body.get("provider"))
        user_prompt = str(body.get("prompt", ""))
        refusal = check_prompt(user_prompt)
        if refusal:
            raise AppError(refusal)
        if p.needs_key and not self.store.key(p.id):
            raise AppError(f"Add your {p.key_label} in Keys first.")
        model_id = str(body.get("model", "")).strip()
        try:
            model = p.model(model_id)
        except ValueError as exc:
            raise AppError(str(exc)) from exc
        if model.custom and not model_id:
            raise AppError("Type the model ID you want to run.")
        image = str(body.get("image", "") or "")
        if image:
            if "image" not in model.modes:
                raise AppError(f"{model.label} doesn't take a start image.")
            if len(image) > MAX_IMAGE * 4 // 3 or not IMAGE_URI.match(image):
                raise AppError("Use a PNG, JPEG or WebP image under 15 MB.")
        elif model.modes == ("image",):
            raise AppError(f"{model.label} needs a start image.")
        duration = int(body.get("duration") or model.durations[0])
        aspect = str(body.get("aspect") or model.aspects[0])
        resolution = str(body.get("resolution") or model.resolutions[0])
        if not model.custom:
            if duration not in model.durations:
                raise AppError(f"{model.label} supports {', '.join(map(str, model.durations))} second clips.")
            if aspect not in model.aspects:
                raise AppError(f"{model.label} supports {', '.join(model.aspects)}.")
            if resolution not in model.resolutions:
                raise AppError(f"{model.label} supports {', '.join(model.resolutions)}.")
        extra = body.get("extra") or {}
        if isinstance(extra, str):
            try:
                extra = json.loads(extra) if extra.strip() else {}
            except json.JSONDecodeError as exc:
                raise AppError(f"Advanced JSON isn't valid: {exc.msg}.") from exc
        if not isinstance(extra, dict):
            raise AppError('Advanced JSON must be an object, like {"fps": 24}.')
        seed = body.get("seed")
        seed = int(seed) if str(seed or "").strip().lstrip("-").isdigit() else None
        style, camera = str(body.get("style", "none")), str(body.get("camera", "auto"))
        prompt = build_prompt(user_prompt, style, camera)
        params = {
            "duration": duration,
            "aspect": aspect,
            "resolution": resolution,
            "negative_prompt": str(body.get("negative_prompt", ""))[:1000],
            "image": image,
            "seed": seed,
            "extra": extra,
        }
        count = max(1, min(MAX_BATCH, int(body.get("count") or 1)))
        if p.client_side and seed is None:
            seed = secrets.randbelow(1_000_000)
            params["seed"] = seed
        ids = []
        for i in range(count):
            run = dict(params)
            if seed is not None and (count > 1 or p.client_side):
                run["seed"] = seed + i
            ids.append(self.store.create_job(p.id, model_id or model.id, user_prompt, prompt, style, camera, run))
        self.worker.wake()
        return {"ok": True, "ids": ids, "prompt": prompt}

    def delete_job(self, body: dict) -> dict:
        job = self.store.delete_job(str(body.get("id", "")))
        if job and job.get("file") and FILE_NAME.match(job["file"]):
            (self.library / job["file"]).unlink(missing_ok=True)
        return {"ok": True}

    def favorite(self, body: dict) -> dict:
        job = self.store.job(str(body.get("id", "")))
        if not job:
            raise AppError("That video no longer exists.", 404)
        self.store.update_job(job["id"], favorite=0 if job["favorite"] else 1)
        return {"ok": True}

    def retry(self, body: dict) -> dict:
        job = self.store.job(str(body.get("id", "")))
        if not job or job["status"] != "failed":
            raise AppError("Only failed jobs can be retried.")
        self.store.update_job(job["id"], status="queued", error="", progress=0.0, handle={})
        self.worker.wake()
        return {"ok": True}

    def claim(self, body: dict) -> dict:
        """The page starts rendering an offline job. Returns the job's settings."""
        job = self.store.job(str(body.get("id", "")))
        if not job or not self.providers[job["provider"]].client_side or job["status"] == "succeeded":
            raise AppError("Nothing to render for that job.", 404)
        self.store.update_job(job["id"], status="running", progress=0.01, error="")
        return {
            "ok": True,
            "prompt": job["user_prompt"],
            "style": job["style"],
            "camera": job["camera"],
            "params": {k: v for k, v in job["params"].items() if k != "image"},
        }

    def progress(self, body: dict) -> dict:
        job = self.store.job(str(body.get("id", "")))
        if job and job["status"] == "running":
            self.store.update_job(job["id"], progress=max(0.0, min(0.99, float(body.get("progress") or 0))))
        return {"ok": True}

    def render_failed(self, body: dict) -> dict:
        job = self.store.job(str(body.get("id", "")))
        if job and self.providers[job["provider"]].client_side:
            self.store.update_job(job["id"], status="failed", error=str(body.get("error", "Rendering failed."))[:500])
        return {"ok": True}

    def upload(self, job_id: str, data: bytes) -> dict:
        job = self.store.job(job_id)
        if not job or not self.providers[job["provider"]].client_side:
            raise AppError("Unknown job.", 404)
        mime = sniff_mime(data)
        if mime not in ("video/mp4", "video/webm"):
            raise AppError("The upload isn't an MP4 or WebM video.")
        name = f"{job['id']}{EXT[mime]}"
        (self.library / name).write_bytes(data)
        self.store.update_job(job["id"], status="succeeded", progress=1.0, file=name, mime=mime, bytes=len(data))
        return {"ok": True}

    def shutdown(self, body: dict) -> dict:
        if self.shutdown_hook:
            threading.Timer(0.3, self.shutdown_hook).start()
        return {"ok": True}

    ACTIONS = {
        "/api/keys": "save_key",
        "/api/keys/delete": "delete_key",
        "/api/keys/test": "test_key",
        "/api/generate": "generate",
        "/api/jobs/delete": "delete_job",
        "/api/jobs/favorite": "favorite",
        "/api/jobs/retry": "retry",
        "/api/jobs/claim": "claim",
        "/api/jobs/progress": "progress",
        "/api/jobs/render_failed": "render_failed",
        "/api/shutdown": "shutdown",
    }


def make_handler(app: App, port: int):
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    class Handler(BaseHTTPRequestHandler):
        server_version = "promptreel"

        def log_message(self, fmt, *args):  # keep the console quiet
            pass

        def _host_ok(self) -> bool:
            return self.headers.get("Host", "") in allowed_hosts

        def _send(self, status: int, body: bytes, ctype: str, extra: dict | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, status: int, data: dict) -> None:
            self._send(status, json.dumps(data).encode(), "application/json")

        def do_GET(self):  # noqa: N802
            if not self._host_ok():
                return self._send(403, b"Forbidden", "text/plain")
            url = urlparse(self.path)
            if url.path in ("/", "/index.html"):
                csp = (
                    "default-src 'self'; img-src 'self' data: blob:; media-src 'self' blob:; "
                    "style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'"
                )
                page = PAGE.replace("__RENDER__", RENDER_JS).replace("__TOKEN__", app.token).encode()
                return self._send(200, page, "text/html; charset=utf-8", {"Content-Security-Policy": csp})
            if url.path == "/api/state":
                if self.headers.get("x-token") != app.token:
                    return self._json(403, {"error": "Reload the page."})
                return self._json(200, app.state())
            if url.path.startswith("/media/"):
                return self._media(url)
            return self._send(404, b"Not found", "text/plain")

        do_HEAD = do_GET

        def _media(self, url) -> None:
            if parse_qs(url.query).get("t", [""])[0] != app.token:
                return self._send(403, b"Forbidden", "text/plain")
            name = url.path.rsplit("/", 1)[-1]
            if not FILE_NAME.match(name):
                return self._send(404, b"Not found", "text/plain")
            path = app.library / name
            if not path.exists():
                return self._send(404, b"Not found", "text/plain")
            data = path.read_bytes()
            ctype = {"mp4": "video/mp4", "gif": "image/gif", "webm": "video/webm", "mov": "video/quicktime"}.get(
                name.rsplit(".", 1)[-1], "application/octet-stream"
            )
            headers = {"Accept-Ranges": "bytes"}
            if parse_qs(url.query).get("download"):
                headers["Content-Disposition"] = f'attachment; filename="promptreel-{name}"'
            rng = re.match(r"bytes=(\d*)-(\d*)$", self.headers.get("Range", ""))
            if rng and (rng.group(1) or rng.group(2)):
                size = len(data)
                if rng.group(1):
                    start = int(rng.group(1))
                    end = min(int(rng.group(2)) if rng.group(2) else size - 1, size - 1)
                else:
                    start, end = max(0, size - int(rng.group(2))), size - 1
                if start > end or start >= size:
                    return self._send(416, b"", ctype, {"Content-Range": f"bytes */{size}"})
                headers["Content-Range"] = f"bytes {start}-{end}/{size}"
                return self._send(206, data[start : end + 1], ctype, headers)
            return self._send(200, data, ctype, headers)

        def do_POST(self):  # noqa: N802
            if not self._host_ok() or self.headers.get("x-token") != app.token:
                return self._json(403, {"error": "Reload the page."})
            url = urlparse(self.path)
            if url.path == "/api/jobs/upload":
                length = int(self.headers.get("Content-Length") or 0)
                if not 0 < length <= MAX_UPLOAD:
                    return self._json(413, {"error": "That video is too large."})
                try:
                    data = self.rfile.read(length)
                    return self._json(200, app.upload(parse_qs(url.query).get("id", [""])[0], data))
                except AppError as exc:
                    return self._json(exc.status, {"error": str(exc)})
            method = App.ACTIONS.get(url.path)
            if not method:
                return self._json(404, {"error": "Not found"})
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                return self._json(413, {"error": "That upload is too large."})
            try:
                body = json.loads(self.rfile.read(length) or b"{}")
                if not isinstance(body, dict):
                    raise AppError("Bad request.")
                return self._json(200, getattr(app, method)(body))
            except AppError as exc:
                return self._json(exc.status, {"error": str(exc)})
            except (ValueError, TypeError) as exc:
                return self._json(400, {"error": f"Bad request: {exc}"})

    return Handler


def serve(app: App, port: int) -> ThreadingHTTPServer:
    httpd = ThreadingHTTPServer(("127.0.0.1", port), make_handler(app, port))
    httpd.daemon_threads = True
    app.shutdown_hook = httpd.shutdown
    return httpd
