"""连续障碍与岔路去重状态机测试。"""

import unittest

from navigation import AnnouncementGate, NavigationEvent, SpatialState


def event(
    timestamp: float,
    event_name: str = "obstacle_ahead",
    action: str = "左前方绕行",
    priority: str = "high",
    distance_m: float | None = 1.5,
    direction: str = "front",
) -> NavigationEvent:
    return NavigationEvent(
        timestamp, event_name, direction, distance_m, action, priority, "box", "文本"
    )  # type: ignore[arg-type]


class JunctionLatchTest(unittest.TestCase):
    def test_junction_announced_once_until_left(self):
        gate = AnnouncementGate()
        gate.observe(SpatialState(1.0, zone="junction"))
        self.assertIsNotNone(
            gate.filter(event(1.0, "junction_ahead", "请确认方向", "normal", None), 1.0)
        )
        # 仍处于路口区域，重复播报被抑制。
        self.assertIsNone(
            gate.filter(event(1.5, "junction_ahead", "请确认方向", "normal", None), 1.5)
        )

    def test_junction_reannounced_after_leaving(self):
        gate = AnnouncementGate()
        gate.observe(SpatialState(1.0, zone="junction"))
        gate.filter(event(1.0, "junction_ahead", "请确认方向", "normal", None), 1.0)
        # 离开路口后闩锁释放。
        gate.observe(SpatialState(3.0, zone=None))
        self.assertIsNotNone(
            gate.filter(event(3.0, "junction_ahead", "请确认方向", "normal", None), 3.0)
        )


class JitterSuppressionTest(unittest.TestCase):
    def test_switch_with_same_priority_suppressed(self):
        gate = AnnouncementGate(switch_guard_s=2.0)
        self.assertIsNotNone(gate.filter(event(1.0, action="左前方绕行"), 1.0))
        # 同一优先级、距离相近的动作切换被抑制。
        self.assertIsNone(gate.filter(event(1.2, action="右前方绕行"), 1.2))

    def test_switch_allowed_when_more_urgent(self):
        gate = AnnouncementGate(switch_guard_s=2.0)
        self.assertIsNotNone(gate.filter(event(1.0, action="左前方绕行", priority="high"), 1.0))
        self.assertIsNotNone(
            gate.filter(event(1.3, action="停下", priority="critical", distance_m=0.5), 1.3)
        )

    def test_switch_allowed_after_guard_window(self):
        gate = AnnouncementGate(switch_guard_s=2.0)
        self.assertIsNotNone(gate.filter(event(1.0, action="左前方绕行"), 1.0))
        self.assertIsNotNone(gate.filter(event(3.5, action="右前方绕行"), 3.5))

    def test_same_action_keeps_passing(self):
        gate = AnnouncementGate(switch_guard_s=2.0)
        self.assertIsNotNone(gate.filter(event(1.0, action="左前方绕行"), 1.0))
        self.assertIsNotNone(gate.filter(event(1.1, action="左前方绕行"), 1.1))

    def test_none_is_ignored(self):
        gate = AnnouncementGate()
        self.assertIsNone(gate.filter(None, 1.0))


if __name__ == "__main__":
    unittest.main()
