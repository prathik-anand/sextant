"""Extractor — combines provider FetchResults into typed rows."""
from __future__ import annotations

from app.extractor import extract_rows
from app.providers.llm_mock import MockLLM
from app.providers.web_base import FetchResult


def test_extract_returns_rows_from_pre_extracted() -> None:
    fr = FetchResult(
        url="https://x/foo",
        html="<html>...</html>",
        pre_extracted_rows=[
            {
                "company": "Aequora",
                "role": "swe",
                "__quoted_spans__": {"company": "Aequora", "role": "swe"},
            }
        ],
    )
    rows = extract_rows(
        fetches=[fr],
        columns=["company", "role"],
        llm=MockLLM(),
        context="hiring sweep",
    )
    assert len(rows) == 1
    assert rows[0]["company"] == "Aequora"
    assert rows[0]["__source_url__"] == "https://x/foo"


def test_extract_skips_empty_html_no_pre_rows() -> None:
    fr = FetchResult(url="https://x/empty", html="")
    rows = extract_rows(
        fetches=[fr], columns=["a"], llm=MockLLM(), context=""
    )
    assert rows == []


def test_extract_combines_multiple_fetches() -> None:
    fr1 = FetchResult(
        url="https://x/a",
        html="x",
        pre_extracted_rows=[
            {"k": 1, "__quoted_spans__": {"k": "1"}},
            {"k": 2, "__quoted_spans__": {"k": "2"}},
        ],
    )
    fr2 = FetchResult(
        url="https://x/b",
        html="y",
        pre_extracted_rows=[{"k": 3, "__quoted_spans__": {"k": "3"}}],
    )
    rows = extract_rows(
        fetches=[fr1, fr2], columns=["k"], llm=MockLLM(), context=""
    )
    assert sorted(r["k"] for r in rows) == [1, 2, 3]


def test_extract_only_picks_requested_columns() -> None:
    fr = FetchResult(
        url="https://x/c",
        html="z",
        pre_extracted_rows=[
            {
                "a": "x",
                "b": "y",
                "c": "z",
                "__quoted_spans__": {"a": "x", "b": "y", "c": "z"},
            }
        ],
    )
    rows = extract_rows(
        fetches=[fr], columns=["a", "c"], llm=MockLLM(), context=""
    )
    assert "b" not in rows[0]
    assert rows[0]["a"] == "x"
    assert rows[0]["c"] == "z"


def test_extract_carries_quoted_spans_through() -> None:
    fr = FetchResult(
        url="https://x/d",
        html="<p>Hello</p>",
        pre_extracted_rows=[
            {"greeting": "Hello", "__quoted_spans__": {"greeting": "Hello"}}
        ],
    )
    rows = extract_rows(
        fetches=[fr], columns=["greeting"], llm=MockLLM(), context=""
    )
    assert rows[0]["__quoted_spans__"] == {"greeting": "Hello"}
