"""Deterministic mock WebData provider for the demo.

Loads `app/fixtures/q*_*.json` at startup. Each demo query is keyed by a
fingerprint of the user's query text; the mock returns the canned discover /
access / interact / extract sequence with realistic latencies.

If a query doesn't match a fixture, the mock returns a single empty fetch
result with a `notes` line — the engine surfaces this as a "best-effort"
banner. This keeps the mock honest: it doesn't fake live data for queries
it hasn't been prepared for.
"""
from __future__ import annotations

import json
import random
import re
import time
from pathlib import Path
from typing import Any

from .web_base import DiscoverResult, FetchResult


FIXTURES_DIR = Path(__file__).resolve().parent.parent / "fixtures"


def _query_fingerprint(query: str) -> str | None:
    q = query.lower()
    if re.search(r"(yc|y[ -]?combinator|w26).*hir", q):
        return "q1_hiring"
    if re.search(r"trending.*github|github.*trending", q):
        return "q2_oss"
    if re.search(r"drift|lambda.*(a100|price)|catch.*(drift|change)", q):
        return "q5_drift"
    if re.search(r"a100|gpu.*(price|hourly|cheap)", q):
        return "q3_pricing"
    if re.search(
        r"(funding|round|raised|seed|series).*(yc|w26)|(yc|w26).*(funding|round|raised)",
        q,
    ):
        return "q4_funding"
    return None


class MockWebData:
    name = "mock-webdata"

    def __init__(self, latency_ms_min: int = 80, latency_ms_max: int = 220) -> None:
        self.latency_ms_min = latency_ms_min
        self.latency_ms_max = latency_ms_max
        self._fixtures: dict[str, dict[str, Any]] = {}
        for fp in FIXTURES_DIR.glob("q*_*.json"):
            data = json.loads(fp.read_text(encoding="utf-8"))
            self._fixtures[data["id"]] = data
        self._active_query: str | None = None
        # For drift-catch: count how many times each URL has been accessed.
        # Q5's first access returns the fresh page; subsequent accesses
        # return the drifted page so re-running a Q5 receipt produces real
        # drift, not a fake-out.
        self._access_counts: dict[str, int] = {}

    def set_query(self, query: str) -> None:
        """Engine calls this once per /query so subsequent discover/access/
        interact return the right fixture without leaking through global state.
        """
        self._active_query = _query_fingerprint(query)

    def _sleep(self) -> None:
        time.sleep(random.uniform(self.latency_ms_min, self.latency_ms_max) / 1000.0)

    def _f(self) -> dict[str, Any] | None:
        if self._active_query is None:
            return None
        return self._fixtures.get(self._active_query)

    def discover(self, query: str, hint: str | None = None) -> DiscoverResult:
        if self._active_query is None:
            self.set_query(query)
        self._sleep()
        fix = self._f()
        if fix is None:
            return DiscoverResult(
                urls=[],
                notes={"_mock_note": "no fixture for this query (best-effort)"},
            )
        d = fix["discover"]
        return DiscoverResult(urls=list(d["urls"]), notes=dict(d.get("notes", {})))

    def access(self, url: str) -> FetchResult:
        self._sleep()
        fix = self._f()
        if fix is None:
            return FetchResult(
                url=url,
                html="",
                status_code=204,
                rendered_with="mock",
                notes=["no fixture; best-effort"],
            )
        self._access_counts[url] = self._access_counts.get(url, 0) + 1
        nth = self._access_counts[url]
        is_drift_fixture = fix.get("id") == "q5_drift"
        for page in fix.get("access_pages", []):
            if page["url"] == url:
                pre_rows = self._rows_for_url(fix, url, nth=nth)
                spans = self._spans_for_url(fix, url)
                # Q5 second-access returns the drifted page if the fixture
                # supplies one; this is what makes "Re-run receipt" produce
                # real drift instead of theatre.
                drifted_html = page.get("html_excerpt_drifted")
                if is_drift_fixture and nth >= 2 and drifted_html:
                    html = drifted_html
                    notes = list(page.get("notes", [])) + ["drift fixture: drifted page"]
                else:
                    html = page["html_excerpt"]
                    notes = list(page.get("notes", []))
                return FetchResult(
                    url=url,
                    html=html,
                    rendered_with=page.get("rendered_with", "headless"),
                    pre_extracted_rows=pre_rows,
                    quoted_spans=spans,
                    notes=notes,
                )
        # URL not in fixtures — fail gracefully.
        return FetchResult(
            url=url,
            html="",
            status_code=404,
            rendered_with="mock",
            notes=["url not in fixture (mock cannot synthesize content)"],
        )

    def interact(
        self, url: str, steps: list[dict[str, Any]]
    ) -> FetchResult:
        self._sleep()
        fix = self._f()
        if fix is None:
            return FetchResult(
                url=url,
                html="",
                status_code=204,
                rendered_with="mock",
                notes=["no fixture"],
            )
        for page in fix.get("interact_pages", []):
            if page["url"].split("#")[0] == url.split("#")[0]:
                return FetchResult(
                    url=url,
                    html=page["html_excerpt"],
                    rendered_with=page.get("rendered_with", "headless"),
                    notes=list(page.get("notes", [])) + [f"steps: {len(steps)}"],
                )
        return FetchResult(
            url=url,
            html="",
            status_code=204,
            rendered_with="mock",
            notes=["interact target not in fixture; treated as no-op"],
        )

    def extract_hint(
        self,
        result: FetchResult,
        columns: list[str],
    ) -> list[dict[str, Any]]:
        """Mock returns the pre-extracted rows that came back with the page."""
        if not result.pre_extracted_rows:
            return []
        return [
            {col: row.get(col) for col in columns}
            | {"__quoted_spans__": row.get("__quoted_spans__", {})}
            for row in result.pre_extracted_rows
        ]

    def _rows_for_url(
        self, fix: dict[str, Any], url: str, nth: int = 1
    ) -> list[dict[str, Any]]:
        # Fixture rows are query-level; the first access page returns them
        # all and subsequent access pages return []. For Q5, the drifted
        # access yields rows_drifted instead of rows so re-running a
        # receipt actually produces a different value.
        first = fix.get("access_pages", [{}])[0].get("url")
        if url != first:
            return []
        if fix.get("id") == "q5_drift" and nth >= 2 and "rows_drifted" in fix:
            return list(fix["rows_drifted"])
        return list(fix.get("rows", []))

    def _spans_for_url(self, fix: dict[str, Any], url: str) -> dict[str, str]:
        # Per-row, per-cell quoted spans live inside fixture rows; this top-
        # level page-spans dict is unused by the mock but kept for symmetry.
        return {}
