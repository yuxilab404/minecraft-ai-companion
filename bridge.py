"""Loopback-only Minecraft companion adapter. Python 3.9+, stdlib only."""
import argparse
import asyncio
from contextlib import nullcontext
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import signal
import sys
import time

from cage_backend import cage_session
import providers
from protocol import ROUTE, Reject, decision, envelope, loads, validate

PORT = 31415
STATE = Path(__file__).resolve().parent / ".local"
MOCK = '{"reason":"protocol check","command":"","message":"MOCK · connection OK"}'
DEFAULTS = {"astra": "Astra, calm and curious", "sonnet": "Sonnet, warm and concise"}


def profiles(path):
    items = loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if not isinstance(items, dict) or len(items) > 2:
        raise ValueError("invalid roster")
    seen = set()
    for uid, p in items.items():
        if (not ROUTE.fullmatch(uid) or not isinstance(p, dict)
                or set(p) != {"backend", "persona", "goal"}
                or any(not isinstance(t, str) or len(t) > 512 for t in p.values())
                or p["backend"] not in DEFAULTS or p["backend"] in seen):
            raise ValueError("invalid route")
        seen.add(p["backend"])
    return items


def bind(path, backend, uid):
    key = "aicompanion-" + uid.removeprefix("aicompanion-")
    if not ROUTE.fullmatch(key) or backend not in DEFAULTS:
        raise ValueError("expected astra/sonnet and UUID")
    items = profiles(path)
    if key in items and items[key]["backend"] != backend:
        raise ValueError("UUID already assigned")
    prev = next((k for k in items if items[k]["backend"] == backend), None)
    items[key] = items.pop(prev) if prev else {
        "backend": backend, "persona": DEFAULTS[backend], "goal": "Help the owner survive."}
    temp = path.with_suffix(".new")
    temp.write_text(json.dumps(items, indent=2, ensure_ascii=False), encoding="utf-8")
    os.replace(temp, path)


class Budget:
    """Reserve before dispatch. Failures, cancellations and restarts cost a slot."""
    def __init__(self, file):
        self.db = sqlite3.connect(file, timeout=0.2, isolation_level="IMMEDIATE")
        self.db.execute("CREATE TABLE IF NOT EXISTS calls(ts REAL, digest TEXT)")

    def reserve(self, key, messages):
        now = time.time()
        digest = hashlib.sha256(json.dumps([key, messages], sort_keys=True).encode()).hexdigest()
        with self.db as db:
            db.execute("DELETE FROM calls WHERE ts < ?", (now-86400,))
            count, minute, last, duplicate = db.execute(
                "SELECT count(*),sum(ts>?),max(ts),max(digest=? AND ts>?) FROM calls",
                (now-60, digest, now-20)).fetchone()
            if count >= 40 or (minute or 0) >= 6 or now-(last or 0) < 2 or duplicate:
                raise Reject(429, "budget_or_duplicate")
            db.execute("INSERT INTO calls VALUES (?,?)", (now, digest))


async def parse(reader, port):
    headers = (await reader.readuntil(b"\r\n\r\n")).decode("ascii").split("\r\n")
    method, path, version = headers[0].split(" ")
    if version not in ("HTTP/1.1", "HTTP/1.0"):
        raise Reject(400, "version")
    h = {}
    for line in headers[1:-2]:
        k, v = line.split(":", 1)
        k = k.lower()
        if k in h or not re.fullmatch("[a-z0-9-]+", k):
            raise Reject(400, "headers")
        h[k] = v.strip()
    if (h.get("host") != f"127.0.0.1:{port}"
            or {"origin", "transfer-encoding", "authorization", "expect"} & h.keys()):
        raise Reject(403, "local_only")
    if method == "GET" and path == "/health":
        return None, None
    if method != "POST" or path != "/v1/chat/completions":
        raise Reject(404, "unsupported")
    if h.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise Reject(415, "json_required")
    uid = h.get("x-grok-conv-id", "")
    if not ROUTE.fullmatch(uid):
        raise Reject(403, "missing_route")
    size = h.get("content-length", "")
    if not re.fullmatch("[0-9]{1,7}", size) or int(size) > 160000:
        raise Reject(413, "length")
    return uid, validate(loads((await reader.readexactly(int(size))).decode("utf-8")))


class Continuity:
    """An optional local record of recent dialogue. Never persist executable actions."""
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS replies(route TEXT PRIMARY KEY, speech TEXT)")

    def previous(self, uid):
        row = self.db.execute("SELECT speech FROM replies WHERE route=?", (uid,)).fetchone()
        return json.loads(row[0]) if row else []

    def save(self, uid, content):
        speech = json.loads(content)["message"]
        if speech:
            updated = (self.previous(uid) + [speech])[-3:]
            with self.db as db:
                db.execute("INSERT OR REPLACE INTO replies VALUES (?,?)", (uid, json.dumps(updated)))


