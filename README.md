# Robotics Paper Monitor

A Claude Code skill for monitoring daily robotics literature from arXiv cs.RO and top journals (T-RO, IJRR, RA-L, Science Robotics, etc).

## Features

- **arXiv cs.RO** - Daily preprints from the robotics category
- **Top Journals** - Crossref API queries by ISSN for major robotics journals
- **Keyword Ranking** - Papers scored by user-defined keywords (high/medium/low priority)
- **Deduplication** - Tracks seen papers to avoid repeats
- **Markdown Reports** - Daily digests archived by date

## Installation

Copy this directory to your Claude Code skills folder:

```bash
cp -r robotics-paper-monitor ~/.claude/skills/
```

## Usage

From within the skill directory:

```bash
# Today's digest
python3 -m scripts.build_report

# Specific date range
python3 -m scripts.build_report --since 2026-04-25

# Only keyword-matching papers
python3 -m scripts.build_report --keywords-only

# Include conferences (slow, may timeout)
python3 -m scripts.build_report --include-conferences
```

Reports are written to `~/paper/daily/YYYY-MM-DD.md`.

## Configuration

Edit `config/keywords.json` to customize your interests:

```json
{
  "high": ["foundation model", "vision-language-action", "humanoid"],
  "medium": ["reinforcement learning", "imitation learning", "SLAM"],
  "low": ["robot", "control", "planning"]
}
```

Scoring: title hits get full points (10/5/2), abstract hits get half.

## Project Structure

```
├── SKILL.md                 # Claude Code skill definition
├── scripts/
│   ├── build_report.py      # Main entry point
│   ├── fetch_arxiv.py       # arXiv API client
│   ├── fetch_journals.py    # Crossref journal API
│   ├── fetch_conferences.py # DBLP conference API
│   ├── rank_papers.py       # Keyword scoring
│   └── seen_db.py           # Deduplication storage
├── config/
│   └── keywords.json        # User interest keywords
├── references/
│   └── venues.md            # Venue metadata
└── data/
    └── seen.json            # Tracked paper IDs
```

## Data Sources

| Source | API | Status |
|--------|-----|--------|
| arXiv cs.RO | `export.arxiv.org/api` | ✅ Stable |
| Journals | `api.crossref.org` | ✅ Stable |
| Conferences | `dblp.org/search/publ/api` | ⚠️ Slow/optional |

## License

MIT
