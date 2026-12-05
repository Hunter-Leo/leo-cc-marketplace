"""Regression tests for evidence output normalization."""
import pathlib
import sys
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sancai_tests  # noqa: E402


class NormalizeOutputTest(unittest.TestCase):
    def test_pytest_summary_durations_are_stable(self):
        cases = [
            (
                "13 passed in 0.22s",
                "13 passed in 9.99s",
                "13 passed in <time>s",
            ),
            (
                "1 failed, 12 passed, 2 warnings in 3.04s",
                "1 failed, 12 passed, 2 warnings in 8.17s",
                "1 failed, 12 passed, 2 warnings in <time>s",
            ),
            (
                "35 passed, 3686 deselected in 477.27s (0:07:57)",
                "35 passed, 3686 deselected in 512.08s (0:08:32)",
                "35 passed, 3686 deselected in <time>s (<time>)",
            ),
            (
                "===== 1 failed, 12 passed, 2 warnings in 3.04s =====",
                "===== 1 failed, 12 passed, 2 warnings in 8.17s =====",
                "===== 1 failed, 12 passed, 2 warnings in <time>s =====",
            ),
            (
                "no tests ran in 0.01s",
                "no tests ran in 0.42s",
                "no tests ran in <time>s",
            ),
        ]
        for first, second, expected in cases:
            with self.subTest(first=first):
                self.assertEqual(sancai_tests.normalize_output(first), expected)
                self.assertEqual(sancai_tests.normalize_output(second), expected)

    def test_non_summary_lines_are_preserved(self):
        out = "collected 13 items\n\n0.22s setup\n"
        self.assertEqual(sancai_tests.normalize_output(out), out)


if __name__ == "__main__":
    unittest.main()
