"""上下台阶与连续障碍分段状态机测试。"""

import unittest

from navigation import (
    MotionState,
    NavigationPlanner,
    NavigationSegmenter,
    SpatialState,
    VisionObject,
    VisionResult,
)


def stairs(time: float) -> tuple[MotionState, SpatialState]:
    return MotionState(time, "stairs"), SpatialState(time, zone="stairs")


def walk(time: float) -> tuple[MotionState, SpatialState]:
    return MotionState(time, "walking"), SpatialState(time)


class StairsSegmentTest(unittest.TestCase):
    def test_stairs_start_then_end(self):
        segmenter = NavigationSegmenter(exit_gap_s=1.0)
        motion, spatial = stairs(1.0)
        start = segmenter.update(motion, spatial, False, 1.0)
        self.assertIsNotNone(start)
        self.assertEqual(start.event, "stairs_start")
        self.assertEqual(start.action, "抬脚")

        self.assertIsNone(
            segmenter.update(*stairs(1.2), False, 1.2)
        )
        # 空档小于 gap，不结束。
        self.assertIsNone(segmenter.update(*walk(1.5), False, 1.5))
        # 空档超过 gap，台阶结束。
        end = segmenter.update(*walk(2.5), False, 2.5)
        self.assertIsNotNone(end)
        self.assertEqual(end.event, "stairs_end")
        self.assertEqual(segmenter.mode, "idle")


class ObstacleSegmentTest(unittest.TestCase):
    def test_obstacle_run_clear(self):
        segmenter = NavigationSegmenter(exit_gap_s=1.0)
        self.assertIsNone(segmenter.update(*walk(1.0), True, 1.0))
        self.assertEqual(segmenter.mode, "obstacle")
        self.assertIsNone(segmenter.update(*walk(1.5), True, 1.5))
        cleared = segmenter.update(*walk(3.0), False, 3.0)
        self.assertIsNotNone(cleared)
        self.assertEqual(cleared.event, "clear")


class PlannerIntegrationTest(unittest.TestCase):
    def test_clear_after_obstacle_when_segmenter_enabled(self):
        planner = NavigationPlanner()
        planner.segmenter = NavigationSegmenter(exit_gap_s=0.5)
        first = planner.update(
            VisionResult(
                1.0,
                objects=(VisionObject("box", 0.9, "front", 1.5, "high"),),
                free_space={"front": False, "left": True, "right": False},
            ),
            MotionState(1.0, "walking"),
        )
        self.assertIsNotNone(first)
        cleared = planner.update(
            VisionResult(5.0, objects=(), free_space={"front": True}),
            MotionState(5.0, "walking"),
        )
        self.assertIsNotNone(cleared)
        self.assertEqual(cleared.event, "clear")

    def test_segmenter_disabled_by_default(self):
        planner = NavigationPlanner()
        self.assertIsNone(planner.segmenter)
        event = planner.update(
            VisionResult(5.0, objects=(), free_space={"front": True}),
            MotionState(5.0, "walking"),
        )
        self.assertIsNone(event)


if __name__ == "__main__":
    unittest.main()
