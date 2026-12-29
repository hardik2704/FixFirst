"""Hand the call summary to Ku. This service never sends WhatsApp itself."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import httpx


def deliver(summary: dict, *, url: str, secret: str, outbox_path: Path, client: httpx.Client | None = None) -> dict:
    record = {
        "created_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "status": "queued",
        "error": None,
    }
    if not summary.get("phone"):
        record["status"] = "held_no_phone"
    elif url:
        headers = {"Content-Type": "application/json"}
        if secret:
            headers["Authorization"] = f"Bearer {secret}"
        own = client is None
        http = client or httpx.Client(timeout=8.0)
        try:
            response = http.post(url, headers=headers, json=summary)
            if response.status_code >= 300:
                record["status"] = "failed"
                record["error"] = f"ku returned {response.status_code}"
            else:
                record["status"] = "sent_to_ku"
        except httpx.HTTPError as exc:
            record["status"] = "failed"
            record["error"] = type(exc).__name__
        finally:
            if own:
                http.close()
    _append(outbox_path, record)
    return record


def _append(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    if path.exists():
        rows = json.loads(path.read_text(encoding="utf-8") or "[]")
    rows.append(record)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


def read_outbox(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8") or "[]")
