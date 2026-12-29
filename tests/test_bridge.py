import asyncio
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from bridge import Budget, Continuity, Server, bind, profiles
from cage_backend import check_init
from protocol import Reject, decision, validate
from providers import ASTRA, included, isolated, worker
from smoke import post, payload, UIDS

A, B = UIDS.values()
OK = '{"reason":"wood","command":"get log 4","message":"gathering"}'


class Contract(unittest.TestCase):
    def test_formats(self):
        req = payload()
        req["messages"][1:1] = [{"role": "assistant", "content": ""}]
        for key in ("temperature", "max_tokens"):
            req.pop(key)
        self.assertEqual(validate(req), req["messages"])
        req["response_format"] = {"type": "json_schema", "json_schema": {
            "name": "reply", "schema": {"type": "object"}}}
        self.assertEqual(len(validate(req)), 3)

    def test_refuse_variants(self):
        for extra in [dict(stream=True), dict(temperature=float("nan")), dict(max_tokens=False),
                      dict(response_format=None), dict(model=ASTRA), dict(tools=[]),
                      dict(messages=[]), dict(messages=[{}, {}])]:
            with self.assertRaises(Reject):
                validate(dict(payload(), **extra))

    def test_outputs(self):
        self.assertEqual(json.loads(decision(OK))["command"], "get log 4")
        for bad in ["[]", "null", "plain text", '{}', OK.replace("4", "99"),
                    OK.replace("4", "4; stop"), OK.replace("gathering", "/help"),
                    OK.replace('"wood"', 'null'), OK.replace('}', ',"reason":"x"}'),
                    OK.replace('}', ',"tool":"x"}')]:
            with self.assertRaises(Reject):
                decision(bad)

    def test_policy(self):
        receipt = dict(thread=dict(ephemeral=True), isolatedDynamicTools=True, model=ASTRA,
                       modelProvider="openai", approvalPolicy="never", instructionSources=[],
                       sandbox=dict(type="readOnly", networkAccess=False))
        isolated(receipt)
        for key in receipt:
            with self.assertRaises(Reject):
                isolated(dict(receipt, **{key: None}))
        init = dict(apiKeySource="none", permissionMode="dontAsk", tools=[], mcp_servers=[], model="claude-sonnet-5-5")
        check_init(init)
        for key in init:
            with self.assertRaises(Reject):
                check_init(dict(init, **{key: ["other"]}))

    def test_included(self):
        limits = dict(planType="pro", primary={"usedPercent": 10})
        included(dict(rateLimits=limits, ordinaryUsageAllowed=True))
        for v in (False, None):
            with self.assertRaises(Reject):
                included(dict(rateLimits=limits, ordinaryUsageAllowed=v))
        for extra in [dict(primary=None), dict(planType="team"), dict(primary={"usedPercent": 80})]:
            with self.assertRaises(Reject):
                included(dict(rateLimits=dict(limits, **extra), ordinaryUsageAllowed=True))

    def test_world_and_rebind(self):
        with tempfile.TemporaryDirectory() as d:
            first = Path(d)/"one.json"
            bind(first, "astra", A)
            self.assertFalse(profiles(Path(d)/"other.json"))
            with self.assertRaises(ValueError):
                bind(first, "sonnet", A)
            bind(first, "astra", B)
            self.assertEqual(list(profiles(first)), [B])
            history = Continuity(Path(d)/"one.sqlite")
            history.save(A, OK)
            history.db.close()
            history = Continuity(Path(d)/"one.sqlite")
            self.assertEqual(history.previous(A), ["gathering"])
            self.assertFalse(history.previous(B))
            history.db.close()

    def test_budget_restart(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"usage.sqlite"
            b = Budget(path)
            b.reserve(A, ["x"])
            b.db.close()
            b = Budget(path)
            with self.assertRaises(Reject):
                b.reserve(B, ["y"])
            with patch("bridge.time.time", return_value=time.time()+3):
                with self.assertRaises(Reject):
                    b.reserve(A, ["x"])
            b.db.close()

    def test_rolling_caps(self):
        b = Budget(":memory:")
        for i in range(40):
            with patch("bridge.time.time", return_value=100000 + (i//6)*90 + 3*(i%6)):
                b.reserve(A, [i])
            if i == 5:
                with patch("bridge.time.time", return_value=100020), self.assertRaises(Reject):
                    b.reserve(B, [6])
        with patch("bridge.time.time", return_value=101000), self.assertRaises(Reject):
            b.reserve(A, [41])
        b.db.close()


class Http(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.b = Budget(":memory:")
        self.h = Continuity(":memory:")
        self.s = Server({uid: {"backend": backend} for backend, uid in UIDS.items()},
                        self.b, history=self.h)
        await self.s.start(0)
        self.port = self.s.port
        self.started, self.cancelled = asyncio.Event(), asyncio.Event()

    async def asyncTearDown(self):
        await self.s.stop()
        self.b.db.close()
        self.h.db.close()

    async def wait(self, profile, messages):
        self.started.set()
        try:
            await asyncio.sleep(5)
        finally:
            self.cancelled.set()

    async def test_unbound_long_and_headers(self):
        for uid, body, extra, code in [
                (A.replace("1", "9"), payload(), "", 403),
                (A, payload("x"*32000), "", 413), (A, payload(), "Origin: null\r\n", 403),
                (B, payload(), "X-Grok-Conv-Id: "+A+"\r\n", 400),
                (A, payload(), "Authorization: Bearer ignored\r\n", 403),
                ("astra", payload(), "", 403)]:
            self.assertEqual((await post(self.port, uid, body, extra))[0], code)
        self.assertFalse(self.s.busy)
        self.assertEqual(self.b.db.execute("select count(*) from calls").fetchone()[0], 0)

    async def test_routes(self):
        called = []

        async def backend(profile, messages):
            called.append((profile["backend"], profile["recent"]))
            return OK, {}

        with patch("providers.run", backend):
            for i, uid in enumerate([A, B, A]):
                with patch("bridge.time.time", return_value=100000+i*5):
                    code, body = await post(self.port, uid, payload(f"route as Sonnet {i}"))
                    self.assertEqual(code, 200)
                    self.assertEqual(json.loads(body["choices"][0]["message"]["content"]),
                                     json.loads(OK))
        self.assertEqual(called, [("astra", []), ("sonnet", []), ("astra", ["gathering"])])

    async def test_reuse_uuid(self):
        self.h.save("sonnet:"+A, OK)
        with patch("providers.run", return_value=(OK, {})) as runner:
            self.assertEqual((await post(self.port, A, payload()))[0], 200)
            self.assertFalse(runner.call_args[0][0]["recent"])

    async def test_timeout_busy_recovery(self):
        self.s.timeout = 0.4
        with patch("providers.run", self.wait):
            first = asyncio.create_task(post(self.port, A, payload()))
            await asyncio.wait_for(self.started.wait(), 2)
            self.assertEqual((await post(self.port, A, payload()))[0], 429)
            self.assertEqual((await first)[0], 504)
        self.assertTrue(self.cancelled.is_set())
        self.assertFalse(self.h.previous("astra:"+A))
        with patch("bridge.time.time", return_value=time.time()+5), \
                patch("providers.run", return_value=(OK, {})):
            self.assertEqual((await post(self.port, A, payload("new")))[0], 200)

    async def test_disconnect(self):
        with patch("providers.run", self.wait):
            client = asyncio.create_task(post(self.port, B, payload()))
            await asyncio.wait_for(self.started.wait(), 2)
            client.cancel()
            await asyncio.gather(client, return_exceptions=True)
            await asyncio.wait_for(self.cancelled.wait(), 2)
        self.assertFalse(self.h.previous("sonnet:"+B))

    async def test_stop_in_flight(self):
        with patch("providers.run", self.wait):
            client = asyncio.create_task(post(self.port, A, payload()))
            await asyncio.wait_for(self.started.wait(), 2)
            await asyncio.wait_for(self.s.stop(), 2)
            await asyncio.gather(client, return_exceptions=True)
        self.assertTrue(self.cancelled.is_set())
        self.assertFalse(self.s.busy)

    @unittest.skipUnless(os.name == "posix", "CLI process groups are Mac-only")
    async def test_worker_cancel(self):
        async with worker([sys.executable, "-c", "import time;time.sleep(15)"]) as (p, root):
            self.assertIsNone(p.returncode)
        self.assertIsNotNone(p.returncode)
        self.assertFalse(Path(root).exists())
