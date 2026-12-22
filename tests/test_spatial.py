"""空间状态追踪测试。"""

import unittest

from navigation import MotionState, SpatialTracker, VisionObject, VisionResult


class SpatialTrackerTest(unittest.TestCase):
    def test_turn_recorded(self):
        tracker = SpatialTracker()
        tracker.observe_motion(MotionState(1.0, "walking", heading_deg=0.0))
        tracker.observe_motion(MotionState(1.2, "turning", heading_deg=40.0, turning=True))
        snapshot = tracker.snapshot(1.2)
        self.assertEqual(snapshot.last_turn, "left")

    def test_turn_direction_right(self):
        tracker = SpatialTracker()
        tracker.observe_motion(MotionState(1.0, "walking", heading_deg=10.0))
        tracker.observe_motion(MotionState(1.2, "turning", heading_deg=-30.0, turning=True))
        self.assertEqual(tracker.snapshot(1.2).last_turn, "right")

    def test_free_space_decay(self):
        tracker = SpatialTracker(memory_seconds=1.0)
        tracker.observe_vision(
            VisionResult(1.0, free_space={"front": True, "left": True, "right": False})
        )
        snapshot = tracker.snapshot(1.5)
        self.assertTrue(snapshot.front_passable)
        self.assertTrue(snapshot.left_passable)
        self.assertFalse(snapshot.right_passable)
        self.assertIsNone(tracker.snapshot(2.5).front_passable)

    def test_obstacle_approaching(self):
        tracker = SpatialTracker()
        tracker.observe_vision(
            VisionResult(1.0, objects=(VisionObject("box", 0.9, "front", 2.0, "high"),))
        )
        tracker.observe_vision(
            VisionResult(1.4, objects=(VisionObject("box", 0.9, "front", 1.4, "high"),))
        )
        snapshot = tracker.snapshot(1.4)
        self.assertTrue(snapshot.obstacle_approaching)
        self.assertIsNotNone(snapshot.recent_obstacle)

    def test_junction_inferred_from_free_space(self):
        tracker = SpatialTracker()
        tracker.observe_vision(
            VisionResult(1.0, free_space={"front": False, "left": True, "right": True})
        )
        self.assertEqual(tracker.snapshot(1.0).zone, "junction")

    def test_zone_stairs(self):
        tracker = SpatialTracker()
        tracker.observe_vision(
            VisionResult(1.0, objects=(VisionObject("stairs", 0.9, "front", 2.0, "critical"),))
        )
        self.assertEqual(tracker.snapshot(1.0).zone, "stairs")

    def test_time_to_collision(self):
        tracker = SpatialTracker()
        tracker.observe_vision(
            VisionResult(1.0, objects=(VisionObject("box", 0.9, "front", 2.0, "normal"),))
        )
        tracker.observe_vision(
            VisionResult(2.0, objects=(VisionObject("box", 0.9, "front", 1.0, "normal"),))
        )
        snapshot = tracker.snapshot(2.0)
        self.assertAlmostEqual(snapshot.closing_speed_m_s, 1.0, delta=1e-6)
        self.assertAlmostEqual(snapshot.time_to_collision_s, 1.0, delta=1e-6)

    def test_receding_has_no_ttc(self):
        tracker = SpatialTracker()
        tracker.observe_vision(
            VisionResult(1.0, objects=(VisionObject("box", 0.9, "front", 1.0, "normal"),))
        )
        tracker.observe_vision(
            VisionResult(2.0, objects=(VisionObject("box", 0.9, "front", 2.0, "normal"),))
        )
        snapshot = tracker.snapshot(2.0)
        self.assertLess(snapshot.closing_speed_m_s, 0.0)
        self.assertIsNone(snapshot.time_to_collision_s)


if __name__ == "__main__":
    unittest.main()
