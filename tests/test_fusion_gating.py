"""地标重置异常值剔除测试。"""

import unittest

from navigation import Landmark, LandmarkObservation, SensorFusion


class FusionGatingTest(unittest.TestCase):
    def test_big_jump_rejected_when_gate_enabled(self):
        fusion = SensorFusion(max_jump_m=2.0)
        fusion.add_landmark(Landmark("door_a", 5.0, 0.0))
        fusion.pdr.x, fusion.pdr.y = 100.0, 100.0
        pose = fusion.on_landmarks(
            (LandmarkObservation("door_a", 0.9, 5.0, "front", 0.0, 1.0),)
        )
        self.assertIsNone(pose)
        self.assertEqual(fusion.pdr.x, 100.0)

    def test_small_jump_accepted(self):
        fusion = SensorFusion(max_jump_m=2.0)
        fusion.add_landmark(Landmark("door_a", 5.0, 0.0))
        fusion.pdr.x, fusion.pdr.y = 5.5, -4.5
        pose = fusion.on_landmarks(
            (LandmarkObservation("door_a", 0.9, 5.0, "front", 0.0, 1.0),)
        )
        self.assertIsNotNone(pose)
        self.assertAlmostEqual(pose.x, 5.0, delta=1e-6)

    def test_gate_disabled_by_default(self):
        fusion = SensorFusion()
        fusion.add_landmark(Landmark("door_a", 5.0, 0.0))
        fusion.pdr.x, fusion.pdr.y = 100.0, 100.0
        pose = fusion.on_landmarks(
            (LandmarkObservation("door_a", 0.9, 5.0, "front", 0.0, 1.0),)
        )
        self.assertIsNotNone(pose)


if __name__ == "__main__":
    unittest.main()
