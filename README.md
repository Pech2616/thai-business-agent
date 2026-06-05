# 🇹🇭 Thai Business Research Agent

Daily automated research agent that monitors new business models, startups,
and trends in Thailand — runs free via GitHub Actions every morning at 8:00 AM Bangkok time.

## What it does

- Searches Google (geo-targeted Thailand) with Thai + English queries
- Reads full articles from Thai business portals and news sites
- Extracts and scores each finding (novelty, category, signal type)
- Deduplicates across days so you never see the same story twice
- Generates a structured Markdown briefing committed back to the repo
- Optionally pushes to Line Notify or Slack

## Quick setup (5 minutes)

### 1. Fork or create this repo on GitHub

```bash
git clone https://github.com/YOUR_USERNAME/thai-business-agent
cd thai-business-agent
```

### 2. Add GitHub Secrets

Go to **Settings → Secrets and variables → Actions → New repository secret**:

| Secret name | Where to get it |
|---|---|
| `ANTHROPIC_API_KEY` | console.anthropic.com |
| `SERPER_API_KEY` | serper.dev (free — 2,500 searches/month) |
| `LINE_NOTIFY_TOKEN` | notify-bot.line.me/en (optional) |
| `SLACK_WEBHOOK_URL` | api.slack.com/apps (optional) |

### 3. Enable Actions

Go to **Actions tab → "Thai Business Daily Research" → Enable workflow**

That's it. The workflow runs automatically at 01:00 UTC (08:00 Bangkok) every day.

### 4. Run manually anytime

Go to **Actions → Thai Business Daily Research → Run workflow**

You can also pass a `topic_override` to focus on a specific sector:
- `fintech and digital payments Thailand`
- `food delivery and cloud kitchen Thailand`
- `EV and clean energy startups Thailand`

## Output

Each run commits two files to `reports/`:

| File | Description |
|---|---|
| `reports/report_YYYY-MM-DD.md` | Full daily briefing |
| `reports/findings_YYYY-MM-DD.json` | Structured raw findings (for downstream use) |
| `reports/LATEST.md` | Always points to today's report |

## Report structure

```
# 🇹🇭 Thailand Business Intelligence — 2025-06-05

## Executive Summary
## 🔥 Trending Right Now
## 🌱 New & Emerging
## 📊 Sector Snapshot
## 💡 Pattern Analysis
## ⚠️ Watch List
## 📎 All Sources
```

## Customising search queries

Edit `SEARCH_QUERIES_TH` and `SEARCH_QUERIES_EN` at the top of `thai_business_agent.py`
to focus on sectors you care about (e.g. add `"ร้านอาหาร cloud kitchen ไทย"` for foodtech).

## Local development

```bash
pip install -r requirements.txt
cp .env.example .env
# fill in .env

python thai_business_agent.py --run          # run once
```

## Architecture

```
GitHub Actions cron (01:00 UTC / 08:00 BKK)
  └─ thai_business_agent.py --run --github-actions
       ├─ Research loop (Claude + tools)
       │    ├─ web_search  →  Serper API (Google, geo=TH)
       │    ├─ read_url    →  BeautifulSoup article extractor
       │    └─ save_finding → structured in-memory scratchpad
       ├─ Deduplication (.seen_urls.json committed to repo)
       ├─ Report generation (separate Claude call)
       ├─ Commit reports/ to repo
       └─ notify.py  →  Line Notify / Slack (optional)
```
