"""Fetch recent journal papers via Crossref API filtered by ISSN.

Crossref is free, no auth, and reliably supports `from-pub-date` and `issn`
filters — which is exactly the "give me what's new in T-RO this week" shape we
want. Per Crossref's etiquette guide, we include `mailto=` to land in their
"polite pool" (faster, more lenient on rate limits).
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from datetime import datetime
from typing import Iterable

CROSSREF_WORKS = "https://api.crossref.org/works"
MAILTO = "robotics-monitor@local"

# Map venue label -> list of ISSNs (any match wins)
JOURNALS = {
    "IEEE T-RO": ["1552-3098", "1941-0468"],
    "IJRR": ["0278-3649", "1741-3176"],
    "IEEE RA-L": ["2377-3766"],
    "Science Robotics": ["2470-9476"],
    "IEEE T-ASE": ["1545-5955"],
    "Autonomous Robots": ["0929-5593", "1573-7527"],
    "Soft Robotics": ["2169-5172"],
    "Journal of Field Robotics": ["1556-4959", "1556-4967"],
}


def _pub_date(work: dict) -> str:
    # Prefer the earliest concrete date — for RA-L, `published-online` is when
    # the paper actually appeared, while `published-print` is months later.
    for key in ("published", "published-online", "issued", "published-print", "created"):
        node = work.get(key) or {}
        parts = (node.get("date-parts") or [None])[0]
        if not parts:
            continue
        # date-parts is e.g. [2026, 4, 12] or [2026, 4] or [2026]
        y = parts[0] if len(parts) >= 1 else None
        m = parts[1] if len(parts) >= 2 else 1
        d = parts[2] if len(parts) >= 3 else 1
        if y:
            try:
                return datetime(y, m or 1, d or 1).strftime("%Y-%m-%d")
            except ValueError:
                continue
    return ""


_JATS_RE = None


def _strip_jats(text: str) -> str:
    """Remove JATS XML tags Crossref leaves in abstracts; collapse whitespace."""
    global _JATS_RE
    import re
    if _JATS_RE is None:
        _JATS_RE = re.compile(r"<\/?jats:[^>]+>")
    cleaned = _JATS_RE.sub(" ", text)
    return " ".join(cleaned.split())


def _normalize(work: dict, venue_label: str) -> dict:
    title_list = work.get("title") or []
    title = (title_list[0] if title_list else "").strip()
    abstract = _strip_jats((work.get("abstract") or "").strip())
    authors = []
    for a in (work.get("author") or []):
        name = " ".join(filter(None, [a.get("given"), a.get("family")])).strip()
        if name:
            authors.append(name)
    doi = work.get("DOI") or ""
    url = work.get("URL") or (f"https://doi.org/{doi}" if doi else "")
    pub = _pub_date(work)
    pid = doi or url or title
    return {
        "source": "crossref",
        "id": f"crossref:{pid}",
        "title": title,
        "abstract": abstract,
        "authors": authors,
        "published": pub,
        "url": url,
        "doi": doi,
        "venue": venue_label,
    }


def _http_get_json(url: str) -> dict:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": f"robotics-paper-monitor/0.1 (mailto:{MAILTO})",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_journals(since: datetime, per_venue: int = 30) -> list[dict]:
    """Pull journal-article works for tracked ISSNs published on/after `since`."""
    items: list[dict] = []
    seen_ids: set[str] = set()
    since_str = since.strftime("%Y-%m-%d")
    for label, issns in JOURNALS.items():
        # A journal often has both an electronic and a print ISSN. Crossref
        # records may list either or both, so we query each ISSN and de-dup
        # on the normalized id (DOI) within this function.
        for issn in issns:
            params = {
                "filter": f"issn:{issn},from-pub-date:{since_str},type:journal-article",
                "rows": str(per_venue),
                "sort": "published",
                "order": "desc",
                "mailto": MAILTO,
            }
            url = f"{CROSSREF_WORKS}?{urllib.parse.urlencode(params)}"
            try:
                data = _http_get_json(url)
            except Exception as e:
                print(f"  [crossref] {label} ({issn}): {e}")
                continue
            for w in (data.get("message", {}).get("items") or []):
                paper = _normalize(w, label)
                pid = paper.get("id")
                if pid and pid in seen_ids:
                    continue
                seen_ids.add(pid)
                items.append(paper)
    return items


if __name__ == "__main__":
    from datetime import timedelta
    since = datetime.utcnow() - timedelta(days=60)
    j = fetch_journals(since, per_venue=10)
    print(f"Journals: {len(j)} items")
    by_venue: dict = {}
    for it in j:
        by_venue.setdefault(it["venue"], 0)
        by_venue[it["venue"]] += 1
    for v, n in by_venue.items():
        print(f"  {v}: {n}")
    for it in j[:5]:
        print(f"    [{it['venue']}] {it['published']} {it['title'][:70]}")
