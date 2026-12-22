"""统一配置测试。"""

import json
import tempfile
import unittest
from pathlib import Path

from navigation import (
    MotionConfig,
    NavigationConfig,
    NavigationCore,
    PlannerConfig,
)


class ConfigRoundTripTest(unittest.TestCase):
    def test_defaults_match_components(self):
        config = NavigationConfig()
        estimator = config.create_estimator()
        self.assertEqual(estimator.window_size, config.motion.window_size)
        self.assertEqual(estimator.walking_threshold, config.motion.walking_threshold)

        planner = config.create_planner()
        self.assertEqual(planner.repeat_seconds, config.planner.repeat_seconds)
        self.assertEqual(planner.tracker.memory_seconds, config.spatial.memory_seconds)
        self.assertEqual(planner.gate.switch_guard_s, config.announce.switch_guard_s)

    def test_to_dict_from_dict_round_trip(self):
        config = NavigationConfig(planner=PlannerConfig(repeat_seconds=9.0))
        data = config.to_dict()
        restored = NavigationConfig.from_dict(data)
        self.assertEqual(restored.planner.repeat_seconds, 9.0)

    def test_save_and_load(self):
        config = NavigationConfig(motion=MotionConfig(walking_threshold=1.4))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            config.save(path)
            loaded = NavigationConfig.load(path)
        self.assertEqual(loaded.motion.walking_threshold, 1.4)

    def test_unknown_keys_ignored(self):
        config = NavigationConfig.from_dict(
            {"motion": {"walking_threshold": 1.1, "unknown_key": 5}, "extra": {}}
        )
        self.assertEqual(config.motion.walking_threshold, 1.1)


class CalibrationLoadTest(unittest.TestCase):
    def test_from_calibration_reads_flat_json(self):
        flat = {
            "walking_threshold": 1.05,
            "turning_threshold_deg_s": 42.0,
            "stair_step_threshold": 2.4,
            "fall_impact_threshold": 23.0,
        }
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "thresholds.json"
            path.write_text(json.dumps(flat), encoding="utf-8")
            config = NavigationConfig.from_calibration(path)

        self.assertEqual(config.motion.walking_threshold, 1.05)
        self.assertEqual(config.motion.turning_threshold_deg_s, 42.0)
        self.assertEqual(config.motion.stair_step_threshold, 2.4)


class ApplyCoreTest(unittest.TestCase):
    def test_apply_core_sets_all_components(self):
        config = NavigationConfig(
            motion=MotionConfig(walking_threshold=1.3),
            planner=PlannerConfig(repeat_seconds=5.0),
        )
        core = NavigationCore.create()
        config.apply_core(core)

        self.assertEqual(core.motion_estimator.walking_threshold, 1.3)
        self.assertEqual(core.decision.planner.repeat_seconds, 5.0)
        self.assertEqual(
            core.decision.planner.tracker.memory_seconds, config.spatial.memory_seconds
        )
        self.assertEqual(
            core.decision.planner.gate.switch_guard_s, config.announce.switch_guard_s
        )


if __name__ == "__main__":
    unittest.main()
