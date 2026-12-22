"""播报优先级与打断策略测试。"""

import unittest

from navigation import is_urgent, rank, should_interrupt


class PriorityTest(unittest.TestCase):
    def test_rank_order(self):
        self.assertLess(rank("low"), rank("normal"))
        self.assertLess(rank("normal"), rank("high"))
        self.assertLess(rank("high"), rank("critical"))

    def test_unknown_priority_defaults_to_normal(self):
        self.assertEqual(rank("whatever"), rank("normal"))

    def test_urgent(self):
        self.assertTrue(is_urgent("high"))
        self.assertTrue(is_urgent("critical"))
        self.assertFalse(is_urgent("normal"))

    def test_interrupt_rules(self):
        self.assertTrue(should_interrupt("high", None))
        self.assertTrue(should_interrupt("critical", "normal"))
        self.assertTrue(should_interrupt("high", "normal"))
        self.assertFalse(should_interrupt("normal", "high"))
        self.assertFalse(should_interrupt("high", "high"))


if __name__ == "__main__":
    unittest.main()
