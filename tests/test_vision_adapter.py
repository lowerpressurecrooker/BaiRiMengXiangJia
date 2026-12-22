"""视觉适配层测试。"""

import unittest

from vision import CameraModel, Detection, VisionAdapter

CAMERA = CameraModel(width_px=640, height_px=480, horizontal_fov_deg=60)


class VisionAdapterTest(unittest.TestCase):
    def setUp(self):
        self.adapter = VisionAdapter(CAMERA)

    def test_direction_front(self):
        obj = self.adapter._to_object(Detection("person", 0.9, (280.0, 150.0, 360.0, 470.0)))
        self.assertEqual(obj.direction, "front")

    def test_direction_front_left(self):
        obj = self.adapter._to_object(Detection("person", 0.9, (20.0, 150.0, 100.0, 470.0)))
        self.assertEqual(obj.direction, "front_left")

    def test_direction_left(self):
        obj = self.adapter._to_object(Detection("person", 0.9, (0.0, 150.0, 20.0, 470.0)))
        self.assertEqual(obj.direction, "left")

    def test_direction_right(self):
        obj = self.adapter._to_object(Detection("person", 0.9, (610.0, 150.0, 630.0, 470.0)))
        self.assertEqual(obj.direction, "right")

    def test_distance_from_known_height(self):
        obj = self.adapter._to_object(Detection("person", 0.9, (280.0, 170.0, 360.0, 470.0)))
        self.assertAlmostEqual(obj.distance_m, 2.956, delta=0.05)

    def test_distance_from_ground_plane(self):
        obj = self.adapter._to_object(Detection("box", 0.9, (280.0, 240.0, 360.0, 460.0)))
        self.assertAlmostEqual(obj.distance_m, 3.526, delta=0.05)

    def test_label_lowercased_and_risk(self):
        obj = self.adapter._to_object(Detection("Stairs", 0.9, (280.0, 400.0, 360.0, 470.0)))
        self.assertEqual(obj.type, "stairs")
        self.assertEqual(obj.risk, "critical")

    def test_min_confidence_filters_object(self):
        vision = self.adapter.to_vision_result(
            [Detection("person", 0.2, (280.0, 150.0, 360.0, 470.0))], timestamp=1.0
        )
        self.assertEqual(vision.objects, ())

    def test_free_space_front_blocked(self):
        vision = self.adapter.to_vision_result(
            [Detection("chair", 0.9, (280.0, 300.0, 360.0, 470.0))], timestamp=1.0
        )
        self.assertFalse(vision.free_space["front"])
        self.assertTrue(vision.free_space["left"])
        self.assertTrue(vision.free_space["right"])

    def test_free_space_left_blocked(self):
        vision = self.adapter.to_vision_result(
            [Detection("chair", 0.9, (60.0, 300.0, 140.0, 470.0))], timestamp=1.0
        )
        self.assertFalse(vision.free_space["left"])
        self.assertTrue(vision.free_space["front"])

    def test_from_dict(self):
        detection = Detection.from_dict({"class": "person", "score": 0.8, "box": [1, 2, 3, 4]})
        self.assertEqual(detection.label, "person")
        self.assertEqual(detection.confidence, 0.8)
        self.assertEqual(detection.bbox, (1.0, 2.0, 3.0, 4.0))

    def test_landmark_observation(self):
        detections = [Detection("door", 0.9, (280.0, 150.0, 360.0, 470.0), landmark_id="door_a")]
        observations = self.adapter.to_landmark_observations(detections, timestamp=1.0)
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0].id, "door_a")
        self.assertEqual(observations[0].direction, "front")
        self.assertAlmostEqual(observations[0].bearing_deg, 0.0)

    def test_landmark_requires_id(self):
        detections = [Detection("person", 0.9, (280.0, 150.0, 360.0, 470.0))]
        self.assertEqual(self.adapter.to_landmark_observations(detections, 1.0), ())

    def test_from_dict_landmark(self):
        detection = Detection.from_dict(
            {"label": "door", "score": 0.8, "box": [1, 2, 3, 4], "landmark_id": "door_a"}
        )
        self.assertEqual(detection.landmark_id, "door_a")


if __name__ == "__main__":
    unittest.main()
