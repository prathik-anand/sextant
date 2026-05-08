```
                                  ╭───────────────────────────────╮
                                  │                               │
                                  │     ⌖   S E X T A N T         │
                                  │                               │
                                  │     treat any website         │
                                  │     as a table                │
                                  │                               │
                                  ╰───────────────────────────────╯
```

# Sextant ⌖

> **Treat any website as a table. Query the live web like a database. Every row carries a receipt that re-derives — and catches the live web drifting.**

Sextant is a web data agent that turns one English question into rows you can trust. The agent fans out across the live web — paywalled, JS-heavy, region-locked, cookie-walled — pulls structured data, joins across sources, and stamps every cell with a re-derivable receipt.

**Built for the Web Data Agent Hackathon — Bright Data × lablab.ai (May 25–31, 2026).**

---

## The problem

Today, getting a fresh, structured cross-site answer means writing six scrapers and praying they don't break overnight. Perplexity gives prose, not rows. Google gives a search-engine-ranked list, not a typed table. ChatGPT browses one site at a time and forgets the answer the moment the chat scrolls.

Sextant treats the live web as a database — and gives every row a receipt so you can prove the answer hasn't drifted by tomorrow.

## Drift is the new primitive — what makes Sextant *not* a citation tool

A receipt that always reads "OK" is a lie about the live web. Sextant's receipts are not document citations; they are **claims that re-derive against a moving page**. Click **Re-run receipt**, and the agent re-fetches the source URL, re-extracts the value, and tells you one of three things:

- **⌖ FRESH** — page hash matches; the value re-derives identically.
- **⌖ DRIFT (page changed, span intact)** — the page is byte-different but the verbatim quoted span is still present; your value is still derivable.
- **⌖ DRIFT (span gone)** — the verbatim text that produced this value is no longer on the page; the answer is no longer derivable from this URL.

This is the daylight between Sextant and any "AI source citation" tool: **drift detection is the product surface, not a footnote.** Try the **Drift catch** demo button — the second access of the same page returns a real, hand-authored drift; the modal flips from FRESH to DRIFT with a content diff, and the table cell itself rewrites to show the strikethrough plus the new value. Receipts that re-derive against a moving web are what make the table trustworthy in 24 hours, not just at fetch time.

## The four MCP actions, end-to-end

The agent's plan compiles to Bright Data's MCP capabilities:

| Action | What Sextant uses it for |
|---|---|
| **Discover** | Decide which sites can answer the user's question. |
| **Access** | Fetch them — JS-rendered, paywalled, geo-locked. |
| **Extract** | Pull typed rows from messy HTML (LLM-assisted, schema-aware). |
| **Interact** | Pagination, "Load more", filters, search forms, follow links. |

Each action lights up in the UI as the agent runs, with honest per-step timing (real ms, with an explicit `+N render` annotation when we synthesize a minimum visible interval). By the time the table renders, the judge has watched all four MCP actions land in sequence.

## The receipt

Every cell carries a `🧾` chip. Click it to see:

```
id              rcpt_a1b2c3d4e5f6
cell            row_demo.founder_handle
value           @mirasuresh
source URL      https://www.ycombinator.com/companies/aequora/jobs
page hash       sha256:b7c2e1...
fetched at      2026-05-08T20:14:33Z
provider        brightdata-mcp
quoted span     "Founder: Mira Suresh. @mirasuresh"
```

Click **Re-run receipt** and Sextant re-fetches the source URL, re-extracts, and reports:

- ⌖ FRESH — value re-derives identically (page hash matches)
- ⌖ DRIFT — page changed (here's the diff: what's added, removed, changed)

Drift is a feature, not a bug. The whole point of a receipt is that you can re-run it tomorrow and *catch* the divergence.

## Five demo queries

Each runs in under 8 seconds and exercises a different MCP action mix or a different shape.

