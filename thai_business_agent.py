"""
Thai Business Research Agent — GitHub Actions edition.

Usage:
  python thai_business_agent.py --run                  # local run
  python thai_business_agent.py --run --github-actions # CI run (no schedule lib needed)
"""

import os, json, re, hashlib, httpx, argparse
from datetime import datetime, date
from pathlib import Path
from bs4 import BeautifulSoup
import anthropic

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])

# ─────────────────────────────────────────────────────────────────────────────
# Search queries  (edit these to focus on your sectors)
# ─────────────────────────────────────────────────────────────────────────────

SEARCH_QUERIES_TH = [
    "ธุรกิจใหม่ไทย 2025",
    "startups ไทย น่าสนใจ",
    "โมเดลธุรกิจใหม่ประเทศไทย",
    "ธุรกิจเทรนด์ไทย",
    "นักลงทุน ไทย สตาร์ทอัพ",
    "แฟรนไชส์ไทยใหม่",
    "ธุรกิจออนไลน์ไทย เติบโต",
]

SEARCH_QUERIES_EN = [
    "new business model Thailand 2025",
    "Thailand startup funding news",
    "trending business Thailand this week",
    "Thailand SME innovation",
    "Thailand tech startup launched",
    "foreign company entering Thailand market",
    "BOI Thailand new industry promotion",
]

THAI_PORTALS = [
    "https://techsauce.co",
    "https://www.bangkokpost.com/business",
    "https://www.nationthailand.com/business",
]

REPORT_DIR  = Path("reports")
SEEN_FILE   = Path(".seen_urls.json")
SUMMARY_FILE = Path("reports/LATEST.md")

# ─────────────────────────────────────────────────────────────────────────────
# Deduplication helpers
# ─────────────────────────────────────────────────────────────────────────────

def load_seen() -> set:
    if SEEN_FILE.exists():
        return set(json.loads(SEEN_FILE.read_text()))
    return set()

def save_seen(seen: set):
    SEEN_FILE.write_text(json.dumps(sorted(seen), indent=2))

def url_key(url: str) -> str:
    return hashlib.md5(url.strip().encode()).hexdigest()

# ─────────────────────────────────────────────────────────────────────────────
# Tool implementations
# ─────────────────────────────────────────────────────────────────────────────

def web_search(query: str, num: int = 8) -> str:
    api_key = os.environ.get("SERPER_API_KEY")
    if not api_key:
        return json.dumps([{
            "title": f"[mock] {query}",
            "url": "https://example.com",
            "snippet": "Add SERPER_API_KEY secret for real results.",
            "date": str(date.today()),
        }])
    try:
        r = httpx.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
            json={"q": query, "num": num, "gl": "th", "hl": "th"},
            timeout=20,
        )
        r.raise_for_status()
        items = r.json().get("organic", [])[:num]
        return json.dumps([{
            "title":   i.get("title", ""),
            "url":     i.get("link", ""),
            "snippet": i.get("snippet", ""),
            "date":    i.get("date", ""),
        } for i in items], ensure_ascii=False)
    except Exception as e:
        return json.dumps([{"error": str(e)}])


def read_url(url: str, max_chars: int = 3500) -> str:
    try:
        r = httpx.get(
            url,
            headers={"User-Agent": "Mozilla/5.0 (ThaiBusinessAgent/1.0)"},
            timeout=15,
            follow_redirects=True,
        )
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script","style","nav","footer","header","aside","form"]):
            tag.decompose()
        main = soup.find("article") or soup.find("main") or soup.body
        text = main.get_text("\n", strip=True) if main else ""
        lines = [l for l in text.splitlines() if len(l.strip()) > 30]
        return "\n".join(lines)[:max_chars] or "(no readable content)"
    except Exception as e:
        return f"(fetch error: {e})"


_findings: list[dict] = []

def save_finding(title, url, summary, category, novelty_score, signals) -> str:
    _findings.append({
        "title":         title,
        "url":           url,
        "summary":       summary,
        "category":      category,
        "novelty_score": novelty_score,
        "signals":       signals,
        "saved_at":      datetime.utcnow().isoformat(),
    })
    return f"Saved #{len(_findings)}: {title}"


def mark_done(readiness: str) -> str:
    return f"DONE: {readiness}"

# ─────────────────────────────────────────────────────────────────────────────
# Tool schemas
# ─────────────────────────────────────────────────────────────────────────────

