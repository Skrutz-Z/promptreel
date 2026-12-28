"""Local SQLite storage for API keys, jobs and settings. Nothing here leaves this machine.

Keys are kept in the local database (or read from environment variables such as
PROMPTREEL_RUNWAY_KEY) and are only ever shown masked in the UI.
"""

from __future__ import annotations

import json
import os
import sqlite3
import threading
import time
import uuid
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS keys (provider TEXT PRIMARY KEY, secret TEXT NOT NULL, saved REAL);
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY, created REAL, updated REAL, provider TEXT, model TEXT,
    user_prompt TEXT, prompt TEXT, style TEXT, camera TEXT, params TEXT DEFAULT '{}',
    status TEXT, progress REAL, handle TEXT DEFAULT '{}', error TEXT DEFAULT '',
    file TEXT DEFAULT '', mime TEXT DEFAULT '', bytes INTEGER DEFAULT 0, favorite INTEGER DEFAULT 0
);
CREATE INDEX IF NOT EXISTS jobs_status ON jobs(status);
"""
ACTIVE = ("queued", "submitting", "running")


def env_key(provider: str) -> str:
    return os.environ.get(f"PROMPTREEL_{provider.upper()}_KEY", "")


def mask(secret: str) -> str:
    if not secret:
        return ""
    return ("•" * 8) + secret[-4:] if len(secret) > 8 else "•" * len(secret)


class Store:
    def __init__(self, path: str | Path) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path), check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.lock = threading.RLock()

    def close(self) -> None:
        with self.lock:
            self.conn.commit()
            self.conn.close()

    # keys -------------------------------------------------------------------------------

    def key(self, provider: str) -> str:
        with self.lock:
            row = self.conn.execute("SELECT secret FROM keys WHERE provider=?", (provider,)).fetchone()
        return row["secret"] if row else env_key(provider)

    def key_status(self, provider: str) -> dict:
        with self.lock:
            row = self.conn.execute("SELECT secret, saved FROM keys WHERE provider=?", (provider,)).fetchone()
        if row:
            return {"set": True, "source": "saved", "masked": mask(row["secret"]), "saved": row["saved"]}
        env = env_key(provider)
        return {"set": bool(env), "source": "environment" if env else "", "masked": mask(env), "saved": None}

    def save_key(self, provider: str, secret: str) -> None:
        with self.lock:
            self.conn.execute(
                "INSERT INTO keys (provider, secret, saved) VALUES (?,?,?) "
                "ON CONFLICT(provider) DO UPDATE SET secret=excluded.secret, saved=excluded.saved",
                (provider, secret.strip(), time.time()),
            )
            self.conn.commit()

    def delete_key(self, provider: str) -> None:
        with self.lock:
            self.conn.execute("DELETE FROM keys WHERE provider=?", (provider,))
            self.conn.commit()

    # jobs -------------------------------------------------------------------------------

    def create_job(
        self, provider: str, model: str, user_prompt: str, prompt: str, style: str, camera: str, params: dict
    ) -> str:
        job_id = uuid.uuid4().hex[:12]
        now = time.time()
        with self.lock:
            self.conn.execute(
                "INSERT INTO jobs (id, created, updated, provider, model, user_prompt, prompt, style, camera,"
                " params, status, progress) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    job_id,
                    now,
                    now,
                    provider,
                    model,
                    user_prompt,
                    prompt,
                    style,
                    camera,
                    json.dumps(params),
                    "queued",
                    0.0,
                ),
            )
            self.conn.commit()
        return job_id

    def update_job(self, job_id: str, **fields) -> None:
        if "handle" in fields and not isinstance(fields["handle"], str):
            fields["handle"] = json.dumps(fields["handle"])
        fields["updated"] = time.time()
        sets = ", ".join(f"{k}=?" for k in fields)
        with self.lock:
            self.conn.execute(f"UPDATE jobs SET {sets} WHERE id=?", (*fields.values(), job_id))
            self.conn.commit()

    def job(self, job_id: str) -> dict | None:
        with self.lock:
            row = self.conn.execute("SELECT * FROM jobs WHERE id=?", (job_id,)).fetchone()
        return _job_dict(row) if row else None

    def jobs(self, limit: int = 200) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT ?", (limit,)).fetchall()
        return [_job_dict(r) for r in rows]

    def active_jobs(self) -> list[dict]:
        with self.lock:
            rows = self.conn.execute("SELECT * FROM jobs WHERE status IN (?,?,?) ORDER BY created", ACTIVE).fetchall()
        return [_job_dict(r) for r in rows]

    def delete_job(self, job_id: str) -> dict | None:
        job = self.job(job_id)
        with self.lock:
            self.conn.execute("DELETE FROM jobs WHERE id=?", (job_id,))
            self.conn.commit()
        return job


def _job_dict(row: sqlite3.Row) -> dict:
    data = dict(row)
    data["params"] = json.loads(data.get("params") or "{}")
    data["handle"] = json.loads(data.get("handle") or "{}")
    return data
