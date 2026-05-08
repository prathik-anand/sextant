"""Bright Data live-provider smoke test.

Auto-skipped when BRIGHTDATA_API_KEY is not in the environment, so CI and
demo runs don't fail when keys are absent. When the key IS set, this test
spawns the real MCP subprocess, hits a benign public URL, and asserts a
non-stub response — closing the contract that web_brightdata.py is wired
end-to-end, not a contractual stub.
"""
from __future__ import annotations

import os
import shutil

import pytest


live_only = pytest.mark.skipif(
    not os.environ.get("BRIGHTDATA_API_KEY")
    or not (shutil.which("npx") or shutil.which("npx.cmd")),
    reason="BRIGHTDATA_API_KEY missing or npx unavailable; live test skipped",
)


@live_only
def test_brightdata_provider_real_subprocess_handshake() -> None:
    from app.providers.web_brightdata import BrightDataProvider

    provider = BrightDataProvider()
    try:
        d = provider.discover("example.com homepage")
        assert isinstance(d.urls, list)
        # If the subprocess is running, we should at least get a response shape;
        # some real-world calls will return zero URLs depending on key tier.
    finally:
        provider.close()


@live_only
def test_brightdata_provider_access_returns_real_html() -> None:
    from app.providers.web_brightdata import BrightDataProvider

    provider = BrightDataProvider()
    try:
        r = provider.access("https://example.com/")
        assert r.html  # non-empty HTML
        assert "<html" in r.html.lower() or "<!doctype" in r.html.lower()
        assert r.status_code == 200
    finally:
        provider.close()