class Server:
    def __init__(self, roster=None, budget=None, timeout=70, discover=False, history=None):
        self.roster, self.budget, self.timeout = roster, budget, timeout
        self.mode = "discover" if discover else ("mock" if roster is None else "live")
        self.discover, self.history = discover, history
        self.busy = False
        self.clients = set()
        self.closing = False
        self.port = PORT

    async def turn(self, uid, messages, reader):
        if self.mode != "live":
            if self.discover:
                print("Local discovery:", uid, flush=True)
            return decision(MOCK), {"model": "mock"}
        if uid not in self.roster:
            raise Reject(403, "unbound")
        if self.busy:
            raise Reject(429, "busy")
        self.budget.reserve(uid, messages)
        profile = self.roster[uid].copy()
        history_key = profile["backend"] + ":" + uid
        if self.history:
            profile["recent"] = self.history.previous(history_key)
        self.busy = True
        process = asyncio.create_task(providers.run(profile, messages))
        disconnect = asyncio.create_task(reader.read(1))
        try:
            done, _ = await asyncio.wait([process, disconnect], timeout=self.timeout,
                                         return_when=asyncio.FIRST_COMPLETED)
            if disconnect in done:
                raise Reject(499, "cancelled")
            if process not in done:
                raise Reject(504, "timeout")
            raw, info = process.result()
            content = decision(raw)
            if self.history:
                self.history.save(history_key, content)
            return content, info
        finally:
            for task in (process, disconnect):
                task.cancel()
            await asyncio.gather(process, disconnect, return_exceptions=True)
            self.busy = False

    async def handle(self, reader, writer):
        if self.closing or len(self.clients) >= 12:
            writer.close()
            return
        task = asyncio.current_task()
        self.clients.add(task)
        t0 = time.monotonic()
        info = {}
        status = 200
        try:
            try:
                try:
                    uid, messages = await asyncio.wait_for(parse(reader, self.port), 5)
                except (ValueError, RecursionError, asyncio.LimitOverrunError,
                        asyncio.IncompleteReadError, asyncio.TimeoutError):
                    raise Reject(400, "bad_request") from None
                if uid:
                    content, info = await self.turn(uid, messages, reader)
                    out = envelope(content)
                else:
                    out = {"mode": self.mode}
            except Reject as exc:
                info["error"] = exc.code
                status, out = exc.status, {"error": {"message": exc.code}}
            except Exception:
                status, out = 502, {"error": {"message": "backend_failure"}}
            info.update(status=status, ms=round(1000*(time.monotonic()-t0)))
            print(json.dumps(info), flush=True)
            body = json.dumps(out).encode()
            writer.write((f"HTTP/1.1 {status} Response\r\nContent-Type: application/json\r\n"
                          f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode()+body)
            await asyncio.wait_for(writer.drain(), 2)
        except (OSError, asyncio.TimeoutError):
            pass
        finally:
            writer.close()
            self.clients.discard(task)

    async def start(self, port=PORT):
        self.listener = await asyncio.start_server(self.handle, "127.0.0.1", port,
                                                    limit=16384, backlog=12)
        self.port = self.listener.sockets[0].getsockname()[1]

    async def stop(self):
        self.closing = True
        self.listener.close()
        for task in list(self.clients):
            task.cancel()
        await asyncio.gather(*self.clients, return_exceptions=True)
        await self.listener.wait_closed()


async def serve(server, minutes):
    await server.start()
    print(f"{server.mode} http://127.0.0.1:{server.port} ({minutes} min)", flush=True)
    stop = asyncio.Event()
    if sys.platform != "win32":
        for sig in (signal.SIGINT, signal.SIGTERM):
            asyncio.get_running_loop().add_signal_handler(sig, stop.set)
    try:
        await asyncio.wait_for(stop.wait(), minutes*60)
    except asyncio.TimeoutError:
        pass
    finally:
        await server.stop()


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--mock", action="store_true")
    mode.add_argument("--discover", action="store_true")
    mode.add_argument("--bind", nargs=2, metavar=("BACKEND", "UUID"))
    mode.add_argument("--live", action="store_true")
    parser.add_argument("--world", default="default")
    parser.add_argument("--minutes", type=int, default=30)
    parser.add_argument("--remember", action="store_true", help="keep up to three replies per world and UUID")
    args = parser.parse_args()
    if args.remember and not args.live:
        parser.error("--remember requires --live")
    if not 1 <= args.minutes <= 120 or not re.fullmatch("[a-z0-9_-]{1,40}", args.world):
        parser.error("expected 1..120 minutes and a local world label")
    context = nullcontext()
    if args.live or args.bind:
        if sys.platform != "darwin":
            parser.error("live CLI host requires Mac")
        os.umask(0o077)
        STATE.mkdir(exist_ok=True)
        path = STATE / (args.world + ".json")
        if args.bind:
            bind(path, *args.bind)
            return
        roster = profiles(path)
        if not roster:
            parser.error("discover and bind this world's UUIDs first")
        history = Continuity(STATE/(args.world + ".history.sqlite")) if args.remember else None
        server = Server(roster, Budget(STATE/"usage.sqlite"), history=history)
        if any(p["backend"] == "sonnet" for p in roster.values()):
            context = cage_session()
    else:
        server = Server(discover=args.discover)
    with context:
        asyncio.run(serve(server, args.minutes))


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
