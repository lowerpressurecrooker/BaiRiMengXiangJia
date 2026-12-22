"""App 接线端到端测试。"""

import unittest

from navigation import ImuSample, NavigationCore, VisionObject, VisionResult


class NavigationCoreTest(unittest.TestCase):
    def test_no_event_before_motion(self):
        core = NavigationCore.create()
        event = core.on_vision_result(
            VisionResult(1.0, objects=(VisionObject("box", 0.9, "front", 1.0, "high"),))
        )
        self.assertIsNone(event)

    def test_end_to_end(self):
        core = NavigationCore.create()
        timestamp = 1.0
        for index in range(8):
            az = 11.1 if index % 2 == 0 else 9.2
            core.on_sensor_sample(ImuSample(timestamp, 0.0, 0.0, az, 0.0, 0.0))
            timestamp += 0.2
        event = core.on_vision_result(
            VisionResult(
                timestamp,
                objects=(VisionObject("box", 0.92, "front", 1.5, "high"),),
                free_space={"front": False, "left": True, "right": False},
            )
        )
        self.assertIsNotNone(event)
        self.assertEqual(event.action, "左前方绕行")
        self.assertEqual(event.event, "obstacle_ahead")


if __name__ == "__main__":
    unittest.main()