TOOLS = [
    {
        "name": "web_search",
        "description": (
            "Search Google (geo-targeted Thailand) for business news and trends. "
            "Use Thai and English queries. Returns [{title, url, snippet, date}]."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "num":   {"type": "integer", "default": 8},
            },
            "required": ["query"],
        },
    },
    {
        "name": "read_url",
        "description": "Fetch and read the full text of an article or web page.",
        "input_schema": {
            "type": "object",
            "properties": {
                "url":       {"type": "string"},
                "max_chars": {"type": "integer", "default": 3500},
            },
            "required": ["url"],
        },
    },
    {
        "name": "save_finding",
        "description": (
            "Record a notable Thai business finding. "
            "Call for every interesting launch, trend, funding, or regulatory change."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "title":   {"type": "string"},
                "url":     {"type": "string"},
                "summary": {"type": "string", "description": "2-3 sentence summary"},
                "category": {
                    "type": "string",
                    "enum": [
                        "fintech","foodtech","healthtech","edtech","ecommerce",
                        "logistics","proptech","agritech","energytech",
                        "tourism","retail","manufacturing","social_media","other",
                    ],
                },
                "novelty_score": {
                    "type": "integer", "minimum": 1, "maximum": 10,
                    "description": "1=incremental, 10=entirely new business model",
                },
                "signals": {
                    "type": "array",
                    "items": {
                        "type": "string",
                        "enum": [
                            "new_launch","funding","acquisition","regulation",
                            "partnership","viral_trend","foreign_entry","ipo",
                        ],
                    },
                },
            },
            "required": ["title","url","summary","category","novelty_score","signals"],
        },
    },
    {
        "name": "mark_done",
        "description": (
            "Signal research is complete. Only call after running all queries, "
            "reading key articles, and saving all findings."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "readiness": {"type": "string"},
            },
            "required": ["readiness"],
        },
    },
]

# ─────────────────────────────────────────────────────────────────────────────
# Prompts
# ─────────────────────────────────────────────────────────────────────────────

def build_system(today: str, topic_override: str = "") -> str:
    focus = topic_override or (
        "new and interesting business models, startups, trends across all sectors in Thailand"
    )
    return f"""You are a Thai business intelligence researcher. Today is {today}.

Focus: {focus}

Research process:
1. Run ALL Thai-language queries first (surfaces local/social content)
2. Run ALL English queries for international coverage
3. Read the 2-3 most relevant URLs per search result set
4. Call save_finding for every interesting business or trend — be generous
5. Call mark_done only after all queries are exhausted and key articles are read

Prioritise:
- Content from the last 7 days
- Brand-new launches or concepts not yet widely known
- Funding events, acquisitions, and foreign market entries
- Trends gaining traction on Thai social media (TikTok, IG, Pantip)
- BOI / government policy changes enabling new industries

Save findings even when uncertain — the report stage will filter and score them.
"""

REPORT_SYSTEM = """You are a senior Thai business analyst writing a daily intelligence briefing.
Write in clear English. Use actual company names, founders, and figures where available.
Never fabricate details not present in the findings.
"""

REPORT_USER = """Using the raw findings below, write a structured Markdown report.

Format exactly as follows:

# 🇹🇭 Thailand Business Intelligence — {date}

## Executive Summary
2–3 sentences on the day's single most important theme.

## 🔥 Trending Right Now
Businesses or models that are getting significant attention today.
For each: **Name** — what it does, why it's trending, [source](url).

## 🌱 New & Emerging
Brand-new launches or concepts (novelty score ≥ 7). What's genuinely novel about each.

## 📊 Sector Snapshot
| Sector | Activity | Signal |
|--------|----------|--------|
One row per active sector.

## 💡 Pattern Analysis
1–2 paragraphs: what kinds of problems are Thai entrepreneurs solving today?
What consumer or macro trends are driving these models?

## ⚠️ Watch List
Regulatory changes, large funding rounds, or foreign entries that will matter in 30–90 days.

## 📎 All Sources
Numbered list of every URL cited.

---
Novelty key: score 7–10 = "New Model" 🆕 | 4–6 = "Evolving" 📈 | 1–3 = "Established" ✅

RAW FINDINGS:
{findings_json}
"""

# ─────────────────────────────────────────────────────────────────────────────
# Agent loop
# ─────────────────────────────────────────────────────────────────────────────

def dispatch(name: str, inp: dict) -> str:
    if name == "web_search":   return web_search(inp["query"], inp.get("num", 8))
    if name == "read_url":     return read_url(inp["url"], inp.get("max_chars", 3500))
    if name == "save_finding":
        return save_finding(
            inp["title"], inp["url"], inp["summary"],
            inp["category"], inp["novelty_score"], inp["signals"],
        )
    if name == "mark_done":    return mark_done(inp["readiness"])
    return f"(unknown tool: {name})"


