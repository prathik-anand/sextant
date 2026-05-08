"""Live LLM provider — Anthropic Claude.

Activated when ANTHROPIC_API_KEY is set. The structure mirrors the mock so
swapping providers is a single config flip. Used for arbitrary (unrehearsed)
queries; demo queries route through the mock for determinism.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any, Optional

from ..schema import PlanStep


SYSTEM_PROMPT = """You are Sextant's planning brain. Sextant lets a user query the
live web like a database. Given a user query in English, return a JSON object
with exactly these keys:

  columns: list[str]            # column names for the result table
  plan: list[Step]              # ordered MCP actions to execute
  parse_notes: str              # one short line describing the plan

Each Step is:
  { action: 'discover'|'access'|'extract'|'interact',
    target: <URL or scope>,
    rationale: <one sentence why> }

Be specific in `target`. Use real URLs when known. The four action types map
to Bright Data MCP capabilities: Discover finds pages, Access fetches them
(handles JS, paywalls), Extract pulls structured rows, Interact drives
forms / pagination / "Load more".

Return ONLY the JSON object, no prose, no markdown fences.
"""


def _client() -> Any:
    try:
        import anthropic  # type: ignore
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("anthropic package missing") from exc
    return anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])


class AnthropicLLM:
    name = "anthropic-claude"

    def __init__(self, model: str = "claude-opus-4-7") -> None:
        self.model = model
        self._client = None

    @property
    def client(self) -> Any:
        if self._client is None:
            self._client = _client()
        return self._client

    def parse_query(self, query: str) -> tuple[list[str], list[PlanStep], str]:
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": query}],
        )
        text = msg.content[0].text  # type: ignore[index]
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.M)
        data = json.loads(text)
        cols = list(data["columns"])
        plan = [PlanStep(**step) for step in data["plan"]]
        notes = data.get("parse_notes", "claude plan")
        return cols, plan, notes

    def extract_rows(
        self,
        *,
        page_url: str,
        page_html: str,
        columns: list[str],
        context: str,
    ) -> list[dict[str, Any]]:
        prompt = (
            f"Extract rows from this page into columns {columns}. "
            f"Page URL: {page_url}\nContext: {context}\n\n"
            f"Return ONLY a JSON list of objects with keys = columns. "
            f"Include a `__quoted_span__` key with a short verbatim quote "
            f"from the page that produced the row. Page HTML:\n{page_html[:8000]}"
        )
        msg = self.client.messages.create(
            model=self.model,
            max_tokens=2048,
            messages=[{"role": "user", "content": prompt}],
        )
        text = msg.content[0].text  # type: ignore[index]
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.M)
        try:
            return list(json.loads(text))
        except json.JSONDecodeError:
            return []

    def suggest_join_column(
        self, left_columns: list[str], right_columns: list[str]
    ) -> Optional[str]:
        common = set(left_columns) & set(right_columns)
        if not common:
            return None
        # Quick heuristic without an LLM call.
        for prefer in ("company", "maintainer", "provider", "id"):
            if prefer in common:
                return prefer
        return sorted(common)[0]
