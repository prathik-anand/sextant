"""CLI: run a demo query end-to-end and print rows + receipts.

Usage:
    python scripts/demo_query.py 1   # hiring sweep
    python scripts/demo_query.py 2   # oss triage
    python scripts/demo_query.py 3   # gpu pricing
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.providers.factory import make_llm, make_web
from app.query_engine import run_query


DEMOS = {
    1: "Active YC W26 companies hiring backend engineers in the last 7 days, with founder Twitter handle.",
    2: "Top GitHub repos trending today, with last commit message and maintainer's most recent blog post.",
    3: "GPU cloud providers ranked by cheapest A100 hourly price (us-east, USD), verified less than an hour ago.",
}


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in {"1", "2", "3"}:
        print("usage: demo_query.py <1|2|3>")
        return 2
    n = int(sys.argv[1])
    llm = make_llm()
    web = make_web()
    print(f"⌖ Sextant — running demo {n} via {web.name} + {llm.name}")
    print(f"⌖ query: {DEMOS[n]}")
    print()
    result = run_query(DEMOS[n], llm=llm, web=web)
    print(f"⌖ {len(result.rows)} rows in {result.duration_ms} ms")
    print("⌖ columns:", " · ".join(result.columns))
    for i, row in enumerate(result.rows, 1):
        print()
        print(f"  row {i}:")
        for col in result.columns:
            val = row.cells[col]
            rid = row.receipt_ids[col]
            print(f"    {col:<18} {val}    ⌖ {rid[:14]}")
    print()
    print(f"⌖ {len(result.receipts)} receipts written")
    print(f"⌖ {len(result.plan)} plan steps:")
    for step in result.plan:
        print(f"    {step.action:<10} {step.duration_ms:>4}ms  {step.target[:80]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
