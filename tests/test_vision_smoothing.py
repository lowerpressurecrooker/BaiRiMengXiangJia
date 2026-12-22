"""视觉时间平滑测试。"""

import unittest

from vision import Detection, VisionSmoother


def person(conf: float, left: float = 10.0) -> Detection:
    return Detection("person", conf, (left, 100.0, left + 50.0, 300.0))


class VisionSmootherTest(unittest.TestCase):
    def test_single_frame_not_emitted(self):
        smoother = VisionSmoother()
        self.assertEqual(smoother.update([person(0.9)]), ())

    def test_stable_across_two_frames_emitted(self):
        smoother = VisionSmoother(min_hits=2)
        smoother.update([person(0.9)])
        out = smoother.update([person(0.9)])
        self.assertEqual(len(out), 1)
        self.assertAlmostEqual(out[0].confidence, 0.9, delta=1e-6)

    def test_flicker_dropped_after_gap(self):
        smoother = VisionSmoother(min_hits=2)
        smoother.update([person(0.9)])
        smoother.update([person(0.9)])
        # 目标消失后不再放行。
        self.assertEqual(smoother.update([]), ())

    def test_low_confidence_filtered(self):
        smoother = VisionSmoother(min_hits=2, min_confidence=0.5)
        smoother.update([person(0.3)])
        self.assertEqual(smoother.update([person(0.3)]), ())

    def test_different_positions_are_separate_tracks(self):
        smoother = VisionSmoother(min_hits=2)
        smoother.update([person(0.9, left=10.0)])
        out = smoother.update([person(0.9, left=400.0)])
        self.assertEqual(out, ())


if __name__ == "__main__":
    unittest.main()
