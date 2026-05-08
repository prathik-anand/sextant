"""Sextant typed schema — rows, cells, plans, receipts, traces."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal, Optional

from pydantic import BaseModel, Field


MCPAction = Literal["discover", "access", "extract", "interact"]


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Receipt(BaseModel):
    """A receipt re-derives a single cell value from a single source URL.

    The hash + extraction prompt let `/receipt/<id>` re-fetch and assert the
    value still derives from the same span. Drift is surfaced, not hidden.
    """

    id: str
    cell_id: str
    value: Any
    source_url: str
    fetched_at: str = Field(default_factory=utcnow_iso)
    page_hash: str
    extraction_method: str
    quoted_span: str
    provider: str

    def short(self) -> str:
        return f"{self.id[:12]} · {self.source_url} · {self.fetched_at}"


class PlanStep(BaseModel):
    """One step in the agent's plan. Each step is one MCP action."""

    action: MCPAction
    target: str
    rationale: str
    status: Literal["pending", "running", "ok", "error"] = "pending"
    duration_ms: int = 0


class Row(BaseModel):
    """A typed row in a result set. `cells` keys are column names; values are
    primitives (str, int, float, bool, None). The receipt for `cells[k]` is
    looked up via `receipt_ids[k]`.
    """

    row_id: str
    cells: dict[str, Any]
    receipt_ids: dict[str, str]


class QueryResult(BaseModel):
    """Result of a single /query call."""

    query_id: str
    query_text: str
    columns: list[str]
    rows: list[Row]
    plan: list[PlanStep]
    receipts: dict[str, Receipt]
    duration_ms: int
    provider_web: str
    provider_llm: str
    issued_at: str = Field(default_factory=utcnow_iso)
    notes: list[str] = Field(default_factory=list)


class JoinSpec(BaseModel):
    left_query_id: str
    right_query_id: str
    on: str  # column name common to both result sets


class ReceiptVerification(BaseModel):
    """Returned by /receipt/<id> when re-deriving."""

    receipt_id: str
    original_value: Any
    current_value: Any
    drift_detected: bool
    page_hash_original: str
    page_hash_current: str
    diff_summary: str
    re_fetched_at: str = Field(default_factory=utcnow_iso)


class Trace(BaseModel):
    """One row in /traces — useful for judges to inspect what happened."""

    query_id: str
    query_text: str
    duration_ms: int
    plan: list[PlanStep]
    rows_returned: int
    provider_web: str
    provider_llm: str
    issued_at: str
    notes: list[str] = Field(default_factory=list)
