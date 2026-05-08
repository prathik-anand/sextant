"""Cross-table JOIN — merge two QueryResults on a shared column."""
from __future__ import annotations

import secrets

from .schema import QueryResult, Row, utcnow_iso


def join(
    left: QueryResult,
    right: QueryResult,
    on: str,
) -> QueryResult:
    """Inner join two QueryResults on the `on` column.

    Receipts from both sides are preserved; the joined row's `receipt_ids`
    contains entries from both originals. Cells from the right side that
    collide with left column names are renamed `right_<column>`.
    """
    if on not in left.columns or on not in right.columns:
        raise ValueError(
            f"Join column '{on}' missing from left ({left.columns}) "
            f"or right ({right.columns})."
        )

    right_index: dict[object, list[Row]] = {}
    for r in right.rows:
        key = r.cells.get(on)
        right_index.setdefault(key, []).append(r)

    columns = list(left.columns)
    for col in right.columns:
        if col == on:
            continue
        new = col if col not in left.columns else f"right_{col}"
        columns.append(new)

    merged_rows: list[Row] = []
    merged_receipts = dict(left.receipts)
    merged_receipts.update(right.receipts)

    for lrow in left.rows:
        key = lrow.cells.get(on)
        for rrow in right_index.get(key, []):
            cells = dict(lrow.cells)
            receipts = dict(lrow.receipt_ids)
            for col in right.columns:
                if col == on:
                    continue
                new = col if col not in left.columns else f"right_{col}"
                cells[new] = rrow.cells.get(col)
                rid = rrow.receipt_ids.get(col)
                if rid:
                    receipts[new] = rid
            merged_rows.append(
                Row(
                    row_id=f"join_{secrets.token_hex(4)}",
                    cells=cells,
                    receipt_ids=receipts,
                )
            )

    return QueryResult(
        query_id=f"join_{secrets.token_hex(6)}",
        query_text=f"JOIN {left.query_id} × {right.query_id} ON {on}",
        columns=columns,
        rows=merged_rows,
        plan=[],
        receipts=merged_receipts,
        duration_ms=0,
        provider_web=left.provider_web,
        provider_llm=left.provider_llm,
        issued_at=utcnow_iso(),
        notes=[
            f"joined left={len(left.rows)} × right={len(right.rows)} "
            f"→ {len(merged_rows)} rows"
        ],
    )
