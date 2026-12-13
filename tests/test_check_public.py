import unittest
from pathlib import Path
import runpy

reasons = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts/check_public.py"))["reasons"]


class PublicSnapshot(unittest.TestCase):
    def test_rejects_private_text(self):
        for text in ["/Users/" + "private/path", "/home/" + "user/file",
                     "C:" + chr(92) + "Users" + chr(92) + "Person",
                     "private" + "@company.invalid", "client" + "-notes/report.md"]:
            with self.subTest(text=text):
                self.assertTrue(list(reasons(text)))

    def test_respects_local_terms_case_insensitively(self):
        self.assertEqual(["local denylist"], list(reasons("My Client", ["my client"])))

    def test_allows_synthetic_examples(self):
        self.assertEqual([], list(reasons("demo@example.org /Users/example/file sample-notes")))
