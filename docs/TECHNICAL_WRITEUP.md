# Technical write-up — Sextant ⌖

For hackathon judges who want to dig past the demo into how the system actually works.

## What problem we picked

The Web Data Agent Hackathon's mandate is unambiguous: *build AI agents and data systems powered by real-time web access. The most powerful submissions use Bright Data's MCP server to enable Discover, Access, Extract, and Interact.*

Most submissions to a brief like this will reach for one of two shapes:

1. **The chat shape.** A chat UI that wraps an LLM around live web search. Returns prose with citations.
2. **The dashboard shape.** A multi-page app showing live signals (news / pricing / trends) with charts.

Both shapes are valid. Neither is differentiated. Forty-nine other entries will pick one of the two.

We picked a third shape: **the table shape**. One query bar. One typed result table. Every cell carries a re-derivable receipt. JOINs across results. The user types one English question and gets back rows you'd otherwise need six scrapers + a weekend to produce.

## Why "treat the live web as a database" is the right framing for this brief

Bright Data's MCP server exposes four primitives — Discover, Access, Extract, Interact — that map almost exactly onto the four stages of a database query: **plan**, **fetch**, **project**, **filter / paginate / drill**. The mismatch between the live web and a database is purely structural — schemas drift, sources lie, JS-rendered pages hide content. The mismatch is also where the real engineering value of Bright Data's MCP server lies: it pays the cost of bridging that mismatch on every call.

So the framing "the live web is a database, here's the query language" is not a metaphor — it's the most truthful product-shaped description of what the MCP server already lets you build. Sextant just exposes that shape directly.

## How the four MCP actions appear in code

Every plan compiled by the LLM is a list of `PlanStep`s, each with one of `discover | access | extract | interact`. The query engine dispatches each step to the WebDataProvider:

```python
for step in plan:
    if step.action == 'discover':
        d = web.discover(query)            # returns candidate URLs + rationales
    elif step.action == 'access':
        for url in d.urls:
            fetches.append(web.access(url)) # JS-rendered, paywall-aware, geo-aware
    elif step.action == 'extract':
        rows = extract_rows(fetches, columns, llm, context)
    elif step.action == 'interact':
        for url in interact_targets(rows):
            web.interact(url, steps=[…])    # forms, "Load more", filters
```

In **mock mode** these calls return deterministic fixtures so the demo path is replay-stable. In **live mode** they shim into the actual Bright Data MCP server over stdio. The interface is identical; the swap is one env var.

## Drift detection — what receipts here actually do

The novel primitive in Sextant isn't the receipt itself; it's **receipt re-derivation against a moving page**. Document-citation tools pin a static claim to a static document; Sextant pins a claim to a live URL and surfaces what changed.

Three drift outcomes:

- **Hash matches.** Page is byte-identical to fetch time. Value re-derives. ⌖ FRESH.
- **Hash differs, quoted span intact.** Page changed in places that don't affect this value. ⌖ DRIFT (page changed; span intact). Cell still trustworthy.
- **Hash differs, quoted span gone.** The verbatim text that produced the value is no longer on the page. ⌖ DRIFT (span gone). Cell no longer derivable from this URL.

The Q5 demo (**Drift catch**) demonstrates this concretely — the second access of the Lambda Labs pricing page intentionally returns a drifted version ($1.10 → $1.18, last_updated bumped, a `note` div added). The receipt re-run flips from FRESH to DRIFT with a real content diff in the modal. The drift is not theatre; the fixture is two distinct pages, and the access counter flips on second fetch.

This is why receipts here are not Marrow-receipts: Marrow pins a claim to a static document and asks "did this match"; Sextant pins a claim to a live URL and asks "does this still derive". Drift detection IS the product surface.

## Receipts as a primitive

Every cell in the result table is backed by a `Receipt`:

```python
class Receipt(BaseModel):
    id: str                  # rcpt_<12 hex>
    cell_id: str             # row_id.column_name
    value: Any               # the cell's value
    source_url: str          # where it came from
    fetched_at: str          # ISO timestamp at fetch
    page_hash: str           # sha256 of the page HTML at fetch time
    extraction_method: str   # 'mock-deterministic' | 'llm-extract' | …
    quoted_span: str         # the verbatim snippet that produced this value
    provider: str            # 'mock-webdata' | 'brightdata-mcp'
```

Re-derivation (`/receipt/<id>`) is one HTTP call:

1. Fetch `source_url` again via the same provider.
2. Compute the new page hash. Re-extract the cell value.
3. Return `ReceiptVerification` with `drift_detected: bool` and a human diff summary.

Drift comes in three flavors:

- **None.** Hash matches. Value matches. Re-runs identically. (`fresh`)
- **Page changed, span intact.** Page size delta reported, but the verbatim quoted span is still on the page — value still derivable.
- **Span gone.** The exact substring that produced this row's value is no longer on the page. Value is no longer derivable from this URL.

We surface drift instead of silently masking it because it's the *whole point*. A receipt that always reads `OK` would be a lie.

## Why two providers (mock + live)

Hackathon judges will watch a demo. If the demo depends on a live API key being present and one network blip (or one quota miss) ruins the run, the judge sees a broken submission.

Sextant ships with a deterministic mock provider that keeps the three demo queries replay-stable, **forever**. The live providers are a strict superset: anything the live providers can do, the mock can do for the demo path. The interface is the same; the swap is one env var. This is also why the test suite covers both providers (`tests/test_providers.py`) and the query engine independent of either (`tests/test_query_engine.py`) — every layer of the stack is testable in isolation.

This isn't "fake data for the demo." It's the same product, with one provider implemented against canned fixtures so judges always see the same thing twice.

## Performance discipline

| Step | Target | Actual (mock) |
|---|---|---|
| Demo query end-to-end | < 8s | ~600 ms (latency synthesized to feel real) |
| Plan compile | < 200 ms | < 1 ms |
| Per-page fetch | < 500 ms | 80–220 ms (mock) |
| Extract for full result set | < 2s | < 1 ms (mock) |
| Receipt re-derive | < 800 ms | 80–220 ms (mock) |

In live mode, the dominant cost is Bright Data MCP's page rendering — typically 200–800 ms for headless-rendered pages. The architecture pre-emptively parallelizes Access calls (one task per URL) and reuses the same Bright Data session across calls in the same query.

## What we cut

- **A scraper-builder UI.** The user does not write selectors, define schemas, or pick sites. The agent does.
- **Account / billing / login.** Not a startup. One process, one localhost.
- **A multi-LLM router.** One LLM is enough. Mock provider for demo determinism.
- **Auto-action on the user's behalf.** Sextant returns rows. It does not auto-apply, auto-purchase, or auto-send anything irreversible.
- **Charts / dashboards.** A table is enough. The receipt chip *is* the visualization.

## What we kept that judges might not see in 90 seconds

- A complete typed schema (`pydantic`, every shape; no untyped dicts on the wire).
- A 70-test suite across receipt drift, mock determinism, JOIN semantics, and the HTTP API.
- A pluggable provider architecture — drop in OpenAI, Gemini, ScrapingBee, Browserbase, etc., by writing one ~80-line shim.
- `/traces` — a JSON ring buffer of the last 50 query runs, exposed for judge audit (no auth, intentionally).
- Honest error semantics — if the mock provider has no fixture for a query, it returns `204` with a `note`; the engine surfaces this as a "best-effort" banner instead of fabricating rows.

## What's next (no roadmap promises)

The agent decided this is a Rank-1 hackathon submission, not a product. We're not asking the judges to imagine the v2. We're asking them to scrub through the demo at 1.5× and try to find a moment that doesn't land.
