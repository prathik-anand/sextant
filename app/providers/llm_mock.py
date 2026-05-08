"""Deterministic mock LLM provider — drives demo queries without an API key.

Pattern-matches the three rehearsed demo queries plus a small library of
fall-through behaviours for arbitrary inputs. Mock is intentionally honest:
when it doesn't recognize a query, it returns a single-step plan that says
so — the UI shows a yellow "best-effort plan" badge.
"""
from __future__ import annotations

import re
from typing import Any

from ..schema import PlanStep


HIRING_RE = re.compile(r"(yc|y[ -]?combinator|w26).*hir", re.I)
OSS_RE = re.compile(r"trending.*github|github.*trending", re.I)
PRICING_RE = re.compile(r"a100|gpu.*(price|hourly|cheap)", re.I)
FUNDING_RE = re.compile(
    r"(funding|round|raised|seed|series).*(yc|w26)|(yc|w26).*(funding|round|raised)",
    re.I,
)
DRIFT_RE = re.compile(r"drift|lambda.*(a100|price)|catch.*(drift|change)", re.I)


class MockLLM:
    name = "mock-llm"

    def parse_query(self, query: str) -> tuple[list[str], list[PlanStep], str]:
        if HIRING_RE.search(query):
            cols = [
                "company",
                "role",
                "posted_at",
                "listing_url",
                "founder_handle",
            ]
            plan = [
                PlanStep(
                    action="discover",
                    target="ycombinator.com (W26 batch listing)",
                    rationale="Locate the canonical YC W26 directory page.",
                ),
                PlanStep(
                    action="access",
                    target="ycombinator.com/companies?batch=W26",
                    rationale="Render the JS-driven directory; collect company URLs.",
                ),
                PlanStep(
                    action="extract",
                    target="<each company>/jobs",
                    rationale="Filter to backend roles posted in last 7 days.",
                ),
                PlanStep(
                    action="interact",
                    target="twitter.com/<founder_handle>",
                    rationale="Resolve founder Twitter handle from company page.",
                ),
            ]
            return cols, plan, "matched template: hiring-sweep"

        if OSS_RE.search(query):
            cols = [
                "repo",
                "stars",
                "last_commit_msg",
                "maintainer",
                "blog_post_title",
                "blog_post_url",
            ]
            plan = [
                PlanStep(
                    action="discover",
                    target="github.com/trending",
                    rationale="Trending listing for today.",
                ),
                PlanStep(
                    action="access",
                    target="github.com/trending",
                    rationale="Get the live trending repos.",
                ),
                PlanStep(
                    action="extract",
                    target="<repo>/commits",
                    rationale="Pull last commit message and author.",
                ),
                PlanStep(
                    action="interact",
                    target="<maintainer>/profile + blog feed",
                    rationale="Click into maintainer profile, follow website link, pull latest post.",
                ),
            ]
            return cols, plan, "matched template: oss-triage"

        if DRIFT_RE.search(query):
            cols = [
                "provider",
                "sku",
                "hourly_usd",
                "region",
                "verified_at",
            ]
            plan = [
                PlanStep(
                    action="discover",
                    target="lambdalabs.com (single SKU)",
                    rationale="Single-page demo focused on receipt re-derivation.",
                ),
                PlanStep(
                    action="access",
                    target="lambdalabs.com/service/gpu-cloud",
                    rationale="Fetch the live A100 hourly rate.",
                ),
                PlanStep(
                    action="extract",
                    target="A100 SKU row",
                    rationale="Pull provider, sku, hourly, region, verified_at.",
                ),
            ]
            return cols, plan, "matched template: drift-catch"

        if FUNDING_RE.search(query):
            cols = [
                "company",
                "round_type",
                "amount_usd",
                "lead_investor",
                "announced_at",
            ]
            plan = [
                PlanStep(
                    action="discover",
                    target="crunchbase.com (YC W26 filtered listing)",
                    rationale="Crunchbase keeps a filtered listing of YC batches.",
                ),
                PlanStep(
                    action="access",
                    target="crunchbase.com/discover/funding-rounds/yc-w26",
                    rationale="JS-rendered listing of recent rounds.",
                ),
                PlanStep(
                    action="extract",
                    target="<each company row>",
                    rationale="Pull company, round, amount, lead investor.",
                ),
            ]
            return cols, plan, "matched template: funding-sweep"

        if PRICING_RE.search(query):
            cols = [
                "provider",
                "sku",
                "hourly_usd",
                "region",
                "verified_at",
            ]
            plan = [
                PlanStep(
                    action="discover",
                    target="known providers list (RunPod, Lambda, Vast.ai, CoreWeave)",
                    rationale="Bounded set — directly enumerated.",
                ),
                PlanStep(
                    action="access",
                    target="<each provider>/pricing",
                    rationale="Pricing pages are JS-driven and region-aware.",
                ),
                PlanStep(
                    action="extract",
                    target="A100 SKU rows",
                    rationale="Identify the A100 SKU and pull hourly USD.",
                ),
                PlanStep(
                    action="interact",
                    target="region/currency dropdowns",
                    rationale="Normalize to us-east + USD.",
                ),
            ]
            return cols, plan, "matched template: pricing-scan"

        # Best-effort fallback for unrehearsed queries.
        cols = ["item", "source", "value"]
        plan = [
            PlanStep(
                action="discover",
                target="best-effort: keyword expansion + site selection",
                rationale=(
                    "Unrehearsed query. The mock LLM returns a single-step "
                    "best-effort plan; live LLM would do real planning."
                ),
            ),
        ]
        return cols, plan, "best-effort: no template match"

    def extract_rows(
        self,
        *,
        page_url: str,
        page_html: str,
        columns: list[str],
        context: str,
    ) -> list[dict[str, Any]]:
        # The mock LLM doesn't actually parse HTML — the WebData mock returns
        # pre-extracted rows with the page. The mock LLM is the no-op: it
        # passes through whatever WebData returned. This keeps determinism.
        # Real implementations parse `page_html` into rows[columns].
        return []

    def suggest_join_column(
        self, left_columns: list[str], right_columns: list[str]
    ) -> str | None:
        common = set(left_columns) & set(right_columns)
        # Prefer 'company', then any common column.
        if "company" in common:
            return "company"
        if "maintainer" in common:
            return "maintainer"
        if "provider" in common:
            return "provider"
        if common:
            return sorted(common)[0]
        return None
