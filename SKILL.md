---
name: robotics-paper-monitor
description: Use this skill whenever the user asks to monitor, fetch, summarize, or check today's/recent robotics papers, top robotics journals/conferences, or daily research digests. Triggers include mentions of arXiv cs.RO, IEEE T-RO, IJRR, RA-L, Science Robotics, ICRA, IROS, RSS, CoRL, "今天/今日机器人新论文", "顶刊更新", "论文日报", "paper digest", "看下机器人方向", "更新一下论文". Make sure to use this skill even when the user does not explicitly say the word "skill" — any request about checking what's new in robotics literature should trigger it.
version: 0.1.0
---

# Robotics Paper Monitor

Build a daily digest of new robotics literature from arXiv `cs.RO` preprints and top journals (T-RO / IJRR / RA-L / Science Robotics / T-ASE / Autonomous Robots). Output is a Markdown file archived by date under `/home/lenovo/paper/daily/` and a top-5 summary printed to the terminal.

Conference papers (ICRA / IROS / RSS / CoRL) are available via `--include-conferences` but disabled by default because DBLP is slow and often times out.

## When to invoke

The user says things like:
- "看下今天机器人方向新论文"
- "更新一下论文 / 论文日报 / paper digest"
- "Science Robotics 这周有啥"
- "arXiv cs.RO 今天有什么新东西"
- "补一下最近三天的机器人论文"

If the request is genuinely about *some other* robotics task (writing code, debugging a robot, etc.), do not invoke this skill.

## How it works (one command)

The whole pipeline is wrapped in one CLI. From any working directory:

```bash
python3 -m scripts.build_report
```

…run from inside the skill directory `/home/lenovo/.claude/skills/robotics-paper-monitor/`. The script:

1. Pulls fresh papers from arXiv + OpenAlex (顶刊 + 顶会)
2. Deduplicates against `data/seen.json` (so the user never sees the same paper twice)
3. Ranks by keyword weights from `config/keywords.json`
4. Writes a report to `/home/lenovo/paper/daily/YYYY-MM-DD.md`
5. Prints a top-5 summary + the report path to stdout

## Standard workflow

When invoked, run these steps in order:

1. `cd /home/lenovo/.claude/skills/robotics-paper-monitor`
2. `python3 -m scripts.build_report` (default = today; needs network)
3. Read the printed top-5 summary back to the user, mention the report path.

Optional flags:
- `--since YYYY-MM-DD` — capture a date range (e.g., "近三天" / "上周")
- `--keywords-only` — only show papers matching your keywords
- `--include-conferences` — enable DBLP conference query (slow, may timeout)

## Things to flag to the user proactively

- **顶刊基本不会每天更新**: T-RO 双月刊, IJRR 月刊, Science Robotics 周刊, RA-L 月刊。多数日子顶刊段会空，正常现象。新内容主要来自 arXiv (`cs.RO`)。
- **OpenAlex 索引有 1-4 周滞后**: 论文今天正式出版，可能下周才出现在 OpenAlex。所以"今日新文章"对顶刊段来说更多是"今天才被索引"。
- **arXiv 周末不公告**: 周六周日通常拿不到新内容（arXiv 全球策略）。
- **首次运行**: `data/seen.json` 不存在时会拉过去 24 小时全部 cs.RO（数十篇）。如果想补抓更多，加 `--since`。

## Customization

- **改关键词与权重**: 编辑 `config/keywords.json`。三档分组：`high`(命中题目得 10 分) / `medium`(5 分) / `low`(2 分)，摘要命中折半。改完不需要重启任何东西，下次运行立刻生效。
- **加/删 venue**: 编辑 `references/venues.md` 同时改 `scripts/fetch_openalex.py` 顶部的 ISSN/source_id 表。

## Files in this skill

- `scripts/build_report.py` — 主入口
- `scripts/fetch_arxiv.py` — arXiv API 客户端
- `scripts/fetch_journals.py` — Crossref 期刊 API 客户端
- `scripts/fetch_conferences.py` — DBLP 会议 API 客户端
- `scripts/rank_papers.py` — 关键词加权打分
- `scripts/seen_db.py` — 去重存储 (JSON)
- `references/venues.md` — venue 元数据清单
- `config/keywords.json` — 用户兴趣关键词
- `data/seen.json` — 已上报过的 paper id（自动维护，勿手改）

## Future enhancements (not yet implemented)

- 用 `/schedule` 注册每日定时跑（云端 agent，不需用户在线）
- 周日跑"过去 7 天汇总"模式
- 学习用户后续点开了哪些 paper，自动微调关键词权重
