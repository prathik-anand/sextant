"""Schema extractor — turns FetchResults into typed rows.

Two paths:
  1. The mock WebData provider returns pre-extracted rows in
     `FetchResult.pre_extracted_rows`. Use them directly (deterministic).
  2. The live provider returns HTML only. The LLM extracts rows from HTML.

Either way, the output is the same: a list of dicts with keys = columns,
plus a `__quoted_spans__` dict mapping each column to the verbatim quote
that produced its value (used for receipts).
"""
from __future__ import annotations

from typing import Any

from .providers.web_base import FetchResult


def extract_rows(
    *,
    fetches: list[FetchResult],
    columns: list[str],
    llm: Any,
    context: str = "",
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for fr in fetches:
        if fr.pre_extracted_rows:
            for row in fr.pre_extracted_rows:
                cleaned = {col: row.get(col) for col in columns}
                cleaned["__quoted_spans__"] = row.get("__quoted_spans__", {})
                cleaned["__source_url__"] = fr.url
                cleaned["__source_html__"] = fr.html
                rows.append(cleaned)
            continue
        # Live path: ask the LLM to extract.
        if not fr.html:
            continue
        for row in llm.extract_rows(
            page_url=fr.url,
            page_html=fr.html,
            columns=columns,
            context=context,
        ):
            cleaned = {col: row.get(col) for col in columns}
            spans = {
                col: row.get("__quoted_span__", "")
                for col in columns
            }
            cleaned["__quoted_spans__"] = spans
            cleaned["__source_url__"] = fr.url
            cleaned["__source_html__"] = fr.html
            rows.append(cleaned)
    return rows
