"""PDR 计步与位姿积分测试。"""

import unittest

from navigation import ImuSample, PdrTracker, StrideLengthEstimator
from tests.support import GRAVITY, walk_samples


class StepDetectorTest(unittest.TestCase):
    def test_step_count_error_under_10_percent(self):
        tracker = PdrTracker()
        freq, seconds = 1.7, 12.0
        for sample in walk_samples(1.0, seconds, freq=freq):
            tracker.update(sample)
        expected = round(freq * seconds)
        self.assertGreater(tracker.steps, 0)
        self.assertLess(abs(tracker.steps - expected) / expected, 0.10)

    def test_position_advances_north(self):
        tracker = PdrTracker()
        for sample in walk_samples(1.0, 6.0, heading=0.0):
            tracker.update(sample)
        self.assertGreater(tracker.y, 0.0)
        self.assertAlmostEqual(tracker.x, 0.0, delta=1e-9)

    def test_heading_integrated_from_gyro(self):
        tracker = PdrTracker()
        timestamp = 0.0
        for _ in range(100):
            tracker.update(ImuSample(timestamp, 0.0, 0.0, GRAVITY, 30.0, None))
            timestamp += 0.02
        self.assertAlmostEqual(tracker.heading_deg, 59.4, delta=1.0)


class StrideLengthTest(unittest.TestCase):
    def test_stride_within_bounds(self):
        stride = StrideLengthEstimator()
        self.assertGreaterEqual(stride.estimate(0.0), stride.min_m)
        self.assertLessEqual(stride.estimate(100.0), stride.max_m)

    def test_larger_amplitude_longer_stride(self):
        stride = StrideLengthEstimator()
        self.assertGreater(stride.estimate(2.0), stride.estimate(0.5))


if __name__ == "__main__":
    unittest.main()
