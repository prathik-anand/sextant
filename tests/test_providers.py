"""Provider factory + mock LLM/Web behavior."""
from __future__ import annotations

import os

import pytest

from app.providers.factory import make_llm, make_web
from app.providers.llm_mock import MockLLM
from app.providers.web_mock import MockWebData


@pytest.fixture(autouse=True)
def mock_only_env(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("BRIGHTDATA_API_KEY", raising=False)
    monkeypatch.setenv("SEXTANT_PROVIDER_MODE", "mock")


def test_factory_returns_mocks_in_mock_mode() -> None:
    assert make_llm().name == "mock-llm"
    assert make_web().name == "mock-webdata"


def test_factory_auto_falls_back_to_mock_without_keys(monkeypatch) -> None:
    monkeypatch.setenv("SEXTANT_PROVIDER_MODE", "auto")
    assert make_llm().name == "mock-llm"
    assert make_web().name == "mock-webdata"


def test_mock_llm_parses_hiring_template() -> None:
    llm = MockLLM()
    cols, plan, notes = llm.parse_query(
        "yc w26 companies hiring backend engineers"
    )
    assert "company" in cols
    assert "founder_handle" in cols
    actions = [s.action for s in plan]
    assert actions == ["discover", "access", "extract", "interact"]
    assert "hiring-sweep" in notes


def test_mock_llm_parses_oss_template() -> None:
    llm = MockLLM()
    cols, plan, notes = llm.parse_query("github trending today")
    assert "repo" in cols
    assert "blog_post_title" in cols
    assert "oss-triage" in notes


def test_mock_llm_parses_pricing_template() -> None:
    llm = MockLLM()
    cols, plan, notes = llm.parse_query("a100 hourly price cheap")
    assert "provider" in cols
    assert "hourly_usd" in cols
    assert "pricing-scan" in notes


def test_mock_llm_best_effort_for_unrehearsed_query() -> None:
    llm = MockLLM()
    cols, plan, notes = llm.parse_query("how tall is the eiffel tower")
    assert cols == ["item", "source", "value"]
    assert "best-effort" in notes
    assert plan[0].action == "discover"


def test_mock_llm_join_suggestion_prefers_company() -> None:
    llm = MockLLM()
    col = llm.suggest_join_column(
        ["company", "role"], ["company", "stock_price"]
    )
    assert col == "company"


def test_mock_llm_join_suggestion_falls_back_to_alphabetical() -> None:
    llm = MockLLM()
    col = llm.suggest_join_column(["zeta", "alpha"], ["zeta", "alpha"])
    assert col == "alpha"


def test_mock_llm_join_suggestion_returns_none_if_no_overlap() -> None:
    llm = MockLLM()
    assert llm.suggest_join_column(["a", "b"], ["c", "d"]) is None


def test_mock_webdata_loads_five_fixtures() -> None:
    web = MockWebData(latency_ms_min=0, latency_ms_max=1)
    assert "q1_hiring" in web._fixtures
    assert "q2_oss" in web._fixtures
    assert "q3_pricing" in web._fixtures
    assert "q4_funding" in web._fixtures
    assert "q5_drift" in web._fixtures


def test_mock_webdata_discover_returns_known_urls_for_hiring() -> None:
    web = MockWebData(latency_ms_min=0, latency_ms_max=1)
    web.set_query("yc w26 companies hiring")
    d = web.discover("yc w26 companies hiring")
    assert any("ycombinator.com" in u for u in d.urls)


def test_mock_webdata_returns_204_when_no_fixture() -> None:
    web = MockWebData(latency_ms_min=0, latency_ms_max=1)
    web.set_query("how is the weather")
    fr = web.access("https://weather.example.com")
    assert fr.status_code == 204
    assert any("no fixture" in n for n in fr.notes)


def test_mock_webdata_returns_404_when_url_unknown_within_known_query() -> None:
    web = MockWebData(latency_ms_min=0, latency_ms_max=1)
    web.set_query("yc w26 companies hiring backend engineers")
    fr = web.access("https://example.com/not-in-fixture")
    assert fr.status_code == 404


def test_mock_webdata_access_returns_pre_extracted_rows_only_on_first_page() -> None:
    web = MockWebData(latency_ms_min=0, latency_ms_max=1)
    web.set_query("yc w26 companies hiring backend engineers")
    fr1 = web.access("https://www.ycombinator.com/companies?batch=W26")
    fr2 = web.access(
        "https://www.ycombinator.com/companies/aequora/jobs"
    )
    assert len(fr1.pre_extracted_rows) >= 5
    assert fr2.pre_extracted_rows == []
