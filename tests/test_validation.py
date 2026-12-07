"""校验逻辑单元测试：不需要连接真实的 MySQL / Redis。"""
import unittest

from src.cache import flood_key
from src.config import MESSAGE_MAX, NICK_MAX
from src.services.realtime import validate_content, validate_nickname


class ValidateNicknameTest(unittest.TestCase):
    def test_blank_rejected(self):
        for value in (None, "", "   "):
            ok, error, nickname = validate_nickname(value)
            self.assertFalse(ok)
            self.assertTrue(error)
            self.assertEqual(nickname, "")

    def test_spaces_trimmed(self):
        ok, error, nickname = validate_nickname("  小明  ")
        self.assertTrue(ok)
        self.assertEqual(error, "")
        self.assertEqual(nickname, "小明")

    def test_max_length_allowed(self):
        ok, _, nickname = validate_nickname("名" * NICK_MAX)
        self.assertTrue(ok)
        self.assertEqual(len(nickname), NICK_MAX)

    def test_too_long_rejected(self):
        ok, error, _ = validate_nickname("名" * (NICK_MAX + 1))
        self.assertFalse(ok)
        self.assertIn(str(NICK_MAX), error)


class ValidateContentTest(unittest.TestCase):
    def test_blank_rejected(self):
        for value in (None, "", "  \n "):
            ok, error, content = validate_content(value)
            self.assertFalse(ok)
            self.assertTrue(error)
            self.assertEqual(content, "")

    def test_max_length_allowed(self):
        ok, _, content = validate_content("字" * MESSAGE_MAX)
        self.assertTrue(ok)
        self.assertEqual(len(content), MESSAGE_MAX)

    def test_too_long_rejected(self):
        ok, error, _ = validate_content("字" * (MESSAGE_MAX + 1))
        self.assertFalse(ok)
        self.assertIn(str(MESSAGE_MAX), error)

    def test_content_kept_as_is(self):
        ok, _, content = validate_content("  保留内部空格  ")
        self.assertTrue(ok)
        self.assertEqual(content, "保留内部空格")


class FloodKeyTest(unittest.TestCase):
    def test_same_nickname_and_content_is_stable(self):
        first = flood_key("小明", "你好")
        second = flood_key("小明", "你好")
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("chat:flood:"))

    def test_different_content_or_nickname_differs(self):
        self.assertNotEqual(flood_key("小明", "你好"), flood_key("小明", "再见"))
        self.assertNotEqual(flood_key("小明", "你好"), flood_key("小红", "你好"))


if __name__ == "__main__":
    unittest.main()
