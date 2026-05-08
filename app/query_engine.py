"""Query engine — parse → plan → fan-out → extract → return.

Public entry point: `run_query(query, llm, web)` returns a QueryResult.

The engine is deterministic in mock mode: same input → same output (modulo
durations and receipt IDs). Live mode delegates planning + extraction to
the LLM and the Bright Data MCP server.
"""
from __future__ import annotations

import secrets
import time
from typing import Any

from .extractor import extract_rows
from .receipt import make_receipt
from .schema import PlanStep, QueryResult, Receipt, Row


def _new_query_id() -> str:
    return "q_" + secrets.token_hex(6)


def _new_row_id() -> str:
    return "row_" + secrets.token_hex(4)


def _interact_urls(extracted: list[dict[str, Any]]) -> list[str]:
    urls = []
    for row in extracted:
        for v in row.values():
            if isinstance(v, str) and v.startswith(("https://twitter.com/", "https://github.com/")):
                urls.append(v)
    return urls[:6]


def _execute_step(
    step: PlanStep,
    *,
    query: str,
    columns: list[str],
    parse_notes: str,
    fetches: list[Any],
    extracted: list[dict[str, Any]],
    llm: Any,
    web: Any,
) -> None:
    """Mutates `fetches` and `extracted` based on the step's action."""
    t0 = time.monotonic()
    step.status = "running"

    if step.action == "discover":
        d = web.discover(query)
        head = ", ".join(d.urls[:3])
        if head:
            step.target = (step.target + " · " + head)[:300]

    elif step.action == "access":
        d = web.discover(query)
        for url in d.urls:
            fetches.append(web.access(url))

    elif step.action == "extract":
        rows = extract_rows(
            fetches=fetches, columns=columns, llm=llm, context=parse_notes
        )
        for row in rows:
            row["__row_id__"] = _new_row_id()
        extracted.extend(rows)

    elif step.action == "interact":
        for url in _interact_urls(extracted):
            web.interact(url, steps=[{"op": "noop"}])

    step.duration_ms = int((time.monotonic() - t0) * 1000)
    step.status = "ok"


def run_query(
    query: str,
    *,
    llm: Any,
    web: Any,
) -> QueryResult:
    started = time.monotonic()
    qid = _new_query_id()

    if hasattr(web, "set_query"):
        web.set_query(query)

    columns, plan, parse_notes = llm.parse_query(query)

    fetches: list[Any] = []
    extracted: list[dict[str, Any]] = []

    for step in plan:
        _execute_step(
            step,
            query=query,
            columns=columns,
            parse_notes=parse_notes,
            fetches=fetches,
            extracted=extracted,
            llm=llm,
            web=web,
        )

    final_rows: list[Row] = []
    receipts: dict[str, Receipt] = {}

    for raw in extracted:
        cells = {col: raw.get(col) for col in columns}
        rid = raw.get("__row_id__") or _new_row_id()
        receipt_ids: dict[str, str] = {}
        for col in columns:
            span = raw.get("__quoted_spans__", {}).get(col, "")
            method = (
                "mock-deterministic"
                if str(web.name).startswith("mock")
                else "llm-extract"
            )
            r = make_receipt(
                cell_id=f"{rid}.{col}",
                value=cells[col],
                source_url=raw.get("__source_url__", ""),
                page_html=raw.get("__source_html__", ""),
                quoted_span=span,
                extraction_method=method,
                provider=web.name,
            )
            receipts[r.id] = r
            receipt_ids[col] = r.id
        final_rows.append(Row(row_id=rid, cells=cells, receipt_ids=receipt_ids))

    duration_ms = int((time.monotonic() - started) * 1000)

    notes = [parse_notes]
    if not final_rows:
        notes.append(
            "No rows. Either the query is unrehearsed in mock mode, or the "
            "live provider returned no extractable rows."
        )

    return QueryResult(
        query_id=qid,
        query_text=query,
        columns=columns,
        rows=final_rows,
        plan=plan,
        receipts=receipts,
        duration_ms=duration_ms,
        provider_web=web.name,
        provider_llm=llm.name,
        notes=notes,
    )
