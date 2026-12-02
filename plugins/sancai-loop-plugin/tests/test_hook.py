"""Tests for the native permission-prompt gate in sancai_hook."""
import json
import os
import pathlib
import subprocess
import sys
import tempfile
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "scripts"


class NativeGateTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sancai-hook-")
        os.makedirs(os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness"), exist_ok=True)
        project = os.path.join(self.root, ".sancai", "project")
        os.makedirs(project, exist_ok=True)
        with open(os.path.join(self.root, ".sancai", "active"), "w", encoding="utf-8") as f:
            f.write("r1\n")
        with open(os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness", "run.json"), "w", encoding="utf-8") as f:
            json.dump({"run": "r1", "state": "reviewing", "session_id": "s1", "work_orders": []}, f)
        with open(os.path.join(project, "backlog.json"), "w", encoding="utf-8") as f:
            json.dump({"items": {"TODO-001": {
                "id": "TODO-001", "title": "Add login", "status": "pending",
                "priority": "P1", "req": "",
            }}}, f)
        with open(os.path.join(project, "requirements.json"), "w", encoding="utf-8") as f:
            json.dump({"requirements": {"REQ-001": {
                "id": "REQ-001", "title": "Login", "status": "proposed",
                "priority": "P1",
            }}}, f)

    def hook(self, command, env=None):
        payload = {
            "cwd": self.root,
            "tool_name": "Bash",
            "tool_input": {"command": command},
        }
        return self.run_hook(payload, env)

    def hook_tool(self, tool, tool_input, env=None):
        payload = {
            "cwd": self.root,
            "tool_name": tool,
            "tool_input": tool_input,
        }
        return self.run_hook(payload, env)

    def run_hook(self, payload, env=None):
        if env is None:
            env = dict(os.environ)
            env.setdefault("SANCAI_STRICT", "1")
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            cwd=self.root,
            env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        if not proc.stdout.strip():
            return None
        return json.loads(proc.stdout)["hookSpecificOutput"]

    def test_decide_accept_uses_native_ask(self):
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} accept "
            "--run r1 --message accepted --session-id s1 "
            "--card-id CARD-abc --card-code 12345678"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("accept", out["permissionDecisionReason"])
        self.assertIn("CARD-abc", out["permissionDecisionReason"])

    def test_decide_mint_uses_native_ask(self):
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} mint "
            "--run r1 --action 'git push --force origin main' "
            "--diff-sha abc --ttl 600"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("mint", out["permissionDecisionReason"])
        self.assertIn("git push --force origin main", out["permissionDecisionReason"])

    def test_direct_state_accept_is_denied(self):
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_state.py'} accept "
            "--run r1 --message accepted --session-id s1 "
            "--card-id CARD-abc --card-code 12345678"
        )
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("human decision", out["permissionDecisionReason"])

    def test_decide_with_shell_injection_is_denied(self):
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} accept "
            "--run r1 --message accepted --session-id s1 "
            "--card-id CARD-abc --card-code 12345678; rm -rf victim"
        )
        self.assertEqual(out["permissionDecision"], "deny")


    def test_decide_requirements_promote_asks_with_review_detail(self):
        ac = os.path.join(self.root, "ac.txt")
        with open(ac, "w", encoding="utf-8") as f:
            f.write("API returns 200 (for a valid token)\nCLI prints done\n")
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} requirements-promote "
            f"--id TODO-001 --acceptance-file {ac}"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        reason = out["permissionDecisionReason"]
        self.assertIn("TODO-001", reason)
        self.assertIn("Add login", reason)
        self.assertIn("priority=P1", reason)
        self.assertIn("status=pending", reason)
        self.assertIn("acceptance_source=file:", reason)
        self.assertIn("ac_count=2", reason)
        self.assertIn("first_ac='API returns 200 (for a valid token)'", reason)
        self.assertIn("warning=ledger-frozen-in-reviewing", reason)
        self.assertNotIn("card=", reason)

    def test_decide_requirements_accept_asks_with_req_detail(self):
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} requirements-accept "
            "--id REQ-001"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        reason = out["permissionDecisionReason"]
        self.assertIn("REQ-001", reason)
        self.assertIn("status=proposed", reason)
        self.assertNotIn("card=", reason)

    def test_decide_requirements_defer_shows_reason_file(self):
        reason_file = os.path.join(self.root, "why.txt")
        with open(reason_file, "w", encoding="utf-8") as f:
            f.write("blocked by auth (waiting for review)\n")
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} requirements-defer "
            f"--id TODO-001 --reason-file {reason_file}"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        reason = out["permissionDecisionReason"]
        self.assertIn("reason_source=file:", reason)
        self.assertIn("blocked by auth (waiting for review)", reason)
        self.assertNotIn("card=", reason)

    def test_decide_mint_still_has_no_card_line(self):
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} mint "
            "--run r1 --action 'git push --force origin main' "
            "--diff-sha abc --ttl 600"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertNotIn("card=<missing card>", out["permissionDecisionReason"])

    def test_read_normal_file_is_allowed(self):
        path = os.path.join(self.root, "notes.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write("notes\n")
        out = self.hook_tool("Read", {"file_path": path})
        self.assertIsNone(out)

    def test_no_active_run_direct_requirements_is_denied(self):
        os.remove(os.path.join(self.root, ".sancai", "active"))
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_requirements.py'} "
            "promote TODO-001 --acceptance ok"
        )
        self.assertEqual(out["permissionDecision"], "deny")
        self.assertIn("human decision", out["permissionDecisionReason"])

    def test_no_active_run_requirements_decide_still_asks(self):
        os.remove(os.path.join(self.root, ".sancai", "active"))
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} "
            "requirements-promote --id TODO-001 --acceptance ok"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("TODO-001", out["permissionDecisionReason"])

    def test_integrating_requirements_decide_asks_with_warning(self):
        run_file = os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness", "run.json")
        with open(run_file, "w", encoding="utf-8") as f:
            json.dump({"run": "r1", "state": "integrating", "session_id": "s1"}, f)
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} "
            "requirements-accept --id REQ-001"
        )
        self.assertEqual(out["permissionDecision"], "ask")
        self.assertIn("ledger-frozen-in-integrating", out["permissionDecisionReason"])

    def test_executing_claim_appended_command_is_denied_before_ask(self):
        run_file = os.path.join(self.root, ".sancai", "runs", "r1", "L2-harness", "run.json")
        with open(run_file, "w", encoding="utf-8") as f:
            json.dump({
                "run": "r1", "state": "executing", "session_id": "s1",
                "claim": {"wo": "WO-001"}, "work_orders": {"WO-001": {"state": "in_progress"}},
            }, f)
        out = self.hook(
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} accept "
            "--run r1 --message accepted --session-id s1 "
            "--card-id CARD-abc --card-code 12345678 && rm -rf victim"
        )
        self.assertEqual(out["permissionDecision"], "deny")


if __name__ == "__main__":
    unittest.main()
