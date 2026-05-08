"""Schema model construction + serialization."""
from __future__ import annotations

from app.schema import (
    JoinSpec,
    PlanStep,
    QueryResult,
    Receipt,
    ReceiptVerification,
    Row,
    Trace,
    utcnow_iso,
)


def test_planstep_defaults() -> None:
    s = PlanStep(action="discover", target="x", rationale="y")
    assert s.status == "pending"
    assert s.duration_ms == 0


def test_receipt_short_includes_url_and_time() -> None:
    r = Receipt(
        id="rcpt_abcdef123456",
        cell_id="r1.col",
        value=42,
        source_url="https://x.com/a",
        page_hash="sha256:deadbeef",
        extraction_method="mock",
        quoted_span="42",
        provider="mock",
    )
    s = r.short()
    assert "rcpt_abcdef" in s
    assert "https://x.com/a" in s


def test_row_serializes_cells_and_receipt_ids() -> None:
    row = Row(
        row_id="row_abc",
        cells={"a": 1, "b": "hi"},
        receipt_ids={"a": "rcpt_1", "b": "rcpt_2"},
    )
    d = row.model_dump()
    assert d["cells"] == {"a": 1, "b": "hi"}
    assert d["receipt_ids"]["a"] == "rcpt_1"


def test_query_result_minimal_construction() -> None:
    qr = QueryResult(
        query_id="q_1",
        query_text="hello",
        columns=["a"],
        rows=[],
        plan=[],
        receipts={},
        duration_ms=10,
        provider_web="mock-webdata",
        provider_llm="mock-llm",
    )
    assert qr.query_id == "q_1"
    assert qr.notes == []


def test_join_spec_has_required_fields() -> None:
    j = JoinSpec(left_query_id="L", right_query_id="R", on="x")
    assert j.on == "x"


def test_receipt_verification_drift_field() -> None:
    v = ReceiptVerification(
        receipt_id="rcpt_1",
        original_value=1,
        current_value=2,
        drift_detected=True,
        page_hash_original="sha256:a",
        page_hash_current="sha256:b",
        diff_summary="changed",
    )
    assert v.drift_detected is True


def test_trace_serializes() -> None:
    t = Trace(
        query_id="q1",
        query_text="hi",
        duration_ms=5,
        plan=[],
        rows_returned=3,
        provider_web="mock",
        provider_llm="mock",
        issued_at=utcnow_iso(),
    )
    d = t.model_dump()
    assert d["rows_returned"] == 3
