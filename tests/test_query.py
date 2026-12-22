"""用户追问与控制命令处理测试。"""

import unittest

from navigation import NavigationCore, QueryHandler, VisionObject, VisionResult
from tests.support import walk_samples


def feeding_core_with_obstacle() -> tuple[NavigationCore, float]:
    core = NavigationCore.create()
    timestamp = 1.0
    for sample in walk_samples(1.0, 6.0, heading=0.0):
        core.on_sensor_sample(sample)
        timestamp = sample.timestamp
    interface = core.on_vision_result(
        VisionResult(
            timestamp,
            objects=(VisionObject("box", 0.92, "front", 1.5, "high"),),
            free_space={"front": False, "left": True, "right": False},
        )
    )
    return core, timestamp


class QueryHandlerTest(unittest.TestCase):
    def test_left_passable(self):
        core, _ = feeding_core_with_obstacle()
        response = core.answer_query("左边能走吗")
        self.assertTrue(response.handled)
        self.assertIn("左", response.text)
        self.assertIn("通行", response.text)

    def test_right_blocked(self):
        core, _ = feeding_core_with_obstacle()
        response = core.answer_query("右边能走吗")
        self.assertTrue(response.handled)
        self.assertIn("障碍", response.text)

    def test_stop_command(self):
        handler = QueryHandler()
        response = handler.answer("停", None)
        self.assertTrue(response.handled)
        self.assertEqual(response.action, "停下")
        self.assertEqual(response.priority, "high")

    def test_repeat_last_text(self):
        core, _ = feeding_core_with_obstacle()
        response = core.answer_query("再说一遍")
        self.assertTrue(response.handled)
        self.assertIn("障碍物", response.text)

    def test_front_description(self):
        core, _ = feeding_core_with_obstacle()
        response = core.answer_query("前面是什么")
        self.assertTrue(response.handled)
        self.assertIn("前方", response.text)

    def test_unrelated_query_not_handled(self):
        core, _ = feeding_core_with_obstacle()
        response = core.answer_query("今天天气怎么样")
        self.assertFalse(response.handled)

    def test_query_before_any_state(self):
        core = NavigationCore.create()
        response = core.answer_query("左边能走吗")
        self.assertTrue(response.handled)
        self.assertIn("稍等", response.text)


if __name__ == "__main__":
    unittest.main()
