"""实时节奏封装测试。"""

import unittest

from navigation import NavigationLoop, VisionResult
from tests.support import walk_samples


class NavigationLoopTest(unittest.TestCase):
    def test_vision_throttled_by_period(self):
        loop = NavigationLoop.create(vision_period_s=0.2)
        timestamp = 1.0
        for sample in walk_samples(1.0, 4.0, heading=0.0):
            loop.on_imu(sample)
            timestamp = sample.timestamp

        first = loop.on_vision(VisionResult(timestamp, objects=()))
        self.assertIsNotNone(first)
        skipped = loop.on_vision(VisionResult(timestamp + 0.1, objects=()))
        self.assertIsNone(skipped)
        later = loop.on_vision(VisionResult(timestamp + 0.3, objects=()))
        self.assertIsNotNone(later)

    def test_imu_advances_pose(self):
        loop = NavigationLoop.create()
        last = None
        for sample in walk_samples(1.0, 3.0, heading=0.0):
            last = loop.on_imu(sample)
        self.assertIsNotNone(last)
        self.assertGreater(last.steps, 0)


if __name__ == "__main__":
    unittest.main()
