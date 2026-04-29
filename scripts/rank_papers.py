"""Score papers by keyword matches against a user-tunable keyword config.

Title hits use the listed weight; abstract hits get half the weight.
Match is case-insensitive substring (whole-word-ish via boundary checks would
be safer, but substring is closer to what users actually want — e.g. they
want "VLA" to match "VLA-Foo" and "robot" to match "robotic").
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DEFAULT_KEYWORDS = Path(__file__).resolve().parent.parent / "config" / "keywords.json"
WEIGHTS = {"high": 10, "medium": 5, "low": 2}


def load_keywords(path: Path = DEFAULT_KEYWORDS) -> dict[str, list[str]]:
    if not path.exists():
        return {"high": [], "medium": [], "low": []}
    data = json.loads(path.read_text())
    return {tier: data.get(tier) or [] for tier in WEIGHTS}


def _count_hits(text: str, words: list[str]) -> list[str]:
    """Return the list of words that appear in `text` (case-insensitive substring)."""
    if not text or not words:
        return []
    lower = text.lower()
    hits = []
    for w in words:
        if w and w.lower() in lower:
            hits.append(w)
    return hits


def score_paper(paper: dict, keywords: dict[str, list[str]]) -> tuple[int, list[str]]:
    title = paper.get("title", "")
    abstract = paper.get("abstract", "")
    score = 0
    matched: list[str] = []
    for tier, weight in WEIGHTS.items():
        words = keywords.get(tier) or []
        for w in _count_hits(title, words):
            score += weight
            matched.append(w)
        for w in _count_hits(abstract, words):
            score += weight // 2
            matched.append(w)
    # Dedup matched while preserving order
    seen = set()
    deduped = []
    for m in matched:
        if m not in seen:
            seen.add(m)
            deduped.append(m)
    return score, deduped


def rank(papers: list[dict], keywords: dict[str, list[str]]) -> list[dict]:
    """Annotate each paper with `_score` and `_matched`, return sorted desc by score."""
    annotated = []
    for p in papers:
        score, matched = score_paper(p, keywords)
        annotated.append({**p, "_score": score, "_matched": matched})
    annotated.sort(key=lambda p: (p["_score"], p.get("published", "")), reverse=True)
    return annotated
