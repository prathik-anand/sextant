"""Sextant FastAPI app — routes: /, /query, /receipt/<id>, /join, /traces, /demo/<n>, /health."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __codename__, __glyph__, __version__
from .joins import join as do_join
from .providers.factory import make_llm, make_web
from .query_engine import run_query
from .receipt import ReceiptStore, verify
from .schema import JoinSpec, QueryResult
from .traces import TraceBuffer


UI_DIR = Path(__file__).resolve().parent / "ui"


app = FastAPI(
    title=f"{__codename__} {__glyph__}",
    version=__version__,
    description="Treat any website as a table. Query the live web like a database.",
)


# Per-process singletons. The provider factory is called once at startup;
# both the LLM and Web providers carry no per-user state, so reuse is safe.
_LLM = make_llm()
_WEB = make_web()
_RESULTS: dict[str, QueryResult] = {}
_RECEIPTS = ReceiptStore()
_TRACES = TraceBuffer(capacity=50)


class QueryRequest(BaseModel):
    query: str


class JoinRequest(BaseModel):
    left_query_id: str
    right_query_id: str
    on: str


@app.get("/", response_class=HTMLResponse)
def index() -> HTMLResponse:
    html = (UI_DIR / "index.html").read_text(encoding="utf-8")
    return HTMLResponse(html)


OG_SVG = (
    Path(__file__).resolve().parent.parent / "docs" / "og.svg"
)


@app.get("/static/og-thumbnail")
def og_thumbnail() -> Response:
    if not OG_SVG.exists():
        raise HTTPException(status_code=404, detail="og asset missing")
    return Response(content=OG_SVG.read_text(encoding="utf-8"), media_type="image/svg+xml")


# Static assets live under /static (style.css, app.js).
app.mount("/static", StaticFiles(directory=UI_DIR), name="static")


@app.get("/health")
def health() -> dict[str, Any]:
    return {
        "ok": True,
        "version": __version__,
        "codename": __codename__,
        "provider_llm": _LLM.name,
        "provider_web": _WEB.name,
        "results_cached": len(_RESULTS),
        "receipts_stored": len(_RECEIPTS),
        "traces": len(_TRACES),
    }


@app.post("/query")
def query(req: QueryRequest) -> JSONResponse:
    result = run_query(req.query, llm=_LLM, web=_WEB)
    _RESULTS[result.query_id] = result
    _RECEIPTS.add_many(list(result.receipts.values()))
    _TRACES.record(result)
    return JSONResponse(result.model_dump())


def _query_for_receipt(receipt_id: str) -> str | None:
    """Find the query that produced a given receipt by walking results."""
    for q_result in _RESULTS.values():
        if receipt_id in q_result.receipts:
            return q_result.query_text
    return None


@app.get("/receipt/{receipt_id}")
def receipt(receipt_id: str) -> JSONResponse:
    r = _RECEIPTS.get(receipt_id)
    if r is None:
        raise HTTPException(status_code=404, detail="receipt not found")

    # Tell the mock provider which fixture to re-fetch from. Safe no-op for
    # the live provider.
    if hasattr(_WEB, "set_query"):
        q = _query_for_receipt(receipt_id)
        if q is not None:
            _WEB.set_query(q)

    fr = _WEB.access(r.source_url)
    col = r.cell_id.rsplit(".", 1)[-1]
    current_value = r.value
    for row in fr.pre_extracted_rows or []:
        # Match by row identity if possible (cell_id starts with row_id),
        # otherwise fall back to first row that has this column.
        row_id_prefix = r.cell_id.rsplit(".", 1)[0]
        if row.get("__row_id__") and row["__row_id__"] == row_id_prefix:
            if col in row:
                current_value = row[col]
                break
        elif col in row:
            current_value = row[col]
            break

    verification = verify(
        r,
        current_html=fr.html,
        current_extracted_value=current_value,
        original_html=r.quoted_span,
    )
    return JSONResponse(verification.model_dump())


@app.post("/join")
def join_endpoint(req: JoinRequest) -> JSONResponse:
    left = _RESULTS.get(req.left_query_id)
    right = _RESULTS.get(req.right_query_id)
    if left is None or right is None:
        raise HTTPException(status_code=404, detail="query result not found")
    joined = do_join(left, right, on=req.on)
    _RESULTS[joined.query_id] = joined
    return JSONResponse(joined.model_dump())


@app.post("/demo/{n}")
def demo(n: int) -> JSONResponse:
    """Pre-rehearsed demo queries — call /query under the hood with a fixed text."""
    queries = {
        1: "Active YC W26 companies hiring backend engineers in the last 7 days, with founder Twitter handle.",
        2: "Top GitHub repos trending today, with last commit message and maintainer's most recent blog post.",
        3: "GPU cloud providers ranked by cheapest A100 hourly price (us-east, USD), verified less than an hour ago.",
        4: "Recent funding rounds (last 30 days) for active YC W26 companies, with round size and lead investor.",
        5: "Lambda Labs A100 (40GB SXM) hourly price right now (us-east) — drift catch.",
    }
    if n not in queries:
        raise HTTPException(status_code=404, detail="unknown demo")
    return query(QueryRequest(query=queries[n]))


@app.get("/traces")
def traces() -> JSONResponse:
    return JSONResponse([t.model_dump() for t in _TRACES.recent(50)])


@app.get("/demo/sample-receipt")
def sample_receipt() -> JSONResponse:
    """Return a sample receipt for the README/docs demo without running a query."""
    return JSONResponse(
        {
            "id": "rcpt_a1b2c3d4e5f6",
            "cell_id": "row_demo.founder_handle",
            "value": "@mirasuresh",
            "source_url": "https://www.ycombinator.com/companies/aequora/jobs",
            "fetched_at": "2026-05-08T20:14:33Z",
            "page_hash": "sha256:b7c2e1...",
            "extraction_method": "mock-deterministic",
            "quoted_span": "Founder: Mira Suresh. @mirasuresh",
            "provider": "mock-webdata",
        }
    )
