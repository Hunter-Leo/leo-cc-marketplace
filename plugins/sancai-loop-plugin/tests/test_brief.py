"""Tests for the signed-intent diagram."""
import pathlib
import sys
import tempfile
import unittest

SCRIPTS = pathlib.Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sancai_brief  # noqa: E402


class IntentBriefTest(unittest.TestCase):
    def test_brief_covers_the_whole_intent(self):
        intent = {
            "revision": 2,
            "goal": "change a.txt so the acceptance command exits zero",
            "non_goals": ["b.txt"],
            "acceptance": [{
                "id": "AC-1",
                "check": "command",
                "run": "grep -q changed a.txt",
                "expect": "exit_code == 0",
            }],
            "owned_files": ["a.txt"],
            "risk_policy_ref": "policy/risk@1",
            "budget": {
                "max_attempts": 10,
                "max_human_rounds": 6,
                "deadline_seconds": 3600,
            },
            "requirements": ["REQ-001"],
            "test_policy": {"command": "make test"},
            "integration_policy": {"command": "make e2e"},
            "science": {"required": True, "agents": ["researcher"]},
            "open_questions": ["Should b.txt be migrated?"],
            "alignment": {"status": "aligned"},
        }
        data = {
            "state": "planning",
            "work_orders": {
                "WO-001": {
                    "state": "pending",
                    "kind": "work",
                    "req": "REQ-001",
                    "owned_files": ["a.txt"],
                    "reversible": True,
                },
            },
            "control": {"attempts": 0, "human_rounds": 1},
        }
        text = sancai_brief.render("/tmp", "001-test", data, intent, "sha256:abc")
        for expected in (
            "Sancai intent", "GOAL", "NON-GOALS", "ACCEPTANCE", "AC-1",
            "exit_code == 0", "SCOPE", "a.txt", "REQUIREMENTS", "REQ-001",
            "WORK ORDERS", "WO-001", "GUARDRAILS", "make e2e", "researcher",
            "open_questions", "snapshot: sha256:abc",
            "NEXT: transition --to executing, then claim WO-001",
        ):
            self.assertIn(expected, text)


    def test_html_is_written_escaped_and_linkable(self):
        intent = {
            "goal": "fix <script>alert(1)</script> & keep going",
            "non_goals": [],
            "acceptance": [{"id": "AC-1", "run": "true", "expect": "exit_code == 0"}],
            "budget": {"max_attempts": 10, "max_human_rounds": 6},
            "alignment": {"status": "aligned"},
            "approval": {"snapshot": "sha256:abc", "approved_at": "2026-12-01T00:00:00Z"},
        }
        data = {"state": "planning", "work_orders": {}, "control": {"attempts": 0, "human_rounds": 0}}
        with tempfile.TemporaryDirectory() as root:
            path = sancai_brief.write_html(root, "001-test", data, intent)
            self.assertEqual(
                pathlib.Path(path).resolve(),
                pathlib.Path(root, ".sancai", "runs", "001-test", "L3-intent", "intent.html").resolve(),
            )
            body = pathlib.Path(path).read_text(encoding="utf-8")
            self.assertIn("<!doctype html>", body)
            self.assertIn("Sancai intent", body)
            self.assertIn("sha256:abc", body)
            self.assertNotIn("<script>alert(1)</script>", body)
            self.assertIn("&lt;script&gt;", body)
            self.assertTrue(sancai_brief.html_uri(path).startswith("file://"))


if __name__ == "__main__":
    unittest.main()
