"""Command line: `promptreel serve` runs the studio; `promptreel generate` runs one job headless."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

from . import __version__
from .providers import build_registry
from .server import App, serve
from .store import Store
from .styles import build_prompt, check_prompt
from .worker import Worker

DEFAULT_PORT = 8770


def data_dir(arg: str | None) -> Path:
    return Path(arg or os.environ.get("PROMPTREEL_HOME") or Path.cwd() / "promptreel-data")


def load_dotenv(path: Path = Path(".env")) -> None:
    """Read KEY=value lines from a local .env file without overriding real environment variables."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            name, value = line.split("=", 1)
            os.environ.setdefault(name.strip(), value.strip().strip('"').strip("'"))


def stop_previous(token_file: Path, port: int) -> None:
    """Ask an earlier server on this port to exit, so only one copy ever runs."""
    if not token_file.exists():
        return
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/api/shutdown",
            data=b"{}",
            method="POST",
            headers={
                "x-token": token_file.read_text().strip(),
                "Content-Type": "application/json",
                "Host": f"127.0.0.1:{port}",
            },
        )
        urllib.request.urlopen(req, timeout=3).read()
        time.sleep(1.0)
    except OSError:
        pass


def cmd_serve(args) -> int:
    home = data_dir(args.data)
    home.mkdir(parents=True, exist_ok=True)
    token_file = home / "server.token"
    stop_previous(token_file, args.port)
    store = Store(home / "promptreel.db")
    providers = build_registry()
    worker = Worker(store, providers, home / "library")
    app = App(store, providers, worker, home / "library")
    httpd = serve(app, args.port)
    token_file.write_text(app.token)
    worker.start()
    print(f"Promptreel studio: http://127.0.0.1:{args.port}/  (Ctrl+C to stop)", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        worker.stop()
        httpd.server_close()
        token_file.unlink(missing_ok=True)
        store.close()
    return 0


def cmd_generate(args) -> int:
    home = data_dir(args.data)
    store = Store(home / "promptreel.db")
    providers = build_registry()
    if args.provider not in providers:
        print(f"Unknown provider. Choose from: {', '.join(providers)}", file=sys.stderr)
        return 2
    refusal = check_prompt(args.prompt)
    if refusal:
        print(refusal, file=sys.stderr)
        return 2
    p = providers[args.provider]
    if p.client_side:
        print("Offline motion videos render in the studio page. Run `promptreel serve` instead.", file=sys.stderr)
        return 2
    model = args.model or p.models()[0].id
    prompt = build_prompt(args.prompt, args.style, args.camera)
    job_id = store.create_job(
        p.id,
        model,
        args.prompt,
        prompt,
        args.style,
        args.camera,
        {"duration": args.duration, "aspect": args.aspect, "resolution": args.resolution},
    )
    worker = Worker(store, providers, home / "library")
    while True:
        worker.tick()
        job = store.job(job_id)
        if job["status"] in ("succeeded", "failed"):
            break
        print(f"  {job['status']} {int((job['progress'] or 0) * 100)}%", flush=True)
        time.sleep(5)
    store.close()
    if job["status"] == "failed":
        print(f"Failed: {job['error']}", file=sys.stderr)
        return 1
    print(json.dumps({"id": job_id, "file": str(home / "library" / job["file"])}))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="promptreel", description="Prompt-to-video studio, bring your own API key.")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--data", help="Folder for the database, keys and videos (default ./promptreel-data)")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="Run the studio in your browser")
    s.add_argument("--port", type=int, default=DEFAULT_PORT)
    s.set_defaults(func=cmd_serve)
    g = sub.add_parser("generate", help="Generate one video from the command line")
    g.add_argument("prompt")
    g.add_argument("--provider", default="google", help="google, runway, luma, replicate or fal")
    g.add_argument("--model", default="")
    g.add_argument("--style", default="none")
    g.add_argument("--camera", default="auto")
    g.add_argument("--duration", type=int, default=5)
    g.add_argument("--aspect", default="16:9")
    g.add_argument("--resolution", default="720p")
    g.set_defaults(func=cmd_generate)
    args = parser.parse_args(argv)
    load_dotenv()
    return args.func(args)
