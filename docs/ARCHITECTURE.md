# Architecture

Sextant is a query planner that targets Bright Data's MCP server, plus a deterministic mock provider that mirrors it byte-for-byte.

## Module map

```
app/
├── main.py                # FastAPI app + routes
├── query_engine.py        # parse → plan → fan-out → extract → return
├── extractor.py           # FetchResult → typed rows
├── joins.py               # cross-result-set inner join
├── receipt.py             # receipt creation + re-derivation
├── traces.py              # ring buffer of recent runs
├── schema.py              # pydantic models (Row, Receipt, QueryResult, …)
├── providers/
│   ├── llm_base.py        # LLMProvider protocol
│   ├── llm_mock.py        # deterministic mock LLM
│   ├── llm_anthropic.py   # live Claude provider
│   ├── web_base.py        # WebDataProvider protocol
│   ├── web_mock.py        # deterministic mock with fixtures
│   ├── web_brightdata.py  # live Bright Data MCP shim
│   └── factory.py         # picks live vs mock from env
├── fixtures/
│   ├── q1_hiring.json
│   ├── q2_oss.json
│   └── q3_pricing.json
└── ui/
    ├── index.html
    ├── style.css
    └── app.js
```

## The query lifecycle

```
user types query
       │
       ▼
LLMProvider.parse_query(query)  →  (columns, plan: list[PlanStep], notes)
       │
       ▼
for step in plan:
    if step.action == 'discover':  WebDataProvider.discover(query)
    if step.action == 'access':    WebDataProvider.access(url) for each
    if step.action == 'extract':   extract_rows(fetches, columns, llm)
    if step.action == 'interact':  WebDataProvider.interact(url, steps)
       │
       ▼
for raw_row in extracted:
    for col in columns:
        receipt = make_receipt(value, source_url, page_hash, quoted_span, …)
       │
       ▼
QueryResult(query_id, columns, rows[Row], plan, receipts, duration_ms, …)
       │
       ▼
serialize → frontend → animate MCP panel → render table → enable receipts
```

## The provider contract

Both providers implement two protocols:

```python
class LLMProvider(Protocol):
    name: str
    def parse_query(query) -> (columns, plan, notes): ...
    def extract_rows(*, page_url, page_html, columns, context) -> rows: ...
    def suggest_join_column(left_cols, right_cols) -> str | None: ...

class WebDataProvider(Protocol):
    name: str
    def discover(query, hint) -> DiscoverResult: ...
    def access(url) -> FetchResult: ...
    def interact(url, steps) -> FetchResult: ...
    def extract_hint(result, columns) -> rows: ...
```

The mock providers exist so the demo path is fully self-contained and deterministic — same input produces the same output. The live providers wire to Anthropic's SDK and Bright Data's MCP server stdio interface.

Provider selection is environment-driven:

| `SEXTANT_PROVIDER_MODE` | `BRIGHTDATA_API_KEY` | `ANTHROPIC_API_KEY` | result |
|---|---|---|---|
| `mock` | any | any | both mock |
| `live` | required | required | both live (errors loudly if missing) |
| `auto` (default) | present → live | present → live | each chosen independently |

## The receipt

A receipt is a verifiable claim: *"this cell value was derived from this URL at this time, where the page hashed to this digest, and the verbatim quoted span was this string."*

Receipt re-derivation is a one-method operation (`receipt.verify`) that:

1. Re-fetches the source URL via the same provider.
2. Re-hashes the page HTML.
3. Re-extracts the value (mock: pre-extracted lookup; live: LLM extract).
4. Returns a `ReceiptVerification` with `drift_detected: bool` and a human diff summary.

This is the **trust layer** that distinguishes Sextant from "another scraper." The lens — that an answer is a verb you can re-run, not a noun you store — was developed in our prior project Marrow (TechEx — Transforming Enterprise Through AI, May 2026), and is generalized here from enterprise data to the open web.

## The /traces endpoint

`/traces` returns a ring buffer of the last 50 query results (capped). Each entry is a flat record of:

```
{
  "query_id": "q_…",
  "query_text": "…",
  "duration_ms": 1840,
  "plan": [{action, target, rationale, status, duration_ms}, …],
  "rows_returned": 5,
  "provider_web": "mock-webdata" | "brightdata-mcp",
  "provider_llm": "mock-llm" | "anthropic-claude",
  "issued_at": "2026-05-08T20:14:33Z",
  "notes": ["matched template: hiring-sweep"]
}
```

This is the auditor's view: a judge can watch an agent answer a question and then open `/traces` to see exactly which sites were hit, in what order, with what latencies.

## The JOIN

Joins are inner joins on a shared column. When two `QueryResult`s share a column, `/join` returns a third `QueryResult` whose rows merge cells from both sides. Receipt IDs are preserved on each cell — a joined cell still carries its original receipt.

Collision rule: if both sides have a column called `score`, the right's becomes `right_score`. This keeps the row dict total-function — every column maps to one cell.
