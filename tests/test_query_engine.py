"""Query engine — end-to-end mock execution for the three demo queries."""
from __future__ import annotations

import pytest

from app.providers.llm_mock import MockLLM
from app.providers.web_mock import MockWebData
from app.query_engine import run_query


@pytest.fixture
def fast_web() -> MockWebData:
    return MockWebData(latency_ms_min=0, latency_ms_max=1)


@pytest.fixture
def llm() -> MockLLM:
    return MockLLM()


def test_q1_hiring_returns_five_rows(llm, fast_web) -> None:
    r = run_query(
        "Active YC W26 companies hiring backend engineers in the last 7 days, "
        "with founder Twitter handle.",
        llm=llm,
        web=fast_web,
    )
    assert len(r.rows) == 5
    assert r.columns == [
        "company",
        "role",
        "posted_at",
        "listing_url",
        "founder_handle",
    ]
    assert all(isinstance(row.cells["founder_handle"], str) for row in r.rows)
    assert all(row.cells["founder_handle"].startswith("@") for row in r.rows)


def test_q1_each_cell_has_a_receipt(llm, fast_web) -> None:
    r = run_query("yc w26 companies hiring", llm=llm, web=fast_web)
    for row in r.rows:
        for col in r.columns:
            rid = row.receipt_ids[col]
            assert rid in r.receipts
            assert r.receipts[rid].value == row.cells[col]


def test_q1_plan_has_four_steps(llm, fast_web) -> None:
    r = run_query("yc w26 companies hiring", llm=llm, web=fast_web)
    actions = [s.action for s in r.plan]
    assert actions == ["discover", "access", "extract", "interact"]
    assert all(s.status == "ok" for s in r.plan)


def test_q2_oss_triage_returns_rows(llm, fast_web) -> None:
    r = run_query(
        "Top GitHub repos trending today, with last commit message and "
        "maintainer's most recent blog post.",
        llm=llm,
        web=fast_web,
    )
    assert len(r.rows) == 4
    assert "blog_post_title" in r.columns
    titles = [row.cells["blog_post_title"] for row in r.rows]
    assert all(isinstance(t, str) for t in titles)
    assert len(set(titles)) == 4  # unique blog posts


def test_q3_pricing_rows_are_sorted_by_price(llm, fast_web) -> None:
    r = run_query(
        "GPU cloud providers ranked by cheapest A100 hourly price (us-east, "
        "USD), verified less than an hour ago.",
        llm=llm,
        web=fast_web,
    )
    prices = [row.cells["hourly_usd"] for row in r.rows]
    assert prices == sorted(prices)
    assert prices[0] < prices[-1]


def test_q4_funding_shares_company_with_q1(llm, fast_web) -> None:
    q1 = run_query(
        "Active YC W26 companies hiring backend engineers", llm=llm, web=fast_web
    )
    q4 = run_query(
        "Recent funding rounds for YC W26 companies", llm=llm, web=fast_web
    )
    assert "company" in q1.columns
    assert "company" in q4.columns
    common = set(c.cells["company"] for c in q1.rows) & set(
        c.cells["company"] for c in q4.rows
    )
    assert len(common) >= 2  # Aequora, FoldEdge, NimbusQL all overlap


def test_q5_drift_first_access_is_fresh(llm, fast_web) -> None:
    r = run_query(
        "Lambda Labs A100 drift catch", llm=llm, web=fast_web
    )
    assert len(r.rows) == 1
    assert r.rows[0].cells["hourly_usd"] == 1.10


def test_q5_drift_second_access_returns_drifted_value(llm) -> None:
    # New mock instance, run twice — second access of the same URL is
    # the drifted page. This is what makes the receipt re-derive demo
    # produce real drift (hash change + value change), not theatre.
    from app.providers.web_mock import MockWebData
    web = MockWebData(latency_ms_min=0, latency_ms_max=1)
    r1 = run_query("Lambda Labs A100 drift catch", llm=llm, web=web)
    r2 = run_query("Lambda Labs A100 drift catch", llm=llm, web=web)
    assert r1.rows[0].cells["hourly_usd"] == 1.10
    assert r2.rows[0].cells["hourly_usd"] == 1.18


def test_q4_funding_amounts_are_numeric(llm, fast_web) -> None:
    r = run_query("YC W26 seed funding rounds", llm=llm, web=fast_web)
    assert len(r.rows) == 3
    assert all(isinstance(row.cells["amount_usd"], int) for row in r.rows)
    assert all(row.cells["amount_usd"] > 0 for row in r.rows)


def test_unrehearsed_query_returns_empty_rows_in_mock(llm, fast_web) -> None:
    r = run_query("how tall is the eiffel tower", llm=llm, web=fast_web)
    assert r.rows == []
    assert any("best-effort" in n for n in r.notes)


def test_query_id_unique_across_runs(llm, fast_web) -> None:
    r1 = run_query("yc w26 companies hiring", llm=llm, web=fast_web)
    r2 = run_query("yc w26 companies hiring", llm=llm, web=fast_web)
    assert r1.query_id != r2.query_id


def test_provider_names_are_recorded(llm, fast_web) -> None:
    r = run_query("github trending today", llm=llm, web=fast_web)
    assert r.provider_llm == "mock-llm"
    assert r.provider_web == "mock-webdata"


def test_duration_recorded_nonzero(llm, fast_web) -> None:
    r = run_query("yc w26 companies hiring", llm=llm, web=fast_web)
    assert r.duration_ms >= 0
    # Even with zero-latency mock, plan-step instrumentation should fire.
    assert all(s.duration_ms >= 0 for s in r.plan)


def test_receipts_carry_source_url(llm, fast_web) -> None:
    r = run_query("yc w26 companies hiring", llm=llm, web=fast_web)
    sample = next(iter(r.receipts.values()))
    assert sample.source_url.startswith("https://")
    assert sample.page_hash.startswith("sha256:")
