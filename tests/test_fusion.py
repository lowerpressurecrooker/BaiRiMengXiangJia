"""IMU 与视觉地标融合定位测试。"""

import unittest

from navigation import Landmark, LandmarkObservation, SensorFusion


class SensorFusionTest(unittest.TestCase):
    def test_landmark_resets_position(self):
        fusion = SensorFusion()
        fusion.add_landmark(Landmark("door_a", 5.0, 0.0))
        fusion.pdr.x, fusion.pdr.y = 100.0, 100.0
        pose = fusion.on_landmarks(
            (LandmarkObservation("door_a", 0.9, 5.0, "front", 0.0, 1.0),)
        )
        self.assertIsNotNone(pose)
        self.assertAlmostEqual(pose.x, 5.0, delta=1e-6)
        self.assertAlmostEqual(pose.y, -5.0, delta=1e-6)
        self.assertEqual(pose.source, "landmark")

    def test_landmark_bearing_offsets_position(self):
        fusion = SensorFusion()
        fusion.add_landmark(Landmark("door_a", 5.0, 0.0))
        pose = fusion.on_landmarks(
            (LandmarkObservation("door_a", 0.9, 5.0, "right", 90.0, 1.0),)
        )
        self.assertAlmostEqual(pose.x, 0.0, delta=1e-6)
        self.assertAlmostEqual(pose.y, 0.0, delta=1e-6)

    def test_unknown_landmark_ignored(self):
        fusion = SensorFusion()
        fusion.pdr.x = 3.0
        pose = fusion.on_landmarks(
            (LandmarkObservation("unknown", 0.9, 5.0, "front", 0.0, 1.0),)
        )
        self.assertIsNone(pose)
        self.assertEqual(fusion.pdr.x, 3.0)

    def test_low_confidence_ignored(self):
        fusion = SensorFusion()
        fusion.add_landmark(Landmark("door_a", 5.0, 0.0))
        pose = fusion.on_landmarks(
            (LandmarkObservation("door_a", 0.1, 5.0, "front", 0.0, 1.0),)
        )
        self.assertIsNone(pose)


if __name__ == "__main__":
    unittest.main()