| # | Query | What it shows |
|---|---|---|
| 1 | `Active YC W26 companies hiring backend engineers in the last 7 days, with founder Twitter handle.` | All four MCP actions; cross-site (YC ↔ Twitter). |
| 2 | `Top GitHub repos trending today, with last commit message and maintainer's most recent blog post.` | Multi-hop interact (repo → maintainer → personal blog). |
| 3 | `GPU cloud providers ranked by cheapest A100 hourly price (us-east, USD), verified < 1h ago.` | Heavy interact (region/currency dropdowns); freshness emphasis. |
| 4 | `Recent funding rounds (last 30 days) for active YC W26 companies, with round size and lead investor.` | Joins with Q1 on `company` — same company, both hiring AND just raised. |
| 5 | `Lambda Labs A100 (40GB SXM) hourly price right now (us-east) — drift catch.` | Re-run receipt produces a **real** drift: $1.10 → $1.18, hash mismatch, content diff visible. |

Click any **Demo** button. Click any `⌖` chip on a row. Click **Re-run receipt**.

## How to run it

```bash
# 0. you'll need python 3.11+
git clone https://github.com/prathik-anand/sextant
cd sextant

# 1. install
pip install -e ".[dev]"

# 2. (optional) drop in real keys; without them, sextant runs in mock mode
cp .env.example .env
# edit .env to add ANTHROPIC_API_KEY and BRIGHTDATA_API_KEY

# 3. run
uvicorn app.main:app --reload --port 8000

# 4. open
# http://localhost:8000
# (then click any "Demo" button — no keys required for the demo path)

# 5. tests
pytest -q
```

## Architecture in one breath

```
Browser (one HTML page)
   │
   ▼
FastAPI: /, /query, /receipt/<id>, /join, /traces, /demo/<n>
   │
   ├─→ LLMProvider (anthropic-claude | mock-llm)
   │     parse_query · extract_rows · suggest_join_column
   │
   └─→ WebDataProvider (brightdata-mcp | mock-webdata)
         discover · access · interact · extract_hint
```

Both providers are interface-driven. Without keys, Sextant runs entirely in mock mode against deterministic fixtures — the demo path is identical, byte for byte. With keys, the same calls hit Bright Data MCP and Anthropic Claude.

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) for the full design.

## Tech stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.11 | One stack, async-friendly, fast iteration |
| Web | FastAPI + uvicorn | Auto-docs, async, ~50 lines of glue |
| LLM | Anthropic Claude (Opus 4.7) | Daily driver; mock provider for offline / demo determinism |
| Web data | Bright Data MCP (stdio) | The four MCP actions are the entire premise |
| Validation | Pydantic 2 | Typed schema, free serialization |
| Frontend | Vanilla HTML + CSS + JS | No framework; single page; reads as if a human wrote it |
| Tests | pytest + pytest-asyncio | 70 tests across schema, providers, engine, joins, API |

## Sponsor stack

| Sponsor | How it's used | Track |
|---|---|---|
| **Bright Data** | The four MCP actions. The core idea of "the live web as a database" depends on Bright Data's ability to access protected sites the open web hides. The live provider spawns the actual `npx @brightdata/mcp` subprocess and exchanges JSON-RPC frames — see [`app/providers/web_brightdata.py`](app/providers/web_brightdata.py). | Primary — Web Data Agent Hackathon. |
| **lablab.ai** | Host platform; submission portal. | Hackathon track. |
| **Anthropic** | Claude is the LLM that compiles English → plan and HTML → typed rows. The mock provider keeps demos deterministic; Claude swaps in via env var. | Anthropic credit lane. |
| **ElevenLabs** | The demo video voiceover is generated end-to-end via ElevenLabs (Rachel, `eleven_turbo_v2_5`). The build script reads `secrets/elevenlabs.env`; voice is pinned to `voice_config.json` for brand consistency. | Voice / audio sponsor lane (where lablab fields one). |

Single-sponsor stance documented in [`.planning/rubric-coverage.md`](.planning/rubric-coverage.md).

## What Sextant is **not**

- Not a startup. No login, no billing, no team workspaces.
- Not Perplexity. We return **rows**, not prose.
- Not a scraper builder. The user types one question; the agent does the rest.
- Not auto-purchasing / auto-applying / auto-anything-irreversible on the user's behalf.

## License

MIT.

---

⌖ *built overnight for the Web Data Agent Hackathon — github.com/prathik-anand/sextant*
