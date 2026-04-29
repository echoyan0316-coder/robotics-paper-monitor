"""Persistent set of paper IDs we've already shown to the user."""
from __future__ import annotations

import json
from pathlib import Path

DEFAULT_PATH = Path(__file__).resolve().parent.parent / "data" / "seen.json"


def load(path: Path = DEFAULT_PATH) -> set[str]:
    if not path.exists():
        return set()
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError:
        return set()
    return set(data.get("seen_ids") or [])


def save(seen: set[str], path: Path = DEFAULT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Cap growth so the file can't balloon forever; 50k IDs is months of papers.
    capped = list(seen)
    if len(capped) > 50000:
        capped = capped[-50000:]
    path.write_text(json.dumps({"seen_ids": capped}, indent=2))


def filter_unseen(items: list[dict], seen: set[str]) -> list[dict]:
    return [it for it in items if it.get("id") and it["id"] not in seen]
