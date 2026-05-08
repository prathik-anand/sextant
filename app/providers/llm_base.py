"""LLM provider protocol — for query parsing, plan compilation, schema extraction."""
from __future__ import annotations

from typing import Any, Protocol

from ..schema import PlanStep


class LLMProvider(Protocol):
    """The Sextant LLM does three things:

    1. parse_query: turn an English query into a typed plan (list of PlanSteps)
    2. extract_rows: turn a page (URL + HTML) into typed rows for a known schema
    3. join_schema: figure out the join column when joining two tables
    """

    name: str

    def parse_query(self, query: str) -> tuple[list[str], list[PlanStep], str]:
        """Returns (column_names, plan, parse_notes)."""
        ...

    def extract_rows(
        self,
        *,
        page_url: str,
        page_html: str,
        columns: list[str],
        context: str,
    ) -> list[dict[str, Any]]:
        """Returns a list of dict rows with keys = columns. Each row also
        includes a hidden `__quoted_span__` key for receipt construction.
        """
        ...

    def suggest_join_column(
        self, left_columns: list[str], right_columns: list[str]
    ) -> str | None:
        ...
