"""导航决策测试。"""

import unittest

from navigation import MotionState, NavigationPlanner, VisionObject, VisionResult

WALK = MotionState(1.0, "walking")
STILL = MotionState(1.0, "stationary")


def obstacle_vision(timestamp: float, **free) -> VisionResult:
    return VisionResult(
        timestamp,
        objects=(VisionObject("box", 0.9, "front", 1.5, "high"),),
        free_space={"front": False, "left": True, "right": False} | free,
    )


class PlannerTest(unittest.TestCase):
    def test_avoid_left_with_direction_distance_action(self):
        planner = NavigationPlanner()
        event = planner.update(obstacle_vision(1.0), WALK)
        self.assertEqual(event.action, "左前方绕行")
        self.assertEqual(event.direction, "front")
        self.assertEqual(event.distance_m, 1.5)

    def test_avoid_right_when_left_blocked(self):
        planner = NavigationPlanner()
        event = planner.update(obstacle_vision(1.0, left=False, right=True), WALK)
        self.assertEqual(event.action, "右前方绕行")

    def test_glass_door_action(self):
        planner = NavigationPlanner()
        event = planner.update(
            VisionResult(1.0, objects=(VisionObject("glass_door", 0.9, "front", 2.0, "normal"),)),
            WALK,
        )
        self.assertEqual(event.action, "注意玻璃门")
        self.assertEqual(event.priority, "high")

    def test_stairs_action(self):
        planner = NavigationPlanner()
        event = planner.update(
            VisionResult(1.0, objects=(VisionObject("stairs", 0.9, "front", 2.0, "normal"),)),
            WALK,
        )
        self.assertEqual(event.action, "抬脚")
        self.assertEqual(event.priority, "critical")

    def test_close_obstacle_no_side_stop(self):
        planner = NavigationPlanner()
        event = planner.update(
            VisionResult(
                1.0,
                objects=(VisionObject("box", 0.9, "front", 0.5, "high"),),
                free_space={"front": False, "left": False, "right": False},
            ),
            WALK,
        )
        self.assertEqual(event.action, "停下")
        self.assertEqual(event.priority, "critical")

    def test_turning_suppressed(self):
        planner = NavigationPlanner()
        event = planner.update(
            VisionResult(
                1.0,
                objects=(VisionObject("box", 0.9, "front", 1.0, "high"),),
                free_space={"left": True, "right": True},
            ),
            MotionState(1.0, "turning", turning=True),
        )
        self.assertIsNone(event)

    def test_fall_is_critical(self):
        planner = NavigationPlanner()
        event = planner.update(
            VisionResult(1.0, objects=()),
            MotionState(1.0, "walking", fall_suspected=True),
        )
        self.assertEqual(event.priority, "critical")
        self.assertEqual(event.action, "停下")

    def test_stationary_filters_low_confidence(self):
        planner = NavigationPlanner()
        event = planner.update(
            VisionResult(
                1.0,
                objects=(VisionObject("box", 0.5, "front", 1.5, "normal"),),
                free_space={"left": True},
            ),
            STILL,
        )
        self.assertIsNone(event)

    def test_retention_on_miss(self):
        planner = NavigationPlanner()
        self.assertIsNotNone(planner.update(obstacle_vision(1.0), WALK))
        maintained = planner.update(
            VisionResult(3.5, objects=(), free_space={"front": False, "left": True, "right": False}),
            MotionState(3.5, "walking"),
        )
        self.assertIsNotNone(maintained)
        self.assertIn("maintained", maintained.reason)

    def test_repeat_suppressed(self):
        planner = NavigationPlanner()
        self.assertIsNotNone(planner.update(obstacle_vision(1.0), WALK))
        second = planner.update(obstacle_vision(1.5), MotionState(1.5, "walking"))
        self.assertIsNone(second)

    def test_repeat_allowed_after_window(self):
        planner = NavigationPlanner()
        self.assertIsNotNone(planner.update(obstacle_vision(1.0), WALK))
        later = planner.update(obstacle_vision(4.5), MotionState(4.5, "walking"))
        self.assertIsNotNone(later)

    def test_ttc_escalates_priority(self):
        planner = NavigationPlanner()
        first = planner.update(
            VisionResult(
                1.0,
                objects=(VisionObject("box", 0.9, "front", 2.0, "normal"),),
                free_space={"front": True, "left": False, "right": False},
            ),
            WALK,
        )
        self.assertEqual(first.priority, "normal")
        second = planner.update(
            VisionResult(
                2.0,
                objects=(VisionObject("box", 0.9, "front", 1.0, "normal"),),
                free_space={"front": True, "left": True, "right": False},
            ),
            MotionState(2.0, "walking"),
        )
        self.assertEqual(second.priority, "critical")


if __name__ == "__main__":
    unittest.main()
