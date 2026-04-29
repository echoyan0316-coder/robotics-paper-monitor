"""Fetch recent arXiv cs.RO submissions via the official Atom API."""
from __future__ import annotations

import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from typing import Iterable

ARXIV_ENDPOINT = "http://export.arxiv.org/api/query"
NS = {
    "atom": "http://www.w3.org/2005/Atom",
    "arxiv": "http://arxiv.org/schemas/atom",
}


def _parse_entry(entry: ET.Element) -> dict:
    arxiv_id_full = entry.findtext("atom:id", default="", namespaces=NS).strip()
    arxiv_id = arxiv_id_full.rsplit("/", 1)[-1]
    title = " ".join((entry.findtext("atom:title", default="", namespaces=NS) or "").split())
    summary = " ".join((entry.findtext("atom:summary", default="", namespaces=NS) or "").split())
    published = entry.findtext("atom:published", default="", namespaces=NS)
    updated = entry.findtext("atom:updated", default="", namespaces=NS)
    authors = [
        (a.findtext("atom:name", default="", namespaces=NS) or "").strip()
        for a in entry.findall("atom:author", NS)
    ]
    primary_category = ""
    pc = entry.find("arxiv:primary_category", NS)
    if pc is not None:
        primary_category = pc.attrib.get("term", "")
    abs_link = arxiv_id_full
    pdf_link = ""
    for link in entry.findall("atom:link", NS):
        if link.attrib.get("title") == "pdf":
            pdf_link = link.attrib.get("href", "")
    return {
        "source": "arxiv",
        "id": f"arxiv:{arxiv_id}",
        "title": title,
        "abstract": summary,
        "authors": authors,
        "published": published,
        "updated": updated,
        "primary_category": primary_category,
        "url": abs_link,
        "pdf_url": pdf_link,
        "venue": "arXiv cs.RO",
    }


def fetch_arxiv(
    category: str = "cs.RO",
    since: datetime | None = None,
    max_results: int = 200,
) -> list[dict]:
    """Fetch recent arXiv entries in the given category, optionally filtered to >= `since`.

    `since` is compared against the entry's `updated` time (UTC). If None, no time filter.
    """
    params = {
        "search_query": f"cat:{category}",
        "sortBy": "submittedDate",
        "sortOrder": "descending",
        "max_results": str(max_results),
    }
    url = f"{ARXIV_ENDPOINT}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"User-Agent": "robotics-paper-monitor/0.1"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
    root = ET.fromstring(data)
    entries: list[dict] = []
    for entry in root.findall("atom:entry", NS):
        item = _parse_entry(entry)
        if since is not None:
            try:
                ts = datetime.fromisoformat(item["updated"].replace("Z", "+00:00"))
                # Normalize both sides to UTC-aware to allow comparison
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
                since_aware = since if since.tzinfo else since.replace(tzinfo=timezone.utc)
                if ts < since_aware:
                    continue
            except ValueError:
                pass
        entries.append(item)
    return entries


if __name__ == "__main__":
    items = fetch_arxiv(max_results=20)
    print(f"Fetched {len(items)} arXiv entries")
    for it in items[:3]:
        print(f"  - {it['title'][:80]}")
