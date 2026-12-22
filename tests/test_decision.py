"""决策引擎状态机测试。"""

import unittest

from navigation import (
    DecisionEngine,
    MotionState,
    Pose,
    VisionObject,
    VisionResult,
)

WALK = MotionState(1.0, "walking")
POSE = Pose(1.0, 0.0, 0.0, 0.0)


class DecisionEngineTest(unittest.TestCase):
    def test_goal_straight_matches_direction_distance_action(self):
        engine = DecisionEngine()
        engine.set_goal(0.0, 10.0)
        result = engine.update(VisionResult(1.0, objects=()), WALK, POSE)
        self.assertEqual(result.state, "navigating")
        self.assertEqual(result.action, "直行")
        self.assertEqual(result.direction_to_goal, "front")
        self.assertAlmostEqual(result.distance_to_goal_m, 10.0, delta=1e-6)
        self.assertTrue(result.speak)

    def test_goal_turn_right(self):
        engine = DecisionEngine()
        engine.set_goal(10.0, 0.0)
        result = engine.update(VisionResult(1.0, objects=()), WALK, POSE)
        self.assertEqual(result.action, "向右")
        self.assertEqual(result.direction_to_goal, "right")

    def test_obstacle_takes_priority(self):
        engine = DecisionEngine()
        engine.set_goal(0.0, 10.0)
        vision = VisionResult(
            1.0, objects=(VisionObject("stairs", 0.9, "front", 2.0, "critical"),)
        )
        result = engine.update(vision, WALK, POSE)
        self.assertEqual(result.state, "avoiding")
        self.assertEqual(result.action, "抬脚")

    def test_arrival(self):
        engine = DecisionEngine()
        engine.set_goal(0.0, 0.5)
        result = engine.update(VisionResult(1.0, objects=()), WALK, POSE)
        self.assertEqual(result.state, "arrived")
        self.assertEqual(result.action, "到达目的地")

    def test_idle_without_goal(self):
        engine = DecisionEngine()
        result = engine.update(VisionResult(1.0, objects=()), WALK, POSE)
        self.assertEqual(result.state, "idle")
        self.assertFalse(result.speak)

    def test_guidance_dedup(self):
        engine = DecisionEngine()
        engine.set_goal(0.0, 10.0)
        first = engine.update(VisionResult(1.0, objects=()), WALK, POSE)
        second = engine.update(
            VisionResult(1.5, objects=()), MotionState(1.5, "walking"), POSE
        )
        self.assertTrue(first.speak)
        self.assertFalse(second.speak)

    def test_waypoints_advance_on_arrival(self):
        engine = DecisionEngine()
        engine.set_path([(0.0, 0.5), (0.0, 10.0)])
        result = engine.update(VisionResult(1.0, objects=()), WALK, POSE)
        self.assertEqual(engine.waypoint_index, 1)
        self.assertEqual(result.state, "navigating")
        self.assertAlmostEqual(result.distance_to_goal_m, 10.0, delta=1e-6)

    def test_final_waypoint_arrival(self):
        engine = DecisionEngine()
        engine.set_path([(0.0, 0.5), (0.5, 0.0)])
        result = engine.update(VisionResult(1.0, objects=()), WALK, POSE)
        self.assertEqual(result.state, "arrived")


if __name__ == "__main__":
    unittest.main()
