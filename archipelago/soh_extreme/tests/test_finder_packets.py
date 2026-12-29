"""Run under Archipelago with the SOH-EXTREME APWorld installed."""
import asyncio
import base64
import json
import unittest
from unittest.mock import AsyncMock

try:
    from worlds.soh_extreme import TrackerClient, TrackerMirror, TrackerWorker
except ModuleNotFoundError as exc:
    if exc.name not in ("worlds", "worlds.soh_extreme"):
        raise
    raise unittest.SkipTest("Requires Archipelago with SOH-EXTREME") from exc


class DummyClient:
    tags = set()


class TestFinderPackets(unittest.IsolatedAsyncioTestCase):
    async def test_large_seed(self):
        klass = TrackerClient.make_context_class(DummyClient)
        instance = object.__new__(klass)
        instance.slot = 1
        instance._mirror_sender = None
        instance.send_msgs = AsyncMock()
        nonce = "a" * 32
        rows = [dict(id=i, state=1 + i % 4, name=f"Dark World: Forest Temple MQ Test Pot {i} [Child]",
                     region="Forest Temple Entryway") for i in range(1, 14682)]
        options = dict(nonce=nonce, request=3, revision=4, slot=1, producer="native-test",
                       received=5, active=set(range(1, 14683)), checked={14682}, rows=rows,
                       live_shields=3, live_time=0, live_clock=0x4567, live_ammo=2,
                       live_ammo_owned=2, live_ammo_state=1)
        payload = TrackerMirror.encode_snapshot(**options, allow_parts=True)
        self.assertGreater(len(payload), 1048576)
        instance._enqueue_mirror(nonce, payload)
        await instance._mirror_sender
        blocks = []
        for sent in instance.send_msgs.await_args_list:
            packet, = sent.args[0]
            self.assertEqual(packet["slots"], [1])
            self.assertLess(len(json.dumps([packet]).encode()), 1048576)
            blocks.append(packet["data"])
        self.assertEqual({b["kind"] for b in blocks}, {"snapshot_part"})
        self.assertEqual(len({b["token"] for b in blocks}), 1)
        self.assertEqual([int(b["index"]) for b in blocks], list(range(len(blocks))))
        self.assertTrue(all(int(b["count"]) == len(blocks) for b in blocks))
        self.assertEqual("".join(b["payload"] for b in blocks), payload)
        legacy = TrackerMirror.encode_snapshot(**options)
        self.assertLessEqual(len(legacy), TrackerMirror.SINGLE_LIMIT)
        self.assertEqual(base64.b64decode(legacy).count(b" [Child]"), len(rows))
        instance.send_msgs.reset_mock()
        instance._enqueue_mirror(nonce, legacy)
        await instance._mirror_sender
        instance.send_msgs.assert_awaited_once()
        self.assertEqual(instance.send_msgs.await_args.args[0][0]["data"]["kind"], "snapshot")

    async def test_only_subscribed_game_receives_large_replies(self):
        klass = TrackerClient.make_context_class(DummyClient)
        ctx = object.__new__(klass)
        ctx.slot = 5
        ctx._managed_nonce = "a" * 32
        ctx._session_reply = True
        ctx._mirror_sender = None
        ctx.send_msgs = AsyncMock()
        ctx._enqueue_mirror(ctx._managed_nonce, "x" * (TrackerMirror.SINGLE_LIMIT + 1))
        await ctx._mirror_sender
        self.assertGreater(ctx.send_msgs.await_count, 1)
        for sent in ctx.send_msgs.await_args_list:
            packet, = sent.args[0]
            self.assertNotIn("slots", packet)
            self.assertEqual(packet["tags"], ["SOHExtremeReply" + ctx._managed_nonce])
        ctx._session_reply = False
        ctx._enqueue_mirror(ctx._managed_nonce, "small")
        await ctx._mirror_sender
        self.assertEqual(ctx.send_msgs.await_args.args[0][0]["slots"], [5])

    async def test_refresh_burst_uses_latest_state_and_cancels_on_reset(self):
        updates = []

        class Base(DummyClient):
            def updateTracker(self):
                updates.append(self._mirror_subscription)

            def _reset_tracker_generation(self):
                self._mirror_subscription = None

        ctx = TrackerWorker.make_managed_context(Base, {"nonce": "f" * 32})()
        ctx.exit_event = asyncio.Event()
        ctx._mirror_subscription = None
        ctx.updateTracker()
        self.assertIsNone(ctx._refresh_handle)
        for n in range(100):
            ctx._mirror_subscription = (ctx._managed_nonce, n)
            ctx.updateTracker()
        self.assertFalse(updates)
        await asyncio.sleep(0.12)
        self.assertEqual(updates, [(ctx._managed_nonce, 99)])
        ctx.updateTracker()
        ctx._reset_tracker_generation()
        ctx._mirror_subscription = (ctx._managed_nonce, 100)
        ctx.updateTracker()
        await asyncio.sleep(0.12)
        self.assertEqual(updates, [(ctx._managed_nonce, 99), (ctx._managed_nonce, 100)])

    async def test_retry_after_common_client_reset(self):
        klass = TrackerWorker.make_managed_context(DummyClient, {"slot_name": "test-player"})
        instance = object.__new__(klass)
        instance.send_connect = AsyncMock()
        for _ in range(2):
            instance.auth = None
            await instance.server_auth()
            self.assertEqual(instance.auth, "test-player")
        self.assertEqual(instance.send_connect.await_count, 2)

    def test_refresh_requires_empty_rows_and_newer_revision(self):
        settings = dict(nonce="c"*32, request=2, revision=7, slot=1, producer="native-test",
                        received=1, active=set(), checked=set(), rows=[], allow_parts=True, base_revision=6)
        raw = base64.b64decode(TrackerMirror.encode_snapshot(**settings))
        self.assertEqual(raw[:6], b"SEFH1\0")
        self.assertEqual(int.from_bytes(raw[6:14], "little"), 6)
        for invalid in (dict(active={1}), dict(base_revision=7), dict(allow_parts=False)):
            with self.assertRaises(ValueError):
                TrackerMirror.encode_snapshot(**(settings | invalid))

    def test_clock_boundaries(self):
        for before, after in ((0x3555, 0x3556), (0x4554, 0x4555), (0x4fff, 0x5000),
                              (0xb888, 0xb889), (0xc000, 0xc001), (0xd556, 0xd557), (0xdfff, 0xe000)):
            self.assertNotEqual(TrackerMirror.clock_window(before), TrackerMirror.clock_window(after))
        self.assertEqual(TrackerMirror.clock_window(0x8000), TrackerMirror.clock_window(0x8001))

