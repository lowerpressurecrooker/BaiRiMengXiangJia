"""路径点断点恢复测试。"""

import unittest

from navigation import DecisionEngine, NavigationCore, VisionResult
from tests.support import walk_samples


class DecisionPersistenceTest(unittest.TestCase):
    def test_to_dict_restore_round_trip(self):
        engine = DecisionEngine()
        engine.set_path([(0.0, 10.0), (0.0, 20.0)])
        engine.waypoint_index = 1
        data = engine.to_dict()

        restored = DecisionEngine()
        restored.restore(data)
        self.assertEqual(restored.waypoints, [(0.0, 10.0), (0.0, 20.0)])
        self.assertEqual(restored.waypoint_index, 1)
        self.assertEqual(restored.goal, (0.0, 20.0))

    def test_restore_single_goal(self):
        engine = DecisionEngine()
        engine.set_goal(5.0, 5.0)
        data = engine.to_dict()
        restored = DecisionEngine()
        restored.restore(data)
        self.assertEqual(restored.goal, (5.0, 5.0))


class CoreResumeTest(unittest.TestCase):
    def test_export_import_preserves_progress_and_pose(self):
        core = NavigationCore.create()
        core.set_path([(0.0, 10.0), (0.0, 20.0)])
        timestamp = 1.0
        for sample in walk_samples(1.0, 6.0, heading=0.0):
            core.on_sensor_sample(sample)
            timestamp = sample.timestamp
        interface = core.on_vision_result(VisionResult(timestamp, objects=()))
        self.assertEqual(interface.waypoints_total, 2)
        self.assertEqual(interface.waypoint_index, 0)

        state = core.export_state()
        restarted = NavigationCore.create()
        restarted.import_state(state)

        self.assertEqual(restarted.decision.waypoint_index, core.decision.waypoint_index)
        self.assertEqual(restarted.decision.waypoints, core.decision.waypoints)
        self.assertAlmostEqual(restarted.pose.x, core.pose.x, delta=1e-6)
        self.assertAlmostEqual(restarted.pose.y, core.pose.y, delta=1e-6)

    def test_resume_then_continue_navigation(self):
        core = NavigationCore.create()
        core.set_path([(0.0, 10.0)])
        timestamp = 1.0
        for sample in walk_samples(1.0, 6.0, heading=0.0):
            core.on_sensor_sample(sample)
            timestamp = sample.timestamp
        core.on_vision_result(VisionResult(timestamp, objects=()))

        restarted = NavigationCore.create()
        restarted.import_state(core.export_state())
        for sample in walk_samples(timestamp, 3.0, heading=0.0):
            restarted.on_sensor_sample(sample)
            timestamp = sample.timestamp
        interface = restarted.on_vision_result(VisionResult(timestamp, objects=()))
        self.assertEqual(interface.state, "navigating")
        self.assertIsNotNone(interface.distance_to_goal_m)


if __name__ == "__main__":
    unittest.main()