def run_research(today: str, topic_override: str = "") -> list[dict]:
    _findings.clear()
    queries_th = SEARCH_QUERIES_TH
    queries_en = SEARCH_QUERIES_EN

    initial = (
        f"Today is {today}. Research Thai business trends.\n\n"
        f"Thai queries:\n" + "\n".join(f"- {q}" for q in queries_th) +
        f"\n\nEnglish queries:\n" + "\n".join(f"- {q}" for q in queries_en) +
        f"\n\nAlso check these portals:\n" + "\n".join(f"- {u}" for u in THAI_PORTALS)
    )
    messages = [{"role": "user", "content": initial}]
    system   = build_system(today, topic_override)

    print(f"\n[agent] Research loop starting...")
    for i in range(35):
        resp = client.messages.create(
            model="claude-opus-4-5",
            max_tokens=4096,
            system=system,
            tools=TOOLS,
            messages=messages,
        )
        messages.append({"role": "assistant", "content": resp.content})

        if resp.stop_reason != "tool_use":
            break

        results = []
        done = False
        for blk in resp.content:
            if blk.type != "tool_use":
                continue
            print(f"  iter {i+1:02d} | {blk.name:15s} | {str(blk.input)[:60]}...")
            out = dispatch(blk.name, blk.input)
            results.append({"type": "tool_result", "tool_use_id": blk.id, "content": out})
            if blk.name == "mark_done":
                done = True
        messages.append({"role": "user", "content": results})
        if done:
            break

    print(f"[agent] Research done. {len(_findings)} findings.")
    return list(_findings)


def generate_report(findings: list[dict], today: str) -> str:
    if not findings:
        return f"# 🇹🇭 Thailand Business Intelligence — {today}\n\nNo new findings today."

    prompt = REPORT_USER.format(
        date=today,
        findings_json=json.dumps(findings, ensure_ascii=False, indent=2),
    )
    resp = client.messages.create(
        model="claude-opus-4-5",
        max_tokens=6000,
        system=REPORT_SYSTEM,
        messages=[{"role": "user", "content": prompt}],
    )
    return resp.content[0].text

# ─────────────────────────────────────────────────────────────────────────────
# Save outputs
# ─────────────────────────────────────────────────────────────────────────────

def save_outputs(report: str, findings: list[dict], today: str):
    REPORT_DIR.mkdir(exist_ok=True)

    # Dated report
    report_path = REPORT_DIR / f"report_{today}.md"
    report_path.write_text(report, encoding="utf-8")

    # Always-latest symlink (for easy CI artifact pickup)
    SUMMARY_FILE.write_text(report, encoding="utf-8")

    # Raw findings JSON (useful for downstream processing)
    json_path = REPORT_DIR / f"findings_{today}.json"
    json_path.write_text(
        json.dumps(findings, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    print(f"[save] {report_path}")
    print(f"[save] {json_path}")
    return report_path

# ─────────────────────────────────────────────────────────────────────────────
# GitHub Actions summary  (writes to $GITHUB_STEP_SUMMARY)
# ─────────────────────────────────────────────────────────────────────────────

def write_github_summary(report: str, findings: list[dict]):
    summary_file = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_file:
        return
    stats = (
        f"| Metric | Value |\n|--------|-------|\n"
        f"| Findings | {len(findings)} |\n"
        f"| High novelty (≥7) | {sum(1 for f in findings if f['novelty_score'] >= 7)} |\n"
        f"| Funding signals | {sum(1 for f in findings if 'funding' in f['signals'])} |\n"
        f"| New launches | {sum(1 for f in findings if 'new_launch' in f['signals'])} |\n"
    )
    with open(summary_file, "w", encoding="utf-8") as fh:
        fh.write(stats + "\n\n---\n\n" + report)
    print("[github] Step summary written.")

# ─────────────────────────────────────────────────────────────────────────────
# Entry point
# ─────────────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run",            action="store_true")
    parser.add_argument("--github-actions", action="store_true",
                        help="Enable GitHub Actions extras (step summary, no schedule)")
    args = parser.parse_args()

    if not args.run:
        parser.print_help()
        return

    today          = date.today().isoformat()
    topic_override = os.environ.get("TOPIC_OVERRIDE", "").strip()

    seen     = load_seen()
    findings = run_research(today, topic_override)

    # Deduplicate against previously seen URLs
    new_findings = [f for f in findings if url_key(f["url"]) not in seen]
    seen.update(url_key(f["url"]) for f in new_findings)
    save_seen(seen)

    effective = new_findings if new_findings else findings
    print(f"[dedup] {len(effective)} effective findings ({len(findings)} raw)")

    report = generate_report(effective, today)
    save_outputs(report, effective, today)

    if args.github_actions:
        write_github_summary(report, effective)

    print("\n" + "="*60)
    print(report[:1000] + ("..." if len(report) > 1000 else ""))
    print("="*60)


if __name__ == "__main__":
    main()
