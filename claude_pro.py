"""
claude_pro.py — Claude Code on Fer's Pro plan instead of the paid API (1 Jan 2027). Same call as alerts.claude().

Key: CLAUDE_CODE_OAUTH_TOKEN (claude setup-token, lasts a year), only in the GitHub environment `claude`. Never an API key: this stops if
Claude Code would use one. It gets no other key, no files and at most one tool (web search). It uses the plan's limits, shared with Fer's
own Claude, so it is the reserve after Gemini. Installed only when it is needed.
"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading

VERSION = "2.1.358"
MODEL = os.environ.get("CLAUDE_PRO_MODEL") or "sonnet"
LOCAL = "CLAUDE_PRO_LOCAL"                     # tests on the laptop: its own login


_LOCK = threading.Lock()                       # Quick asks several things at once: one installation


def on():
    return bool(os.environ.get("CLAUDE_CODE_OAUTH_TOKEN") or os.environ.get(LOCAL))


def _env():
    keep = ("HOME", "USER", "LOGNAME", "LANG", "PATH", "TMPDIR", "CLAUDE_CODE_OAUTH_TOKEN")
    return {k: v for k, v in os.environ.items() if k in keep}


def ask(prompt, system=None, search=False, max_tokens=0):
    return ask_sources(prompt, system, search)[0]


def ask_sources(prompt, system=None, search=False, model=None):
    """(text, [{name, url}] of the pages its web search found)"""
    if not on():
        raise RuntimeError("no Claude Code login")
    with _LOCK:
        if not shutil.which("claude"):
            subprocess.run(["npm", "install", "-g", "--silent", "--no-audit", "--no-fund", f"@anthropic-ai/claude-code@{VERSION}"],
                           check=True, capture_output=True, timeout=180, env=_env())
    tools = "WebSearch" if search else ""
    cmd = ["claude", "-p", "--model", model or MODEL, "--effort", "medium", "--tools", tools, "--setting-sources", "", "--strict-mcp-config",
           "--system-prompt", system or "Answer exactly in the format asked, nothing else.", "--output-format", "stream-json", "--verbose"]
    if search:
        cmd += ["--allowedTools", "WebSearch"]
    with tempfile.TemporaryDirectory() as d:
        p = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600, env=_env(), cwd=d)
    rows = [json.loads(x) for x in p.stdout.splitlines() if x.startswith("{")]
    init = next((r for r in rows if r.get("subtype") == "init"), {})
    end = next((r for r in rows if r.get("type") == "result"), {})
    if init.get("apiKeySource") not in ("none", "CLAUDE_CODE_OAUTH_TOKEN", None):
        raise RuntimeError("Claude Code would not use the Pro login: stopped")
    if set(init.get("tools") or []) - {"WebSearch"}:
        raise RuntimeError("Claude Code had other tools: stopped")
    if p.returncode or end.get("is_error") or not end.get("result"):
        raise RuntimeError("Claude Code didn't answer")
    return end["result"], _sources(rows)


def _sources(rows):
    out, seen = [], set()
    for r in rows:
        for b in ((r.get("message") or {}).get("content") or []) if r.get("type") == "user" else []:
            c = b.get("content") if isinstance(b, dict) and b.get("type") == "tool_result" else None
            text = c if isinstance(c, str) else "".join(x.get("text", "") for x in c or [] if isinstance(x, dict))
            for m in re.finditer(r'\{"title":("(?:[^"\\]|\\.)*"),"url":("(?:[^"\\]|\\.)*")', text):
                name, url = json.loads(m[1]), json.loads(m[2])
                if url.startswith("http") and url not in seen:
                    seen.add(url)
                    out.append({"name": name, "url": url})
    return out
