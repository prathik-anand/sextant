"""Ring buffer of recent query traces — exposed at /traces for judges."""
from __future__ import annotations

from collections import deque
from typing import Deque

from .schema import QueryResult, Trace


class TraceBuffer:
    def __init__(self, capacity: int = 50) -> None:
        self._buf: Deque[Trace] = deque(maxlen=capacity)

    def record(self, result: QueryResult) -> None:
        self._buf.append(
            Trace(
                query_id=result.query_id,
                query_text=result.query_text,
                duration_ms=result.duration_ms,
                plan=result.plan,
                rows_returned=len(result.rows),
                provider_web=result.provider_web,
                provider_llm=result.provider_llm,
                issued_at=result.issued_at,
                notes=result.notes,
            )
        )

    def recent(self, limit: int = 50) -> list[Trace]:
        items = list(self._buf)
        return items[-limit:][::-1]  # newest first

    def __len__(self) -> int:
        return len(self._buf)
