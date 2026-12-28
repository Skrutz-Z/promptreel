"""Background worker: submits queued jobs, polls running ones, saves finished videos.

One thread handles every job, so the dashboard stays responsive and providers are polled at a
steady pace. A failure in one job never stops the others.
"""

from __future__ import annotations

import threading
import time
from pathlib import Path

from .http import NetworkError, ProviderError
from .providers import GenRequest, Provider
from .store import Store

POLL_SECONDS = 5.0
MAX_JOB_SECONDS = 30 * 60
MAX_NETWORK_MISSES = 12  # about a minute of failed status checks
EXT = {"video/mp4": ".mp4", "image/gif": ".gif", "video/webm": ".webm", "video/quicktime": ".mov"}


def sniff_mime(data: bytes) -> str:
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[4:8] == b"ftyp":
        return "video/quicktime" if data[8:10] == b"qt" else "video/mp4"
    if data[:4] == b"\x1a\x45\xdf\xa3":
        return "video/webm"
    return "application/octet-stream"


class Worker:
    def __init__(
        self, store: Store, providers: dict[str, Provider], library: str | Path, poll_seconds: float = POLL_SECONDS
    ) -> None:
        self.store = store
        self.providers = providers
        self.library = Path(library)
        self.library.mkdir(parents=True, exist_ok=True)
        self.poll_seconds = poll_seconds
        self._stop = threading.Event()
        self._wake = threading.Event()

    def start(self) -> None:
        threading.Thread(target=self._loop, daemon=True, name="promptreel-worker").start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()

    def wake(self) -> None:
        self._wake.set()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.tick()
            self._wake.wait(self.poll_seconds)
            self._wake.clear()

    def tick(self) -> None:
        for job in self.store.active_jobs():
            provider = self.providers.get(job["provider"])
            if provider is not None and provider.client_side:
                continue  # the studio page renders these and uploads the file
            try:
                self._advance(job)
            except Exception as exc:  # noqa: BLE001 - one job never stops the others
                self.store.update_job(job["id"], status="failed", error=f"Unexpected error: {exc}"[:500])

    def _advance(self, job: dict) -> None:
        provider = self.providers.get(job["provider"])
        if provider is None:
            self.store.update_job(job["id"], status="failed", error="Unknown provider.")
            return
        key = self.store.key(provider.id) if provider.needs_key else ""
        if provider.needs_key and not key:
            self.store.update_job(job["id"], status="failed", error=f"Add your {provider.key_label} in Keys.")
            return
        if job["status"] == "queued":
            self.store.update_job(job["id"], status="submitting")
            p = job["params"]
            req = GenRequest(
                prompt=job["prompt"],
                model=job["model"],
                duration=int(p.get("duration", 5)),
                aspect=p.get("aspect", "16:9"),
                resolution=p.get("resolution", "720p"),
                negative_prompt=p.get("negative_prompt", ""),
                image_data_uri=p.get("image", ""),
                seed=p.get("seed"),
                extra=p.get("extra") or {},
            )
            try:
                handle = provider.submit(key, req)
            except ProviderError as exc:
                self.store.update_job(job["id"], status="failed", error=str(exc)[:600])
                return
            self.store.update_job(job["id"], status="running", handle=handle, progress=0.02)
            job = self.store.job(job["id"])
        if time.time() - job["created"] > MAX_JOB_SECONDS:
            self.store.update_job(job["id"], status="failed", error="Timed out after 30 minutes.")
            return
        try:
            result = provider.poll(key, job["handle"])
        except NetworkError as exc:
            misses = int(job["handle"].get("_misses", 0)) + 1
            if misses >= MAX_NETWORK_MISSES:
                self.store.update_job(job["id"], status="failed", error=str(exc)[:600])
            else:
                self.store.update_job(job["id"], handle={**job["handle"], "_misses": misses})
            return
        if result.state == "failed":
            self.store.update_job(job["id"], status="failed", error=result.error[:600])
        elif result.state == "succeeded":
            data = result.video_bytes or (provider.download(key, result.video_url) if result.video_url else b"")
            if not data:
                self.store.update_job(job["id"], status="failed", error="The provider returned no video.")
                return
            mime = sniff_mime(data)
            name = f"{job['id']}{EXT.get(mime, '.bin')}"
            (self.library / name).write_bytes(data)
            self.store.update_job(
                job["id"], status="succeeded", progress=1.0, file=name, mime=mime, bytes=len(data), handle={}
            )
        else:
            progress = result.progress if result.progress is not None else min(0.9, (job["progress"] or 0) + 0.05)
            self.store.update_job(job["id"], status="running", progress=progress)
