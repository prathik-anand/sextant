"""Traces — ring buffer of recent query results."""
from __future__ import annotations

from app.providers.llm_mock import MockLLM
from app.providers.web_mock import MockWebData
from app.query_engine import run_query
from app.traces import TraceBuffer


def _run(query: str) -> object:
    return run_query(
        query, llm=MockLLM(), web=MockWebData(latency_ms_min=0, latency_ms_max=1)
    )


def test_record_and_recent_fifo_newest_first() -> None:
    buf = TraceBuffer(capacity=10)
    r1 = _run("yc w26 companies hiring")
    r2 = _run("github trending today")
    buf.record(r1)
    buf.record(r2)
    recent = buf.recent()
    assert len(recent) == 2
    assert recent[0].query_id == r2.query_id  # newest first
    assert recent[1].query_id == r1.query_id


def test_capacity_caps_buffer() -> None:
    buf = TraceBuffer(capacity=3)
    for i in range(5):
        buf.record(_run("yc w26 companies hiring"))
    assert len(buf) == 3


def test_trace_has_rows_returned_count() -> None:
    buf = TraceBuffer(capacity=10)
    r = _run("yc w26 companies hiring")
    buf.record(r)
    t = buf.recent()[0]
    assert t.rows_returned == 5
