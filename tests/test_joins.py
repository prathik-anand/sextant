"""Cross-table JOIN — inner join semantics on shared columns."""
from __future__ import annotations

import pytest

from app.joins import join
from app.schema import QueryResult, Row


def make_qr(qid: str, columns: list[str], rows: list[dict]) -> QueryResult:
    return QueryResult(
        query_id=qid,
        query_text=qid,
        columns=columns,
        rows=[
            Row(
                row_id=f"{qid}_r{i}",
                cells=row,
                receipt_ids={c: f"{qid}_r{i}_{c}" for c in columns},
            )
            for i, row in enumerate(rows)
        ],
        plan=[],
        receipts={},
        duration_ms=0,
        provider_web="mock-webdata",
        provider_llm="mock-llm",
    )


def test_simple_inner_join() -> None:
    left = make_qr(
        "L",
        ["company", "role"],
        [
            {"company": "Aequora", "role": "swe"},
            {"company": "Lattic", "role": "data"},
        ],
    )
    right = make_qr(
        "R",
        ["company", "stage"],
        [
            {"company": "Aequora", "stage": "Seed"},
            {"company": "Lattic", "stage": "A"},
            {"company": "Other", "stage": "C"},
        ],
    )
    joined = join(left, right, on="company")
    assert len(joined.rows) == 2
    assert "stage" in joined.columns
    cells = {r.cells["company"]: r.cells["stage"] for r in joined.rows}
    assert cells == {"Aequora": "Seed", "Lattic": "A"}


def test_join_renames_collisions_with_right_prefix() -> None:
    left = make_qr(
        "L",
        ["company", "score"],
        [{"company": "A", "score": 1}],
    )
    right = make_qr(
        "R",
        ["company", "score"],
        [{"company": "A", "score": 99}],
    )
    joined = join(left, right, on="company")
    assert "right_score" in joined.columns
    row = joined.rows[0]
    assert row.cells["score"] == 1
    assert row.cells["right_score"] == 99


def test_join_returns_no_rows_when_no_matches() -> None:
    left = make_qr("L", ["k", "v"], [{"k": "a", "v": 1}])
    right = make_qr("R", ["k", "x"], [{"k": "z", "x": 9}])
    joined = join(left, right, on="k")
    assert joined.rows == []


def test_join_one_to_many() -> None:
    left = make_qr("L", ["k"], [{"k": "x"}])
    right = make_qr(
        "R",
        ["k", "v"],
        [{"k": "x", "v": 1}, {"k": "x", "v": 2}, {"k": "x", "v": 3}],
    )
    joined = join(left, right, on="k")
    assert len(joined.rows) == 3
    assert sorted(r.cells["v"] for r in joined.rows) == [1, 2, 3]


def test_join_raises_when_column_missing() -> None:
    left = make_qr("L", ["a"], [{"a": 1}])
    right = make_qr("R", ["b"], [{"b": 1}])
    with pytest.raises(ValueError):
        join(left, right, on="company")


def test_join_preserves_left_receipts() -> None:
    left = make_qr("L", ["k", "v"], [{"k": "x", "v": 1}])
    right = make_qr("R", ["k", "w"], [{"k": "x", "w": 9}])
    joined = join(left, right, on="k")
    row = joined.rows[0]
    assert row.receipt_ids["v"] == "L_r0_v"
    assert row.receipt_ids["w"] == "R_r0_w"


def test_join_preserves_provider_names() -> None:
    left = make_qr("L", ["k"], [{"k": "x"}])
    right = make_qr("R", ["k"], [{"k": "x"}])
    joined = join(left, right, on="k")
    assert joined.provider_web == "mock-webdata"
    assert joined.provider_llm == "mock-llm"


def test_join_query_text_describes_the_operation() -> None:
    left = make_qr("L", ["k"], [{"k": "x"}])
    right = make_qr("R", ["k"], [{"k": "x"}])
    joined = join(left, right, on="k")
    assert "JOIN" in joined.query_text
    assert "L" in joined.query_text
    assert "R" in joined.query_text
    assert "ON k" in joined.query_text
