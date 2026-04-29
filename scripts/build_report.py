"""Daily robotics-paper digest entry point.

Pipeline:
    arXiv  + journals (Crossref by ISSN) + conferences (DBLP) ─┐
                                                                │
                                            de-dup against seen.json
                                                                │
                                            score by config/keywords.json
                                                                │
                                            write Markdown report
                                                                │
                                            print top-5 to stdout

Run from inside the skill directory:
    python3 -m scripts.build_report                  # today's digest
    python3 -m scripts.build_report --since 2026-04-25
    python3 -m scripts.build_report --keywords-only  # only papers with score > 0
"""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
from pathlib import Path

from scripts.fetch_arxiv import fetch_arxiv
from scripts.fetch_journals import fetch_journals
from scripts.fetch_conferences import fetch_conferences
from scripts.rank_papers import load_keywords, rank
from scripts import seen_db

REPORT_DIR = Path("/home/lenovo/paper/daily")


def _parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="Generate today's robotics paper digest")
    p.add_argument(
        "--since",
        type=str,
        default=None,
        help="ISO date (YYYY-MM-DD). Default = 1 day ago for arXiv, current year for confs.",
    )
    p.add_argument(
        "--keywords-only",
        action="store_true",
        help="Hide papers that don't match any user keyword.",
    )
    p.add_argument(
        "--include-conferences",
        action="store_true",
        help="Include DBLP conference query (slow and often times out).",
    )
    p.add_argument(
        "--top",
        type=int,
        default=5,
        help="How many papers to print to stdout (default 5).",
    )
    return p.parse_args()


def _format_paper(p: dict) -> str:
    title = p.get("title") or "(no title)"
    venue = p.get("venue") or p.get("source") or ""
    pub = p.get("published") or ""
    score = p.get("_score", 0)
    matched = p.get("_matched") or []
    authors = p.get("authors") or []
    author_line = ", ".join(authors[:3])
    if len(authors) > 3:
        author_line += f", +{len(authors) - 3}"
    abstract = (p.get("abstract") or "").strip()
    if abstract:
        # Take first ~280 chars to keep the report scannable
        if len(abstract) > 280:
            abstract = abstract[:280].rsplit(" ", 1)[0] + "…"
    url = p.get("url") or p.get("pdf_url") or ""

    parts = [
        f"### {title}",
        f"- **Venue**: {venue} · **Date**: {pub} · **Score**: {score}"
        + (f" · **Hits**: {', '.join(matched)}" if matched else ""),
    ]
    if author_line:
        parts.append(f"- **Authors**: {author_line}")
    if url:
        parts.append(f"- **Link**: {url}")
    if abstract:
        parts.append(f"- **Abstract**: {abstract}")
    return "\n".join(parts)


def _section(title: str, papers: list[dict], limit: int | None = None) -> str:
    if not papers:
        return f"## {title}\n\n_No new papers in this window._\n"
    shown = papers[:limit] if limit else papers
    body = "\n\n".join(_format_paper(p) for p in shown)
    note = ""
    if limit and len(papers) > limit:
        note = f"\n\n_…and {len(papers) - limit} more (full list above the cutoff)._"
    return f"## {title} ({len(papers)} new)\n\n{body}{note}\n"


def main() -> int:
    args = _parse_args()
    today = datetime.now(timezone.utc).date()
    if args.since:
        since = datetime.fromisoformat(args.since)
    else:
        since = datetime.combine(today, datetime.min.time()) - timedelta(days=1)

    print(f"[monitor] window: from {since.date()} to {today}")
    print("[monitor] fetching arXiv cs.RO …")
    try:
        arxiv = fetch_arxiv(since=since, max_results=200)
    except Exception as e:
        print(f"  arxiv fetch failed: {e}")
        arxiv = []
    print(f"  arXiv: {len(arxiv)} entries")

    print("[monitor] fetching journals (Crossref by ISSN) …")
    try:
        journals = fetch_journals(since=since, per_venue=30)
    except Exception as e:
        print(f"  crossref fetch failed: {e}")
        journals = []
    print(f"  Journals: {len(journals)} entries")

    if args.include_conferences:
        print("[monitor] fetching conferences (DBLP) …")
        try:
            confs = fetch_conferences(since=since, max_per_conference=100)
        except Exception as e:
            print(f"  dblp fetch failed: {e}")
            confs = []
        print(f"  Conferences: {len(confs)} entries")
    else:
        print("[monitor] skipping conferences (use --include-conferences to enable)")
        confs: list[dict] = []

    # De-duplicate
    seen = seen_db.load()
    new_arxiv = seen_db.filter_unseen(arxiv, seen)
    new_journals = seen_db.filter_unseen(journals, seen)
    new_confs = seen_db.filter_unseen(confs, seen)
    print(
        f"[monitor] after de-dup: arXiv {len(new_arxiv)}, journals {len(new_journals)},"
        f" confs {len(new_confs)}"
    )

    # Score
    keywords = load_keywords()
    new_arxiv = rank(new_arxiv, keywords)
    new_journals = rank(new_journals, keywords)
    new_confs = rank(new_confs, keywords)

    if args.keywords_only:
        new_arxiv = [p for p in new_arxiv if p["_score"] > 0]
        new_journals = [p for p in new_journals if p["_score"] > 0]
        new_confs = [p for p in new_confs if p["_score"] > 0]

    # Mark as seen so we don't show them again next run
    for batch in (new_arxiv, new_journals, new_confs):
        for p in batch:
            if p.get("id"):
                seen.add(p["id"])
    seen_db.save(seen)

    # Write the markdown report — but if there's nothing new and a report
    # already exists for today, leave it alone (a second run in the same day
    # shouldn't erase the first run's findings).
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORT_DIR / f"{today.isoformat()}.md"
    nothing_new = not (new_arxiv or new_journals or new_confs)
    if nothing_new and report_path.exists():
        print(f"[monitor] no new papers; preserving existing report at {report_path}")
    else:
        sections = [
            f"# Robotics Paper Digest — {today.isoformat()}",
            f"_Window: {since.date()} → {today} · "
            f"Sources: arXiv cs.RO + Crossref (journals) + DBLP (conferences)_\n",
            _section("Top Journals", new_journals),
            _section("Top Conferences", new_confs, limit=20),
            _section("arXiv cs.RO Preprints", new_arxiv, limit=30),
        ]
        report_path.write_text("\n".join(sections))

    # Stdout summary: top N across all sources
    everything = sorted(
        new_journals + new_confs + new_arxiv,
        key=lambda p: (p.get("_score", 0), p.get("published", "")),
        reverse=True,
    )
    print(f"\n[monitor] report: {report_path}")
    if not everything:
        print("[monitor] nothing new in this window.")
        return 0
    print(f"[monitor] top {min(args.top, len(everything))}:")
    for p in everything[: args.top]:
        venue = p.get("venue") or p.get("source")
        print(
            f"  [{venue}] (score={p.get('_score', 0)}) "
            f"{p.get('title', '')[:80]}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
