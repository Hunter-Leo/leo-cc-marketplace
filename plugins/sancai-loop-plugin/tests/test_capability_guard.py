"""Tests for the human-decision command guard in sancai_capability.

An agent-run Bash must not be able to invoke the CLIs that record human
decisions (intent sign/accept, escalation approve/reject). Rendering, verdict
writes, and read-only subcommands stay allowed; G3 validates the verifier's
context instead of blocking the write.

Run:
  python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -v
"""
import pathlib
import shlex
import sys
import tempfile
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "scripts"
sys.path.insert(0, str(SCRIPTS))

import sancai_capability  # noqa: E402


class CapabilityGuardTest(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix="sancai-cap-")

    def deny(self, command):
        ok, reason = sancai_capability.check(self.root, "Bash", command)
        self.assertFalse(ok, command)
        self.assertIn("human decision", reason)
        return reason

    def allow(self, command):
        ok, reason = sancai_capability.check(self.root, "Bash", command)
        self.assertTrue(ok, f"{command}: {reason}")
        return reason

    def script(self, name):
        return str(SCRIPTS / name)

    def bash_policy(self, command):
        return sancai_capability._bash_policy(
            self.root, "001-x", shlex.split(command)
        )

    def test_state_accept_denied(self):
        self.deny(f"python3 {self.script('sancai_state.py')} accept --run 001-x")

    def test_state_sign_denied(self):
        self.deny(
            f"python3 {self.script('sancai_state.py')} sign --run 001-x "
            "--card-id CARD-abc --card-code 12345678"
        )

    def test_escalate_approve_denied_direct_path(self):
        self.deny(
            f"./plugins/sancai-loop-plugin/scripts/sancai_escalate.py approve "
            "--run 001-x --esc E-1"
        )

    def test_escalate_reject_denied(self):
        self.deny(f"python3 {self.script('sancai_escalate.py')} reject --run 001-x --esc E-1")

    def test_verdict_write_allowed(self):
        self.allow(f"python3 {self.script('sancai_verdict.py')} write --run 001-x")

    def test_native_decide_allowed(self):
        self.allow(
            f"python3 {self.script('sancai_decide.py')} accept --run 001-x "
            "--message accepted --session-id s --card-id CARD-abc --card-code 12345678"
        )

    def test_uv_run_python_sign_denied(self):
        self.deny(f"uv run python {self.script('sancai_state.py')} sign --run 001-x")

    def test_state_status_allowed(self):
        self.allow(f"python3 {self.script('sancai_state.py')} status")

    def test_escalate_list_allowed(self):
        self.allow(f"python3 {self.script('sancai_escalate.py')} list --run 001-x")

    def test_card_current_allowed(self):
        self.allow(f"python3 {self.script('sancai_card.py')} current")

    def test_verdict_list_allowed(self):
        self.allow(f"python3 {self.script('sancai_verdict.py')} list")

    def test_requirements_promote_direct_denied(self):
        self.deny(
            f"python3 {self.script('sancai_requirements.py')} promote TODO-001 "
            "--acceptance '[\"x\"]'"
        )

    def test_requirements_accept_direct_denied(self):
        self.deny(f"python3 {self.script('sancai_requirements.py')} accept REQ-001")

    def test_uv_sync_requires_token(self):
        decision, reason = self.bash_policy("uv sync")
        self.assertEqual(decision, "token")
        self.assertIn("human token", reason)

    def test_sed_in_place_variants_require_token(self):
        for command in ("sed -i.bak 's/a/b/' f.py", "sed --in-place=.bak 's/a/b/' f.py"):
            decision, reason = self.bash_policy(command)
            self.assertEqual(decision, "token", command)
            self.assertIn("human token", reason)

    def test_git_branch_force_and_upstream_are_denied(self):
        for command in (
            "git branch -f main HEAD~1",
            "git branch --force main HEAD~1",
            "git branch -u origin/main",
            "git branch --set-upstream-to=origin/main",
        ):
            decision, reason = self.bash_policy(command)
            self.assertEqual(decision, "deny", command)
            self.assertIn("git branch mutation", reason)

    def test_sed_write_script_requires_token(self):
        decision, reason = self.bash_policy("sed -n 'w out.txt' f.py")
        self.assertEqual(decision, "token")
        self.assertIn("sed script", reason)

    def test_sed_print_script_allowed(self):
        decision, reason = self.bash_policy("sed -n '1,20p' f.py")
        self.assertEqual(decision, "allow", reason)

    def test_decide_requirements_promote_allowed(self):
        self.allow(
            f"python3 {self.script('sancai_decide.py')} requirements-promote "
            "--id TODO-001 --acceptance-file /tmp/ac.txt"
        )

    def test_acceptance_path_with_parentheses_is_shell_denied(self):
        ok, reason = sancai_capability.check(
            self.root, "Bash",
            f"python3 {self.script('sancai_decide.py')} requirements-promote "
            "--id TODO-001 --acceptance-file '/tmp/ac (1).txt'",
        )
        self.assertFalse(ok)
        self.assertIn("shell metacharacters", reason)

    def test_human_decision_command_detects_requirements(self):
        command = (
            f"python3 {self.script('sancai_requirements.py')} promote TODO-001 "
            "--acceptance ok"
        )
        self.assertEqual(
            sancai_capability.human_decision_command(command),
            ("sancai_requirements.py", "promote"),
        )
        self.assertIsNone(
            sancai_capability.human_decision_command(
                f"python3 {self.script('sancai_decide.py')} requirements-promote "
                "--id TODO-001 --acceptance ok"
            )
        )


if __name__ == "__main__":
    unittest.main()
