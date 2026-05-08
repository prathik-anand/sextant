"""WebData provider protocol — the four MCP actions.

The Bright Data MCP server exposes Discover / Access / Extract / Interact.
Sextant's WebDataProvider is the abstraction layer that hides the difference
between the live server and the mock provider.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class FetchResult:
    """One page fetched by Access (or Interact)."""

    url: str
    html: str
    status_code: int = 200
    blocked: bool = False
    rendered_with: str = "headless"  # 'headless' | 'static' | 'mock'
    final_url: str | None = None
    pre_extracted_rows: list[dict[str, Any]] = field(default_factory=list)
    quoted_spans: dict[str, str] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass
class DiscoverResult:
    """Discover returns candidate URLs and a rationale per URL."""

    urls: list[str]
    notes: dict[str, str] = field(default_factory=dict)


class WebDataProvider(Protocol):
    name: str

    def discover(self, query: str, hint: str | None = None) -> DiscoverResult: ...

    def access(self, url: str) -> FetchResult: ...

    def interact(
        self,
        url: str,
        steps: list[dict[str, Any]],
    ) -> FetchResult: ...

    def extract_hint(
        self,
        result: FetchResult,
        columns: list[str],
    ) -> list[dict[str, Any]]: ...
