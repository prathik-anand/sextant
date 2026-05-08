"""Receipt creation + re-derivation, with and without drift."""
from __future__ import annotations

import time

from app.receipt import (
    ReceiptStore,
    diff_summary,
    hash_page,
    make_receipt,
    verify,
)


HTML_ORIGINAL = "<p>Founder: Mira Suresh. <a href='https://twitter.com/mirasuresh'>@mirasuresh</a></p>"
HTML_CHANGED = HTML_ORIGINAL + "<p>extra paragraph appended</p>"
HTML_REPLACED = "<p>Founder: not Mira any more</p>"


def make_one() -> object:
    return make_receipt(
        cell_id="row1.founder",
        value="@mirasuresh",
        source_url="https://x.com/page",
        page_html=HTML_ORIGINAL,
        quoted_span="@mirasuresh",
        extraction_method="mock-deterministic",
        provider="mock-webdata",
    )


def test_receipt_id_starts_with_rcpt() -> None:
    r = make_one()
    assert r.id.startswith("rcpt_")


def test_receipt_hash_is_sha256() -> None:
    r = make_one()
    assert r.page_hash.startswith("sha256:")
    assert r.page_hash == hash_page(HTML_ORIGINAL)


def test_verify_no_drift() -> None:
    r = make_one()
    v = verify(
        r,
        current_html=HTML_ORIGINAL,
        current_extracted_value="@mirasuresh",
        original_html=HTML_ORIGINAL,
    )
    assert v.drift_detected is False
    assert v.original_value == v.current_value
    assert v.page_hash_original == v.page_hash_current
    assert "no change" in v.diff_summary


def test_verify_drift_when_hash_changes() -> None:
    r = make_one()
    v = verify(
        r,
        current_html=HTML_CHANGED,
        current_extracted_value="@mirasuresh",
        original_html=HTML_ORIGINAL,
    )
    assert v.drift_detected is True
    assert v.page_hash_original != v.page_hash_current
    assert "page changed since first fetch" in v.diff_summary


def test_verify_drift_when_value_changes() -> None:
    r = make_one()
    v = verify(
        r,
        current_html=HTML_ORIGINAL,
        current_extracted_value="@someoneelse",
        original_html=HTML_ORIGINAL,
    )
    assert v.drift_detected is True
    assert v.original_value != v.current_value


def test_verify_drift_when_quoted_span_gone() -> None:
    r = make_one()
    v = verify(
        r,
        current_html=HTML_REPLACED,
        current_extracted_value=None,
        original_html=HTML_ORIGINAL,
    )
    assert v.drift_detected is True
    assert "no longer present" in v.diff_summary


def test_diff_summary_no_change_when_hashes_match() -> None:
    assert (
        diff_summary(HTML_ORIGINAL, HTML_ORIGINAL, "@mirasuresh", hashes_match=True)
        == "no change"
    )


def test_diff_summary_page_changed_when_span_intact() -> None:
    s = diff_summary(HTML_ORIGINAL, HTML_CHANGED, "@mirasuresh", hashes_match=False)
    assert "intact" in s


def test_diff_summary_span_gone_takes_precedence() -> None:
    s = diff_summary(HTML_ORIGINAL, HTML_REPLACED, "@mirasuresh", hashes_match=False)
    assert "no longer present" in s


def test_receipt_store_roundtrip() -> None:
    store = ReceiptStore()
    r = make_one()
    store.add(r)
    assert store.get(r.id) is r
    assert store.get("rcpt_does_not_exist") is None
    assert len(store) == 1


def test_receipt_store_add_many() -> None:
    store = ReceiptStore()
    rs = [make_one() for _ in range(5)]
    store.add_many(rs)
    assert len(store) == 5
    assert len(store.all()) == 5


def test_hash_page_is_deterministic() -> None:
    h1 = hash_page("hello world")
    h2 = hash_page("hello world")
    assert h1 == h2
    assert h1 != hash_page("hello world!")
