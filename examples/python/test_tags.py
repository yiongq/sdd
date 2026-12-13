import unittest

from tags import split_tags


class TagsTest(unittest.TestCase):
    def test_1_trim_tags(self):
        self.assertEqual(split_tags(" red ,\t蓝\t"), ["red", "蓝"])

    def test_2_skip_empty_fields(self):
        self.assertEqual(split_tags(",red, ,\t,"), ["red"])
        self.assertEqual(split_tags(""), [])

    def test_3_keep_first_occurrence_and_case(self):
        self.assertEqual(split_tags("red,Blue, red ,blue"), ["red", "Blue", "blue"])
