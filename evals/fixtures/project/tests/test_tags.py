import unittest

from src.tags import normalize, parse


class NormalizeTest(unittest.TestCase):
    def test_lowercase_and_hyphen(self):
        self.assertEqual(normalize("Machine Learning"), "machine-learning")

    def test_strip(self):
        self.assertEqual(normalize("  todo "), "todo")

    def test_long_tag_kept(self):
        self.assertEqual(normalize("a" * 25), "a" * 25)


class ParseTest(unittest.TestCase):
    def test_split_and_drop_empty(self):
        self.assertEqual(parse("Go, , Rust "), ["go", "rust"])


if __name__ == "__main__":
    unittest.main()
