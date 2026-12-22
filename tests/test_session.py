"""会话记录器测试。"""

import json
import tempfile
import unittest
from pathlib import Path

from navigation import (
    NavigationCore,
    SessionRecorder,
    VisionObject,
    VisionResult,
    vision_summary,
)
from tests.support import walk_samples


class VisionSummaryTest(unittest.TestCase):
    def test_summary_is_serializable(self):
        result = VisionResult(
            1.0,
            objects=(VisionObject("box", 0.9, "front", 1.5, "high"),),
            free_space={"left": True, "front": False},
        )
        summary = vision_summary(result)
        json.dumps(summary)
        self.assertEqual(summary["objects"][0]["type"], "box")
        self.assertTrue(summary["free_space"]["left"])


class SessionRecorderTest(unittest.TestCase):
    def test_records_interface_and_query(self):
        recorder = SessionRecorder()
        core = NavigationCore.create(recorder)
        timestamp = 1.0
        for sample in walk_samples(1.0, 4.0, heading=0.0):
            core.on_sensor_sample(sample)
            timestamp = sample.timestamp
        core.on_vision_result(
            VisionResult(
                timestamp,
                objects=(VisionObject("box", 0.92, "front", 1.5, "high"),),
                free_space={"front": False, "left": True, "right": False},
            )
        )
        core.answer_query("左边能走吗")

        kinds = [entry.kind for entry in recorder.entries]
        self.assertEqual(kinds, ["interface", "query"])
        self.assertEqual(len(recorder), 2)

    def test_save_and_load_round_trip(self):
        recorder = SessionRecorder()
        recorder.record("interface", 1.0, {"interface": {"action": "直行"}})
        recorder.record("query", 2.0, {"query": "停", "response": {"text": "已暂停"}})

        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "session.json"
            recorder.save(path)
            loaded = SessionRecorder.load(path)

        self.assertEqual(len(loaded), 2)
        self.assertEqual(loaded.entries[0].kind, "interface")
        self.assertEqual(loaded.entries[1].data["query"], "停")
        self.assertEqual(loaded.started_at, 1.0)

    def test_to_json_is_utf8_readable(self):
        recorder = SessionRecorder()
        recorder.record("query", 1.0, {"query": "左边能走吗"})
        text = recorder.to_json()
        self.assertIn("左边能走吗", text)

    def test_replay_calls_handler_for_every_entry(self):
        recorder = SessionRecorder()
        recorder.record("interface", 1.0, {})
        recorder.record("query", 2.0, {})
        seen = []
        recorder.replay(lambda entry: seen.append(entry.kind))
        self.assertEqual(seen, ["interface", "query"])

    def test_clear(self):
        recorder = SessionRecorder()
        recorder.record("interface", 1.0, {})
        recorder.clear()
        self.assertEqual(len(recorder), 0)
        self.assertIsNone(recorder.started_at)


if __name__ == "__main__":
    unittest.main()
