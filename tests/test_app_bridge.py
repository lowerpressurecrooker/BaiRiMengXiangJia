"""统一入口端到端测试。"""

import unittest

from navigation import (
    ImuSample,
    Landmark,
    LandmarkObservation,
    NavigationCore,
    VisionObject,
    VisionResult,
)
from tests.support import GRAVITY, walk_samples


def feed_walking(core: NavigationCore, start: float, seconds: float = 6.0) -> float:
    last = start
    for sample in walk_samples(start, seconds, heading=0.0):
        core.on_sensor_sample(sample)
        last = sample.timestamp
    return last


class NavigationCoreTest(unittest.TestCase):
    def test_no_interface_before_motion(self):
        core = NavigationCore.create()
        result = core.on_vision_result(
            VisionResult(1.0, objects=(VisionObject("box", 0.9, "front", 1.0, "high"),))
        )
        self.assertIsNone(result)

    def test_obstacle_through_unified_entry(self):
        core = NavigationCore.create()
        timestamp = feed_walking(core, 1.0)
        result = core.on_vision_result(
            VisionResult(
                timestamp,
                objects=(VisionObject("box", 0.92, "front", 1.5, "high"),),
                free_space={"front": False, "left": True, "right": False},
            )
        )
        self.assertIsNotNone(result)
        self.assertEqual(result.action, "左前方绕行")
        self.assertEqual(result.event, "obstacle_ahead")
        self.assertGreater(result.position.steps, 0)

    def test_landmark_reset_through_entry(self):
        core = NavigationCore.create()
        core.add_landmark(Landmark("door_a", 5.0, 0.0))
        timestamp = feed_walking(core, 1.0)
        pose = core.on_landmark_observations(
            (LandmarkObservation("door_a", 0.9, 5.0, "front", 0.0, timestamp),)
        )
        self.assertIsNotNone(pose)
        self.assertEqual(pose.source, "landmark")
        self.assertAlmostEqual(core.pose.x, 5.0, delta=1e-6)

    def test_goal_navigation_through_entry(self):
        core = NavigationCore.create()
        core.set_goal(0.0, 10.0)
        timestamp = feed_walking(core, 1.0)
        result = core.on_vision_result(VisionResult(timestamp, objects=()))
        self.assertEqual(result.state, "navigating")
        self.assertEqual(result.action, "直行")
        self.assertIsNotNone(result.distance_to_goal_m)

    def test_standing_still(self):
        core = NavigationCore.create()
        core.on_sensor_sample(ImuSample(1.0, 0.0, 0.0, GRAVITY, 0.0, 0.0))
        result = core.on_vision_result(VisionResult(1.0, objects=()))
        self.assertEqual(result.state, "idle")


if __name__ == "__main__":
    unittest.main()
