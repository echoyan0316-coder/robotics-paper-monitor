"""Fetch recent conference papers via DBLP search API.

DBLP only stores year-level granularity (no month/day) and no abstracts, but
it has comprehensive, current conference indexing — which OpenAlex doesn't.
We accept the abstract gap; the report still gives users titles/authors/links
so they can click through.

Daily-monitoring works because the de-duper (seen.json) only surfaces papers
the user hasn't been shown before — so when DBLP indexes a fresh batch of
ICRA 2026 papers next month, the user sees only those new ones.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Iterable

DBLP_SEARCH = "https://dblp.org/search/publ/api"

# Conference label -> DBLP venue token (lowercase)
CONFERENCES = {
    "ICRA": "icra",
    "IROS": "iros",
    "RSS": "rss",
    "CoRL": "corl",
    "Humanoids": "humanoids",
}


def _http_get_json(url: str, timeout: int = 15) -> dict:
    # DBLP appears to rate-limit by User-Agent; a generic UA gets through more
    # reliably than a custom one. We use a short timeout because DBLP
    # occasionally hangs — better to fail fast and skip a venue than block.
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; robotics-paper-monitor)",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _normalize(info: dict, venue_label: str) -> dict:
    title = (info.get("title") or "").rstrip(".").strip()
    year_str = str(info.get("year") or "")
    pub = f"{year_str}-01-01" if year_str.isdigit() else ""
    raw_authors = info.get("authors") or {}
    auth_node = raw_authors.get("author") if isinstance(raw_authors, dict) else None
    authors: list[str] = []
    if isinstance(auth_node, list):
        for a in auth_node:
            if isinstance(a, dict):
                authors.append((a.get("text") or "").strip())
            else:
                authors.append(str(a).strip())
    elif isinstance(auth_node, dict):
        authors.append((auth_node.get("text") or "").strip())
    elif isinstance(auth_node, str):
        authors.append(auth_node.strip())
    url = info.get("ee") or info.get("url") or ""
    doi = ""
    if "doi.org/" in url:
        doi = url.split("doi.org/", 1)[-1]
    pid = info.get("key") or doi or url or title
    return {
        "source": "dblp",
        "id": f"dblp:{pid}",
        "title": title,
        "abstract": "",  # DBLP has no abstracts
        "authors": [a for a in authors if a],
        "published": pub,
        "url": url,
        "doi": doi,
        "venue": venue_label,
    }


def _query_dblp(venue_token: str, year: int, max_hits: int = 300) -> list[dict]:
    """Query DBLP, paged. Retry once on transient 500."""
    import time
    out: list[dict] = []
    first = 0
    page_size = min(300, max_hits)  # DBLP accepts up to 1000 but 300 is safer
    while first < max_hits:
        params = {
            "q": f"venue:{venue_token} year:{year}",
            "h": str(min(page_size, max_hits - first)),
            "f": str(first),
            "format": "json",
        }
        url = f"{DBLP_SEARCH}?{urllib.parse.urlencode(params)}"
        attempts = 0
        while True:
            try:
                data = _http_get_json(url)
                break
            except Exception as e:
                attempts += 1
                if attempts >= 3:
                    print(f"  [dblp] {venue_token} {year} (offset {first}): {e}")
                    return out
                time.sleep(2 * attempts)
        hits = (((data.get("result") or {}).get("hits") or {}).get("hit") or [])
        if not hits:
            break
        for h in hits:
            info = h.get("info") or {}
            out.append(info)
        if len(hits) < page_size:
            break
        first += page_size
        time.sleep(0.5)  # DBLP rate-limits aggressively
    return out


def fetch_conferences(since: datetime, max_per_conference: int = 300) -> list[dict]:
    """Pull conference papers from DBLP for years overlapping `since` -> now.

    Conference papers in DBLP only have year-level dates, so we just fetch the
    union of years that overlap [since, now]. Cap each conf-year to keep the
    number of HTTP calls bounded — fresh papers float to the top in DBLP's
    default ordering, and the de-duper handles repeat appearances.
    """
    items: list[dict] = []
    end_year = datetime.utcnow().year
    start_year = since.year
    for label, token in CONFERENCES.items():
        for year in range(start_year, end_year + 1):
            infos = _query_dblp(token, year, max_hits=max_per_conference)
            for info in infos:
                items.append(_normalize(info, label))
    return items


if __name__ == "__main__":
    from datetime import timedelta
    since = datetime(2025, 1, 1)
    c = fetch_conferences(since, max_per_conference=200)
    print(f"Conferences: {len(c)} items")
    by_venue: dict = {}
    for it in c:
        by_venue.setdefault(it["venue"], 0)
        by_venue[it["venue"]] += 1
    for v, n in by_venue.items():
        print(f"  {v}: {n}")
    for it in c[:5]:
        print(f"    [{it['venue']}] {it['published']} {it['title'][:70]}")
