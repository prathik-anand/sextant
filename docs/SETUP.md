# Setup

## Prerequisites

- Python 3.11 or newer
- A POSIX shell or PowerShell (the project is OS-agnostic)
- (Optional) Bright Data account + API key
- (Optional) Anthropic Claude API key

Without keys, Sextant runs entirely in mock mode. The demo path is byte-identical between mock and live providers.

## Install

```bash
git clone https://github.com/prathik-anand/sextant
cd sextant
pip install -e ".[dev]"
```

## Configure (optional)

```bash
cp .env.example .env
```

Edit `.env`:

```env
ANTHROPIC_API_KEY=sk-ant-…
BRIGHTDATA_API_KEY=brd_…
SEXTANT_PROVIDER_MODE=auto   # live | mock | auto (default: auto)
```

`auto` picks live where each key is present, mock otherwise. This is the recommended setup — the demo path stays demoable even if one key goes missing.

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

Open `http://localhost:8000`.

## Try a demo query

Click any of:

- **Demo · Hiring sweep** — YC W26 backend hiring + founder Twitter handles
- **Demo · OSS triage** — GitHub trending + maintainer blog posts
- **Demo · GPU pricing** — A100 hourly rates across providers, sorted

Watch the four MCP-action pills (Discover · Access · Extract · Interact) light up in sequence. Click any `⌖` chip to inspect a receipt. Click **Re-run receipt** to verify the value re-derives identically (or surfaces drift).

## Run the test suite

```bash
pytest -q
```

70 tests across schema, receipts, providers, query engine, joins, and the HTTP API.

## Live mode notes

- The Bright Data MCP server starts on demand; first call may be slower (~1–2s warm-up).
- The mock provider's latencies are randomized (80–220 ms per action) to feel realistic; pass `latency_ms_min=0` to disable for tests.
- The live LLM may produce plans that differ from the mock templates. The mock is the rehearsed-demo guarantee; the live path generalizes.
