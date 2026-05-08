"""Provider factory — picks live vs mock based on env, returns a (llm, web) pair.

Mode resolution:
  SEXTANT_PROVIDER_MODE = live   → live providers, fail loudly if keys absent
  SEXTANT_PROVIDER_MODE = mock   → always mock
  SEXTANT_PROVIDER_MODE = auto   → live where keys present, mock elsewhere
                                    (default — every value other than `live`/`mock`
                                    falls through here)
"""
from __future__ import annotations

import os
from typing import Any


def _mode() -> str:
    return os.environ.get("SEXTANT_PROVIDER_MODE", "auto").strip().lower()


def make_llm() -> Any:
    mode = _mode()
    has_key = bool(os.environ.get("ANTHROPIC_API_KEY"))
    if mode == "live" or (mode == "auto" and has_key):
        from .llm_anthropic import AnthropicLLM
        return AnthropicLLM()
    from .llm_mock import MockLLM
    return MockLLM()


def make_web() -> Any:
    mode = _mode()
    has_key = bool(os.environ.get("BRIGHTDATA_API_KEY"))
    if mode == "live" or (mode == "auto" and has_key):
        from .web_brightdata import BrightDataProvider
        return BrightDataProvider()
    from .web_mock import MockWebData
    return MockWebData()
