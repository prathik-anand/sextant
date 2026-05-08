"""FastAPI route smoke tests."""
from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch) -> TestClient:
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("BRIGHTDATA_API_KEY", raising=False)
    monkeypatch.setenv("SEXTANT_PROVIDER_MODE", "mock")
    # Re-import main so the singletons rebind to mock providers.
    import importlib
    from app import main as app_main
    importlib.reload(app_main)
    return TestClient(app_main.app)


def test_health(client) -> None:
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["ok"] is True
    assert body["codename"] == "Sextant"
    assert body["provider_web"] == "mock-webdata"


def test_index_serves_html(client) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "Sextant" in r.text


def test_demo_1_returns_rows(client) -> None:
    r = client.post("/demo/1")
    assert r.status_code == 200
    body = r.json()
    assert len(body["rows"]) == 5
    assert "company" in body["columns"]


def test_demo_2_returns_rows(client) -> None:
    r = client.post("/demo/2")
    assert r.status_code == 200
    assert len(r.json()["rows"]) == 4


def test_demo_3_returns_sorted_pricing(client) -> None:
    r = client.post("/demo/3")
    assert r.status_code == 200
    rows = r.json()["rows"]
    prices = [row["cells"]["hourly_usd"] for row in rows]
    assert prices == sorted(prices)


def test_demo_5_drift_first_run_is_fresh(client) -> None:
    body = client.post("/demo/5").json()
    assert len(body["rows"]) == 1
    assert body["rows"][0]["cells"]["hourly_usd"] == 1.10


def test_demo_5_re_run_receipt_detects_drift(client) -> None:
    body = client.post("/demo/5").json()
    rid = body["rows"][0]["receipt_ids"]["hourly_usd"]
    v = client.get(f"/receipt/{rid}").json()
    assert v["drift_detected"] is True
    assert v["original_value"] == 1.10
    assert v["current_value"] == 1.18


def test_demo_4_returns_funding_rows(client) -> None:
    r = client.post("/demo/4")
    assert r.status_code == 200
    body = r.json()
    assert len(body["rows"]) == 3
    assert "lead_investor" in body["columns"]


def test_demo_unknown_404(client) -> None:
    assert client.post("/demo/99").status_code == 404


def test_query_endpoint(client) -> None:
    r = client.post("/query", json={"query": "yc w26 companies hiring"})
    assert r.status_code == 200
    assert r.json()["columns"][0] == "company"


def test_traces_records_demo(client) -> None:
    client.post("/demo/2")
    r = client.get("/traces")
    assert r.status_code == 200
    traces = r.json()
    assert len(traces) >= 1
    assert traces[0]["rows_returned"] == 4


def test_receipt_404_when_unknown(client) -> None:
    assert client.get("/receipt/rcpt_does_not_exist").status_code == 404


def test_receipt_re_derive_returns_drift_field(client) -> None:
    body = client.post("/demo/1").json()
    sample = body["rows"][0]
    rid = sample["receipt_ids"]["company"]
    r = client.get(f"/receipt/{rid}")
    assert r.status_code == 200
    v = r.json()
    assert "drift_detected" in v
    assert "page_hash_original" in v
    assert "page_hash_current" in v


def test_join_endpoint(client) -> None:
    a = client.post("/demo/1").json()
    b = client.post("/demo/4").json()
    j = client.post(
        "/join",
        json={
            "left_query_id": a["query_id"],
            "right_query_id": b["query_id"],
            "on": "company",
        },
    )
    assert j.status_code == 200
    body = j.json()
    assert body["query_text"].startswith("JOIN")
    # Q1 has 5 hiring rows; Q4 has 3 funding rows; 3 companies overlap
    # (Aequora, FoldEdge, NimbusQL) → 3 joined rows.
    assert len(body["rows"]) == 3
    # Joined columns include both sides.
    assert "founder_handle" in body["columns"]
    assert "lead_investor" in body["columns"]


def test_join_404_for_unknown_query_id(client) -> None:
    r = client.post(
        "/join",
        json={"left_query_id": "qx_x", "right_query_id": "qy_y", "on": "k"},
    )
    assert r.status_code == 404
