"""Integration for an existing local-claude scheduler. No login management."""
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
import re
import asyncio
import subprocess
import time

from providers import require, worker
from protocol import RULES, Reject

_active = None


@contextmanager
def cage_session():
    """Keep the scheduler lock during the bounded live session, not between launches."""
    global _active
    path = Path.home()/".codex/skills/local-claude/scripts/lifecycle.py"
    profile = os.environ.get("MC_CAGE_PROFILE", "")
    if not path.is_file() or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{1,31}", profile):
        raise SystemExit("Set MC_CAGE_PROFILE to the enrolled Cage profile and install local-claude.")
    spec = importlib.util.spec_from_file_location("mc_lifecycle", path)
    scheduler = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scheduler)
    if os.environ.get("CLAUDE_CAGE_CONFIG"):
        raise SystemExit("Only the enrolled default Cage workspace is supported.")

    def require_unlocked():
        if not scheduler.call("account.status")["unlocked"]:
            raise SystemExit("Unlock the existing Cage workspace first.")

    # Private module instance only. Check under the scheduler lock, never auto-login.
    scheduler.ensure_login = require_unlocked
    with scheduler.session():
        _active = (scheduler.CAGE, profile)
        try:
            yield
        finally:
            _active = None


def quota(cage, profile):
    # Read scheduler quota metadata, never authentication files or tokens.
    q = subprocess.run([cage, "agent", "call", "claude-accounts.get"],
                       capture_output=True, timeout=5)
    require(q.returncode == 0)
    accounts = json.loads(q.stdout)["data"]["accounts"]
    account = next((a for a in accounts if a["name"] == profile), None)
    require(account and account["status"] == "ready" and account["plan"] in ("pro", "max"))
    for key in ("five_hour", "seven_day"):
        window = account["quota"][key]
        if not 0 <= time.time()-window["observed_at"] <= 7200 or not 0 <= window["used_percentage"] < 80:
            raise Reject(503, "quota_stale_or_high")


def check_init(e):
    require(e.get("apiKeySource") == "none" and e.get("permissionMode") == "dontAsk" and e.get("tools") == []
            and e.get("mcp_servers") == [] and e.get("model") == "claude-sonnet-5-5")


async def sonnet(data):
    require(_active)
    cage, profile = _active
    await asyncio.to_thread(quota, cage, profile)
    cmd = [cage, profile, "-p", "--model", "claude-sonnet-5-5", "--permission-mode", "dontAsk",
           "--permission-prompts", "none", "--no-session-persistence", "--output-format",
           "stream-json", "--verbose", "--strict-mcp-config", "--tools", "",
           "--disable-slash-commands", "--system-prompt", RULES, "--max-turns", "1"]
    async with worker(cmd) as (p, _):
        p.stdin.write(data.encode()+b"\n")
        await p.stdin.drain()
        p.stdin.close()
        init = result = None
        while not p.stdout.at_eof():
            line = await p.stdout.readline()
            if not line:
                break
            e = json.loads(line)
            if e.get("type") == "system" and e.get("subtype") == "init":
                check_init(e)
                init = e
            if e.get("type") == "assistant":
                require(all(x.get("type") in ("text", "thinking", "redacted_thinking")
                            for x in e["message"]["content"]))
            if e.get("type") == "result":
                result = e
        require(await p.wait() == 0 and init and result and result.get("is_error") is False
                and result.get("permission_denials") == [])
        models = list(result["modelUsage"])
        require(models == ["claude-sonnet-5-5"])
        return result["result"], {"model": models[0], "tools": 0, "permissionMode": "dontAsk"}
