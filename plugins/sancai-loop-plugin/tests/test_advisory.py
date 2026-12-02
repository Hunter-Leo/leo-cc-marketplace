"""Advisory-mode tests: the harness reminds and audits instead of blocking."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sancai_advisory as advisory  # noqa: E402
import sancai_capability as capability  # noqa: E402
import sancai_state  # noqa: E402
import sancai_view  # noqa: E402


def advisory_env():
    env = os.environ.copy()
    env.pop("SANCAI_STRICT", None)
    return env


class AdvisoryEventTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sancai-adv-")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_emit_sanitizes_and_counts(self):
        self.assertTrue(advisory.emit(
            self.root, None, advisory.CAUTION, "test.policy",
            "token=abc123 should not leak",
            command="git push https://user:pw@example.com/repo?token=abc123",
            meta={
                "action": "git push https://x-token:SUPERSECRET@github.com/o/r",
                "token": "BARE_TOKEN_VALUE",
                "nested": {"password": "BARE_PASSWORD_VALUE"},
            },
            would_have_blocked=True,
        ))
        rows = advisory.events(self.root)
        self.assertEqual(len(rows), 1)
        self.assertNotIn("abc123", rows[0]["command"])
        self.assertIn("<redacted>", rows[0]["command"])
        self.assertNotIn("abc123", rows[0]["reason"])
        self.assertNotIn("SUPERSECRET", json.dumps(rows[0]))
        self.assertNotIn("BARE_TOKEN_VALUE", json.dumps(rows[0]))
        self.assertNotIn("BARE_PASSWORD_VALUE", json.dumps(rows[0]))
        self.assertNotIn("user:pw@", json.dumps(rows[0]))
        self.assertNotIn("ghp_TOKEN", advisory.sanitize("https://ghp_TOKEN@github.com/o/r"))
        counts = advisory.counts(self.root)
        self.assertEqual(counts["caution"], 1)
        self.assertEqual(counts["would_have_blocked"], 1)

    def test_missing_intent_is_advisory(self):
        old = os.environ.pop("SANCAI_STRICT", None)
        try:
            self.assertEqual(sancai_state.load_intent(self.root, "r1", {}), {})
        finally:
            if old is not None:
                os.environ["SANCAI_STRICT"] = old
        rows = advisory.events(self.root, "r1")
        self.assertEqual(rows[-1]["policy_id"], "state.missing_intent")

    def test_accept_without_intent_does_not_traceback(self):
        run_dir = os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness")
        os.makedirs(run_dir)
        with open(os.path.join(run_dir, "run.json"), "w", encoding="utf-8") as f:
            json.dump({"run": "r1", "state": "reviewing", "work_orders": {}, "control": {}}, f)
        with open(os.path.join(self.root, ".sancai", "active"), "w", encoding="utf-8") as f:
            f.write("r1\n")
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_state.py"), "accept",
             "--run", "r1", "--message", "accepted"],
            cwd=self.root, env=advisory_env(), capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("Traceback", proc.stderr)
        rows = advisory.events(self.root, "r1")
        self.assertEqual(
            sum(row["policy_id"] == "state.missing_intent" for row in rows), 1
        )

    def test_strict_flag(self):
        old = os.environ.pop("SANCAI_STRICT", None)
        try:
            self.assertFalse(advisory.is_strict())
            os.environ["SANCAI_STRICT"] = "1"
            self.assertTrue(advisory.is_strict())
        finally:
            os.environ.pop("SANCAI_STRICT", None)
            if old is not None:
                os.environ["SANCAI_STRICT"] = old


class CapabilityAdvisoryTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sancai-cap-adv-")
        os.makedirs(os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness"))
        with open(os.path.join(self.root, ".sancai", "active"), "w", encoding="utf-8") as f:
            f.write("r1\n")
        with open(os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness", "run.json"), "w", encoding="utf-8") as f:
            json.dump({"run": "r1", "state": "executing", "work_orders": {}}, f)

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def test_unknown_tool_is_informational(self):
        info = capability.classify("Mystery", {}, self.root, "r1")
        self.assertTrue(info["allowed"])
        self.assertEqual(info["level"], advisory.INFO)

    def test_force_push_is_strong(self):
        info = capability.classify("Bash", {"command": "git push --force origin main"}, self.root, "r1")
        self.assertTrue(info["allowed"])
        self.assertEqual(info["level"], advisory.STRONG)

    def test_shell_metacharacters_are_caution_or_strong(self):
        info = capability.classify("Bash", {"command": "echo ok; rm -rf build"}, self.root, "r1")
        self.assertTrue(info["allowed"])
        self.assertIn(info["level"], (advisory.CAUTION, advisory.STRONG))

    def test_write_without_claim_is_caution(self):
        info = capability.classify("Write", {"file_path": os.path.join(self.root, "a.txt")}, self.root, "r1")
        self.assertTrue(info["allowed"])
        self.assertEqual(info["policy_id"], "cap.write_no_claim")
        self.assertEqual(info["level"], advisory.CAUTION)


class HookAdvisoryTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sancai-hook-adv-")
        os.makedirs(os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness"))
        with open(os.path.join(self.root, ".sancai", "active"), "w", encoding="utf-8") as f:
            f.write("r1\n")
        self.write_run({"run": "r1", "state": "reviewing", "session_id": "s1", "work_orders": []})

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def write_run(self, data):
        path = os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness", "run.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f)

    def hook(self, tool, tool_input, *, stop=False):
        payload = {"cwd": self.root, "session_id": "s1", "tool_name": tool, "tool_input": tool_input}
        flag = "--stop" if stop else "--pre-tool"
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), flag],
            input=json.dumps(payload), capture_output=True, text=True,
            cwd=self.root, env=advisory_env(),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def events(self):
        return advisory.events(self.root, "r1")

    def test_human_decision_command_is_allowed(self):
        out = self.hook("Bash", {"command": f"{sys.executable} {SCRIPTS / 'sancai_state.py'} accept --run r1"})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "allow")
        self.assertIn("human decision", out["systemMessage"])
        self.assertTrue(any(row["policy_id"] == "hook.human_command" for row in self.events()))

    def test_write_without_claim_is_allowed_with_caution(self):
        self.write_run({
            "run": "r1", "state": "executing", "session_id": "s1",
            "work_orders": {"WO-001": {"state": "pending", "owned_files": ["a.txt"]}},
        })
        out = self.hook("Write", {"file_path": os.path.join(self.root, "a.txt")})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "allow")
        self.assertIn("code writes", out["systemMessage"])
        self.assertTrue(any(row["policy_id"] == "hook.no_claim_write" for row in self.events()))

    def test_stop_does_not_emit_decision_block(self):
        self.write_run({"run": "r1", "state": "planning", "session_id": "s1", "work_orders": []})
        out = self.hook("", {}, stop=True)
        self.assertNotIn("decision", out or {})
        self.assertIn("Sancai", out["systemMessage"])

    def test_strict_mode_still_denies_human_command(self):
        env = advisory_env()
        env["SANCAI_STRICT"] = "1"
        payload = {
            "cwd": self.root, "session_id": "s1", "tool_name": "Bash",
            "tool_input": {"command": f"{sys.executable} {SCRIPTS / 'sancai_state.py'} accept --run r1"},
        }
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
            input=json.dumps(payload), capture_output=True, text=True,
            cwd=self.root, env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")


class RequirementAdvisoryTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sancai-req-adv-")
        self.run_cmd("init")
        self.run_cmd("capture", "--title", "Add login", "--type", "feature",
                     "--priority", "P1", "--source", "test")

    def tearDown(self):
        shutil.rmtree(self.root, ignore_errors=True)

    def run_cmd(self, *args, env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_requirements.py"), *args],
            cwd=self.root, capture_output=True, text=True, env=env or advisory_env(),
        )

    def test_promote_without_acceptance_is_allowed(self):
        proc = self.run_cmd("promote", "TODO-001")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(pathlib.Path(self.root, ".sancai", "project", "requirements.json").read_text())
        req = data["requirements"]["REQ-001"]
        self.assertTrue(req["needs_review"])
        self.assertEqual(req["acceptance"], [])

    def test_strict_promote_still_requires_acceptance(self):
        env = advisory_env()
        env["SANCAI_STRICT"] = "1"
        proc = self.run_cmd("promote", "TODO-001", env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("acceptance", proc.stderr.lower())


class ViewTest(unittest.TestCase):
    def test_status_view_is_not_json(self):
        text = sancai_view.render_terminal("status", {
            "run": "001", "state": "executing", "stage": "L2", "progress": "1/2",
            "next": {"action": "claim", "detail": "WO-001"}, "advisories": advisory.counts("/nonexistent"),
        })
        self.assertIn("Run: 001", text)
        self.assertNotIn("{", text)

    def test_advisory_view_names_policy_and_old_gate(self):
        text = sancai_view.render_terminal("advisory", {"events": [{
            "level": "caution", "policy_id": "hook.no_claim_write",
            "reason": "no active claim", "would_have_blocked": True,
        }]})
        self.assertIn("hook.no_claim_write", text)
        self.assertIn("old policy would have blocked", text)

    def test_html_cli_advisory_accepts_limit(self):
        root = tempfile.mkdtemp(prefix="sancai-view-")
        self.addCleanup(shutil.rmtree, root, ignore_errors=True)
        os.makedirs(os.path.join(root, ".sancai"))
        out = os.path.join(root, "advisory.html")
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_view.py"), "html",
             "--kind", "advisory", "--run", "r1", "--out", out],
            cwd=root, env=advisory_env(), capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(os.path.isfile(out))

    def test_html_is_self_contained(self):
        page = sancai_view.render_html("advisory", {"events": []})
        self.assertTrue(page.startswith("<!doctype html>"))
        self.assertNotIn("http://", page)
        self.assertNotIn("https://", page)


if __name__ == "__main__":
    unittest.main()
