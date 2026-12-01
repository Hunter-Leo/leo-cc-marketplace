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
            "problem": "a.txt still has the old marker, which breaks the importer",
            "context": "the importer reads a.txt on every startup",
            "assumptions": ["no other file depends on the old marker"],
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
            "alignment": {
                "status": "aligned",
                "recorded_at": "2026-12-01T00:00:00Z",
                "signals": ["vague_term:fast"],
                "questions": ["Define 'fast' as a measurable condition."],
                "resolutions": [{
                    "code": "vague_term:fast",
                    "choice": "p95 < 300ms under the load test",
                    "source": "user",
                }],
            },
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
            "Sancai intent", "GOAL", "NON-GOALS", "INTENT", "Problem:",
            "importer", "ACCEPTANCE", "AC-1",
            "exit_code == 0", "SCOPE", "a.txt", "REQUIREMENTS", "REQ-001",
            "ALIGNMENT", "vague_term:fast", "p95 < 300ms", "WORK ORDERS",
            "WO-001", "GUARDRAILS", "make e2e", "researcher",
            "open_questions", "snapshot: sha256:abc",
            "NEXT: transition --to executing, then claim WO-001",
        ):
            self.assertIn(expected, text)


    def test_html_is_written_escaped_and_linkable(self):
        intent = {
            "goal": "fix <script>alert(1)</script> & keep going",
            "problem": "the importer reads a stale marker",
            "context": "a.txt is loaded at startup",
            "assumptions": ["nothing else reads the old marker"],
            "non_goals": [],
            "open_questions": ["Should b.txt be migrated?"],
            "acceptance": [{"id": "AC-1", "run": "true", "expect": "exit_code == 0"}],
            "budget": {"max_attempts": 10, "max_human_rounds": 6},
            "alignment": {
                "status": "aligned",
                "recorded_at": "2026-12-01T00:00:00Z",
                "signals": ["vague_term:fast"],
                "questions": ["Define 'fast' as a measurable condition."],
                "resolutions": [{
                    "code": "vague_term:fast",
                    "choice": "p95 < 300ms",
                    "source": "user",
                }],
            },
            "approval": {"snapshot": "sha256:abc", "approved_at": "2026-12-01T00:00:00Z"},
        }
        data = {"state": "planning", "work_orders": {}, "control": {"attempts": 0, "human_rounds": 0}}
        with tempfile.TemporaryDirectory() as root:
            l3 = pathlib.Path(root, ".sancai", "runs", "001-test", "L3-intent")
            l3.mkdir(parents=True)
            (l3 / "CONTEXT.md").write_text(
                "# Context Glossary\n\n| Term | Definition | Status |\n|---|---|---|\n"
                "| fast | p95 < 300ms | defined |\n",
                encoding="utf-8",
            )
            adr = l3 / "decisions" / "adr"
            adr.mkdir(parents=True)
            (adr / "ADR-001-cache.md").write_text(
                "# ADR-001: Cache the marker\n\n## Status\n\nAccepted\n\n"
                "## Context\n\nStartup cost.\n\n## Decision\n\nCache it.\n\n"
                "## Consequences\n\n- Positive: faster\n",
                encoding="utf-8",
            )
            path = sancai_brief.write_html(root, "001-test", data, intent)
            self.assertEqual(
                pathlib.Path(path).resolve(),
                pathlib.Path(root, ".sancai", "runs", "001-test", "L3-intent", "intent.html").resolve(),
            )
            body = pathlib.Path(path).read_text(encoding="utf-8")
            self.assertIn("<!doctype html>", body)
            self.assertIn("Sancai intent", body)
            for expected in (
                "Intent narrative", "the importer reads a stale marker",
                "a.txt is loaded at startup", "nothing else reads the old marker",
                "Alignment", "vague_term:fast", "p95 &lt; 300ms", "user",
                "Should b.txt be migrated?",
                "Glossary", "defined", "p95 &lt; 300ms",
                "ADR-001: Cache the marker", "Accepted",
            ):
                self.assertIn(expected, body)
            self.assertIn("sha256:abc", body)
            self.assertNotIn("<script>alert(1)</script>", body)
            self.assertIn("&lt;script&gt;", body)
            self.assertTrue(sancai_brief.html_uri(path).startswith("file://"))


if __name__ == "__main__":
    unittest.main()
