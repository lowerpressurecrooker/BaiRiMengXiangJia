"""运动状态估算测试。"""

import unittest

from navigation import ImuSample, MotionStateEstimator
from tests.support import GRAVITY, feed_walk, imu


class MotionEstimatorTest(unittest.TestCase):
    def test_walking_detected(self):
        estimator = MotionStateEstimator()
        state, _ = feed_walk(estimator, 1.0, 6)
        self.assertEqual(state.movement, "walking")

    def test_stationary_detected(self):
        estimator = MotionStateEstimator()
        state = estimator.update(imu(1.0, az=GRAVITY))
        self.assertEqual(state.movement, "stationary")

    def test_stopped_after_walking(self):
        estimator = MotionStateEstimator()
        _, timestamp = feed_walk(estimator, 1.0, 6)
        state = None
        for _ in range(5):
            state = estimator.update(imu(timestamp, az=GRAVITY))
            timestamp += 0.2
        self.assertEqual(state.movement, "stopped")

    def test_turning_detected(self):
        estimator = MotionStateEstimator()
        state = estimator.update(imu(1.0, az=11.1, gyro=60.0))
        self.assertTrue(state.turning)
        self.assertEqual(state.movement, "turning")

    def test_stairs_detected(self):
        estimator = MotionStateEstimator()
        state = None
        timestamp = 1.0
        for index in range(8):
            az = 12.5 if index % 2 == 0 else 10.5
            state = estimator.update(imu(timestamp, az=az))
            timestamp += 0.2
        self.assertEqual(state.movement, "stairs")

    def test_fall_suspected_on_impact(self):
        estimator = MotionStateEstimator()
        estimator.update(imu(1.0, az=GRAVITY))
        estimator.update(imu(1.1, az=1.0))
        state = estimator.update(imu(1.3, az=GRAVITY + 25.0))
        self.assertTrue(state.fall_suspected)

    def test_heading_from_magnetometer(self):
        estimator = MotionStateEstimator()
        state = estimator.update(
            ImuSample(1.0, 0.0, 0.0, GRAVITY, 0.0, magnetic_x=1.0, magnetic_y=0.0)
        )
        self.assertAlmostEqual(state.heading_deg, 0.0)
        state = estimator.update(
            ImuSample(1.2, 0.0, 0.0, GRAVITY, 0.0, magnetic_x=0.0, magnetic_y=1.0)
        )
        self.assertAlmostEqual(state.heading_deg, 90.0)

    def test_heading_prefers_phone_orientation(self):
        estimator = MotionStateEstimator()
        state = estimator.update(
            ImuSample(1.0, 0.0, 0.0, GRAVITY, 0.0, heading_deg=45.0, magnetic_x=1.0, magnetic_y=0.0)
        )
        self.assertAlmostEqual(state.heading_deg, 45.0)


if __name__ == "__main__":
    unittest.main()
