from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from types import SimpleNamespace
import asyncio
import json
import tempfile
import time
import unittest

spec = spec_from_file_location("PopTrackerMap", Path(__file__).resolve().parents[1] / "PopTrackerMap.py")
feed = module_from_spec(spec)
spec.loader.exec_module(feed)


class MapTests(unittest.TestCase):
    def test_complete_only(self):
        rows = [{"id":i, "state":i} for i in range(1,5)]
        active = set(range(1,6))
        s = feed.status(active, {5}, rows, 7, True)
        self.assertEqual((s["ids"], s["glitched"], s["unknown"]), ([1], [2], [3]))
        for subset, trusted in ((rows[:-1], True), (rows, False), (rows[:3]+rows[:1], True)):
            self.assertEqual(feed.status(active, {5}, subset, 7, trusted)["valid"], 0)

    def test_scene_and_room_are_independent(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)/"logs"/"Ship of Harkinian.log"
            p.parent.mkdir()
            p.write_bytes(b"Room Init - curRoom.num: 0x3\nScene Init - sceneNum: 0x5, entranceIndex: 0x4")
            previous = feed.location(p)
            self.assertEqual(previous[1:], (5, 3))
            with p.open("ab") as f:
                f.write(b"\nRoom Init - curRoom.num: 0x12\n")
            self.assertEqual(feed.location(p, previous)[1:], (5, 18))
            self.assertIsNone(feed.location(p.with_name("anything.log")))

    def test_opt_in(self):
        async def check(path):
            sends = []
            async def send(msgs):
                sends.extend(msgs)
            ctx = SimpleNamespace(slot=3, auth="test", server_seed_name="abc", server_address="ws://localhost:47891", send_msgs=send)
            m = feed.MapFeed(ctx, path)
            self.assertIsNone(m.config())
            cfg = dict(endpoint=feed.endpoint("localhost:47891"),slot="other",expires=time.time()+60)
            path.write_text(json.dumps(cfg))
            self.assertIsNone(m.config())
            cfg["slot"]="test"
            path.write_text(json.dumps(cfg))
            m.publish({8}, set(), [{"id":8, "state":1}], 2, True)
            try:
                await asyncio.sleep(1.3)
                self.assertEqual(len(sends), 1)
                self.assertEqual((sends[0]["cmd"], sends[0]["slots"]), ("Bounce", [3]))
                self.assertEqual(sends[0]["data"]["ids"], [8])
            finally:
                m.close()
        with tempfile.TemporaryDirectory() as tmp:
            asyncio.run(check(Path(tmp)/"test.json"))


if __name__=="__main__":
    unittest.main()
