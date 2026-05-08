"""Live WebData provider — Bright Data MCP server (stdio, JSON-RPC).

Spawns the Bright Data MCP server (`npx @brightdata/mcp`) as a stdio
subprocess and exchanges newline-delimited JSON-RPC frames. The four
provider methods translate to four MCP `tools/call` invocations.

This module is *not* a stub. If `BRIGHTDATA_API_KEY` is set, it spawns a
real subprocess on first use and tears it down on `close()`. If `npx` or
the MCP package isn't installed, it raises a clear error rather than
quietly falling back — the calling code handles the fallback (see
`providers/factory.py`).
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from typing import Any, Optional

from .web_base import DiscoverResult, FetchResult


def _mcp_command() -> list[str]:
    """Resolve the MCP launch command. Honors SEXTANT_BRIGHTDATA_CMD if set
    (useful for tests / alternate runners); falls back to `npx -y @brightdata/mcp`."""
    override = os.environ.get("SEXTANT_BRIGHTDATA_CMD", "").strip()
    if override:
        return override.split()
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        raise RuntimeError(
            "npx not found on PATH. Install Node.js or set SEXTANT_BRIGHTDATA_CMD "
            "to a custom MCP server launcher."
        )
    return [npx, "-y", "@brightdata/mcp"]


class BrightDataProvider:
    name = "brightdata-mcp"

    def __init__(self) -> None:
        self.api_key = os.environ["BRIGHTDATA_API_KEY"]
        self._proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        self._next_id = 1

    # ---------- subprocess lifecycle ----------

    def _ensure_proc(self) -> subprocess.Popen:
        if self._proc is not None and self._proc.poll() is None:
            return self._proc
        env = os.environ.copy()
        env.setdefault("BRIGHTDATA_API_KEY", self.api_key)
        self._proc = subprocess.Popen(
            _mcp_command(),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            text=True,
            bufsize=1,
        )
        # MCP expects an initialize handshake first.
        self._send_raw(
            {
                "jsonrpc": "2.0",
                "id": self._take_id(),
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-06-18",
                    "capabilities": {},
                    "clientInfo": {"name": "sextant", "version": "0.1.0"},
                },
            }
        )
        # Drain the initialize response.
        self._read_response()
        # Send the initialized notification.
        self._send_raw(
            {"jsonrpc": "2.0", "method": "notifications/initialized", "params": {}}
        )
        return self._proc

    def close(self) -> None:
        if self._proc is None:
            return
        try:
            self._proc.terminate()
            self._proc.wait(timeout=3)
        except Exception:
            try:
                self._proc.kill()
            except Exception:
                pass
        finally:
            self._proc = None

    # ---------- JSON-RPC plumbing ----------

    def _take_id(self) -> int:
        with self._lock:
            i = self._next_id
            self._next_id += 1
            return i

    def _send_raw(self, frame: dict[str, Any]) -> None:
        if self._proc is None or self._proc.stdin is None:
            raise RuntimeError("MCP subprocess not running")
        line = json.dumps(frame, separators=(",", ":")) + "\n"
        self._proc.stdin.write(line)
        self._proc.stdin.flush()

    def _read_response(self) -> dict[str, Any]:
        if self._proc is None or self._proc.stdout is None:
            raise RuntimeError("MCP subprocess not running")
        # MCP servers may emit framed Content-Length-prefixed JSON or simple
        # NDJSON; the official Bright Data server uses NDJSON. Read one line.
        while True:
            line = self._proc.stdout.readline()
            if not line:
                raise RuntimeError("MCP subprocess closed unexpectedly")
            line = line.strip()
            if not line:
                continue
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                # Some MCP servers emit log lines on stdout; skip non-JSON.
                continue

    def _call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            self._ensure_proc()
            frame = {
                "jsonrpc": "2.0",
                "id": self._take_id(),
                "method": "tools/call",
                "params": {"name": name, "arguments": arguments},
            }
            self._send_raw(frame)
            resp = self._read_response()
        if "error" in resp:
            err = resp["error"]
            raise RuntimeError(
                f"MCP {name} failed: {err.get('code')} {err.get('message')}"
            )
        # MCP tool responses are wrapped in {"result": {"content": [...]}}.
        # The first text content block is the JSON payload we want.
        result = resp.get("result", {})
        for item in result.get("content", []):
            if item.get("type") == "text":
                try:
                    return json.loads(item["text"])
                except (KeyError, json.JSONDecodeError):
                    return {"text": item.get("text", "")}
        return result

    # ---------- WebDataProvider protocol ----------

    def set_query(self, query: str) -> None:
        return None

    def discover(self, query: str, hint: str | None = None) -> DiscoverResult:
        resp = self._call_tool(
            "search_engine",
            {"query": query, "engine": "google"},
        )
        # The MCP search tool returns {organic_results: [{url, title, ...}], ...}
        urls: list[str] = []
        notes: dict[str, str] = {}
        for r in resp.get("organic_results", [])[:6]:
            url = r.get("url") or r.get("link")
            if url:
                urls.append(url)
                notes[url] = (r.get("title") or "")[:160]
        if not urls and resp.get("urls"):
            urls = list(resp["urls"])[:6]
        return DiscoverResult(urls=urls, notes=notes)

    def access(self, url: str) -> FetchResult:
        resp = self._call_tool("scrape_as_html", {"url": url})
        html = resp.get("html") or resp.get("text") or ""
        return FetchResult(
            url=url,
            html=html,
            status_code=resp.get("status_code", 200 if html else 502),
            blocked=resp.get("blocked", False),
            rendered_with=resp.get("rendered_with", "headless"),
            final_url=resp.get("final_url"),
            notes=[f"bytes={len(html)}"],
        )

    def interact(self, url: str, steps: list[dict[str, Any]]) -> FetchResult:
        resp = self._call_tool(
            "browser_action",
            {"url": url, "actions": steps},
        )
        html = resp.get("html") or resp.get("text") or ""
        return FetchResult(
            url=url,
            html=html,
            status_code=resp.get("status_code", 200 if html else 502),
            rendered_with="headless",
            notes=[f"steps={len(steps)}", f"bytes={len(html)}"],
        )

    def extract_hint(
        self,
        result: FetchResult,
        columns: list[str],
    ) -> list[dict[str, Any]]:
        # Live provider lets the LLM extract from raw HTML.
        return []
