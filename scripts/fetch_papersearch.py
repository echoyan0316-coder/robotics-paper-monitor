"""Fetch journal/conference papers via the `paper-search` CLI subprocess.

We rely on the `paper-search` skill's binary (already installed at
/home/lenovo/paper-search-mcp). It supports 21 sources — for our purposes:
  - journals (T-RO/IJRR/RA-L/Sci.Robotics): query crossref + openalex + semantic
  - conferences (ICRA/IROS/RSS/CoRL): query dblp + semantic

Because the CLI is keyword-based (no native venue/date filter except `-y` on
semantic), we search with the venue name as the query, then filter results
client-side by venue substring + published_date.
"""
from __future__ import annotations

import json
import subprocess
from datetime import datetime
from typing import Iterable

PAPER_SEARCH_REPO = "/home/lenovo/paper-search-mcp"

JOURNAL_VENUES = {
    "IEEE T-RO": ["transactions on robotics", "t-ro", "ieee transactions on robotics"],
    "IJRR": ["international journal of robotics research", "ijrr"],
    "IEEE RA-L": ["robotics and automation letters", "ra-l", "ral"],
    "Science Robotics": ["science robotics"],
    "Autonomous Robots": ["autonomous robots"],
}

CONFERENCE_VENUES = {
    "ICRA": ["icra", "international conference on robotics and automation"],
    "IROS": ["iros", "intelligent robots and systems"],
    "RSS": ["robotics: science and systems", "robotics science and systems"],
    "CoRL": ["conference on robot learning", "corl"],
    "Humanoids": ["humanoid robots", "humanoids"],
}


def _run_search(query: str, sources: list[str], n_per_source: int = 20, year: str | None = None) -> dict:
    args = [
        "uv", "run", "--directory", PAPER_SEARCH_REPO,
        "paper-search", "search", query,
        "-n", str(n_per_source),
        "-s", ",".join(sources),
    ]
    if year:
        args += ["-y", year]
    proc = subprocess.run(args, capture_output=True, text=True, timeout=180)
    if proc.returncode != 0:
        return {"papers": [], "_error": proc.stderr[:500]}
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        # Strip trailing non-JSON noise that the CLI sometimes prints
        for end in range(len(proc.stdout), 0, -1):
            try:
                return json.loads(proc.stdout[:end])
            except json.JSONDecodeError:
                continue
        return {"papers": [], "_error": "json decode failed"}


def _normalize(p: dict, venue_label: str) -> dict:
    pub = (p.get("published_date") or "").split("T")[0]
    authors = p.get("authors") or ""
    if isinstance(authors, str):
        authors_list = [a.strip() for a in authors.split(";") if a.strip()]
    else:
        authors_list = list(authors)
    src = p.get("source") or "unknown"
    pid = p.get("paper_id") or p.get("doi") or p.get("url") or ""
    return {
        "source": src,
        "id": f"{src}:{pid}",
        "title": (p.get("title") or "").strip().rstrip("."),
        "abstract": (p.get("abstract") or "").strip(),
        "authors": authors_list,
        "published": pub,
        "url": p.get("url") or p.get("pdf_url") or "",
        "pdf_url": p.get("pdf_url") or "",
        "doi": p.get("doi") or "",
        "venue": venue_label,
    }


def _matches_venue(paper: dict, aliases: list[str]) -> bool:
    """Check if the paper's metadata mentions any of the venue aliases."""
    haystack = " ".join(
        [
            (paper.get("extra") or "").lower(),
            (paper.get("categories") or "").lower(),
            (paper.get("title") or "").lower(),
            (paper.get("abstract") or "").lower(),
        ]
    )
    return any(alias.lower() in haystack for alias in aliases)


def _within_window(paper: dict, since: datetime) -> bool:
    pub = (paper.get("published_date") or "").split("T")[0]
    if not pub:
        return False
    try:
        ts = datetime.strptime(pub, "%Y-%m-%d")
    except ValueError:
        return False
    return ts >= since


def fetch_journals(since: datetime, n_per_source: int = 20) -> list[dict]:
    items: list[dict] = []
    year = str(since.year) if since.year == datetime.utcnow().year else f"{since.year}-{datetime.utcnow().year}"
    for label, aliases in JOURNAL_VENUES.items():
        query = aliases[0]
        result = _run_search(query, sources=["crossref", "openalex", "semantic"], n_per_source=n_per_source, year=year)
        if "_error" in result:
            print(f"  [paper-search] {label}: {result['_error']}")
            continue
        for p in (result.get("papers") or []):
            if not _matches_venue(p, aliases):
                continue
            if not _within_window(p, since):
                continue
            items.append(_normalize(p, label))
    return items


def fetch_conferences(since: datetime, n_per_source: int = 20) -> list[dict]:
    items: list[dict] = []
    year = str(since.year) if since.year == datetime.utcnow().year else f"{since.year}-{datetime.utcnow().year}"
    for label, aliases in CONFERENCE_VENUES.items():
        query = aliases[0]
        result = _run_search(query, sources=["dblp", "semantic"], n_per_source=n_per_source, year=year)
        if "_error" in result:
            print(f"  [paper-search] {label}: {result['_error']}")
            continue
        for p in (result.get("papers") or []):
            if not _matches_venue(p, aliases):
                continue
            if not _within_window(p, since):
                continue
            items.append(_normalize(p, label))
    return items


if __name__ == "__main__":
    from datetime import timedelta
    since = datetime.utcnow() - timedelta(days=60)
    j = fetch_journals(since, n_per_source=10)
    print(f"Journals: {len(j)}")
    for it in j[:3]:
        print(f"  [{it['venue']}] {it['published']} {it['title'][:70]}")
    c = fetch_conferences(since, n_per_source=10)
    print(f"Conferences: {len(c)}")
    for it in c[:3]:
        print(f"  [{it['venue']}] {it['published']} {it['title'][:70]}")
