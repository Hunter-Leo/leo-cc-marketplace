"""Core tests for sancai-loop-plugin.

Run:
  python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -v
"""
import json
import hashlib
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

PLUGIN = pathlib.Path(__file__).resolve().parents[1]
SCRIPTS = PLUGIN / "scripts"


class SancaiCoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="sancai-test-")
        self.env = os.environ.copy()
        self.env["SANCAI_ALLOW_UNATTESTED_VERDICT"] = "1"
        self.env["SANCAI_ALLOW_CARD_TIER_OVERRIDE"] = "1"
        self.env["SANCAI_ALLOW_NONINTERACTIVE_MINT"] = "1"
        self.git("init", "-q")
        self.git("config", "user.email", "t@t")
        self.git("config", "user.name", "t")
        (pathlib.Path(self.tmp) / "a.txt").write_text("base\n")
        (pathlib.Path(self.tmp) / "b.txt").write_text("base\n")
        self.git("add", ".")
        self.git("commit", "-qm", "base")
        self.intent = pathlib.Path(self.tmp) / "intent.json"
        self.intent.write_text(json.dumps({
            "id": "INT-001",
            "version": 1,
            "goal": "change a.txt so the acceptance command exits zero",
            "non_goals": ["b.txt"],
            "acceptance": [{
                "id": "AC-1",
                "check": "command",
                "run": "grep -q changed a.txt",
                "expect": "exit_code == 0",
            }],
            "manual_ac_ratio": 0.0,
            "owned_files": ["a.txt"],
            "risk_policy_ref": "policy/risk@1",
            "budget": {"human_rounds": 3},
        }))
        self.run_script("sancai_state.py", "init", "--run", "001-test",
                        "--intent", "intent.json", "--session-id", "s1")
        self.run_script("sancai_intent.py", "record", "--run", "001-test",
                        "--status", "aligned", "--answers", "clear",
                        "--session-id", "s1", check=True)
        intent_card = self.bind_card("intent", "--run", "001-test")
        self.run_script("sancai_state.py", "sign", "--run", "001-test",
                        "--session-id", "s1", "--message", "confirmed",
                        "--card-id", intent_card["card_id"],
                        "--card-code", intent_card["card_code"], check=True)
        self.run_script("sancai_state.py", "activate", "--run", "001-test")

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def git(self, *args):
        return subprocess.run(["git", *args], cwd=self.tmp, capture_output=True, text=True)

    def run_script(self, name, *args, check=False):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / name), *args],
            cwd=self.tmp, capture_output=True, text=True, env=self.env,
        )
        if check and proc.returncode != 0:
            self.fail(f"{name} failed: {proc.stdout}\n{proc.stderr}")
        return proc

    def start_execution(self):
        self.run_script("sancai_state.py", "transition", "--to", "executing", check=True)
        self.run_script("sancai_state.py", "add-wo", "--id", "WO-001",
                        "--files", "a.txt", "--reversible", "true", check=True)
        self.run_script("sancai_state.py", "claim", "--wo", "WO-001", check=True)
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "in_progress", check=True)

    def prepare_verifiable_evidence(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script(
            "sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001",
            check=True,
        )
        self.run_script(
            "sancai_state.py", "wo-transition", "--wo", "WO-001",
            "--to", "for_review", check=True,
        )
        self.env.pop("SANCAI_ALLOW_UNATTESTED_VERDICT", None)
        token = self.run_script(
            "sancai_verdict.py", "prepare",
            "--run", "001-test", "--wo", "WO-001", check=True,
        ).stdout.strip()
        self.run_script(
            "sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
            "--verdict", "pass", "--session-id", "v", "--context-id", "ctx-v",
            "--prompt-hash", "h", "--verifier-token", token, check=True,
        )

    def test_full_lifecycle(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        proc = self.run_script("sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_script("sancai_verdict.py", "write", "--run", "001-test",
                               "--wo", "WO-001", "--verdict", "pass",
                               "--session-id", "sess-v", "--context-id", "ctx-v",
                               "--prompt-hash", "sha256:x")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        proc = self.run_script("sancai_gate.py", "--run", "001-test",
                               "--wo", "WO-001", "--apply")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        accept_card = self.bind_card("accept", "--run", "001-test")
        proc = self.run_script("sancai_state.py", "accept", "--message", "confirmed",
                               "--session-id", "s-accept",
                               "--card-id", accept_card["card_id"],
                               "--card-code", accept_card["card_code"])
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        status = json.loads(self.run_script("sancai_state.py", "status", "--run", "001-test", "--json").stdout)
        self.assertEqual(status["state"], "accepted")
        self.assertEqual(status["work_orders"]["WO-001"]["state"], "verified")

    def test_tty_sign_guard_is_optional(self):
        intent = pathlib.Path(self.tmp) / ".sancai" / "runs" / "001-test" / "L3-intent" / "intent.json"
        unsigned = json.loads(intent.read_text())
        unsigned.pop("approval", None)
        unsigned_path = pathlib.Path(self.tmp) / "unsigned-intent.json"
        unsigned_path.write_text(json.dumps(unsigned))
        self.run_script("sancai_state.py", "abandon", "--run", "001-test",
                        "--reason", "superseded by 002-tty", check=True)
        self.run_script("sancai_state.py", "init", "--run", "002-tty",
                        "--intent", str(unsigned_path), "--takeover", check=True)
        self.run_script("sancai_intent.py", "record", "--run", "002-tty",
                        "--status", "aligned", "--answers", "clear",
                        "--session-id", "sess-h", check=True)
        self.run_script("sancai_state.py", "activate", "--run", "002-tty", check=True)
        tty_card = self.bind_card("intent", "--run", "002-tty")
        env = dict(self.env)
        env["SANCAI_REQUIRE_TTY_SIGN"] = "1"
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_state.py"), "sign",
             "--run", "002-tty", "--session-id", "sess-h", "--message", "confirmed",
             "--card-id", tty_card["card_id"],
             "--card-code", tty_card["card_code"]],
            cwd=self.tmp, capture_output=True, text=True, env=env,
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("SANCAI_REQUIRE_TTY_SIGN", proc.stderr)

    def test_transition_requires_clean_tree(self):
        a = pathlib.Path(self.tmp) / "a.txt"
        a.write_text(a.read_text() + "uncommitted\n")
        proc = self.run_script("sancai_state.py", "transition", "--to", "executing")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("uncommitted tracked changes", proc.stderr + proc.stdout)

    def test_transition_ignores_sancai_changes(self):
        ledger = pathlib.Path(self.tmp) / ".sancai" / "project" / "backlog.json"
        ledger.parent.mkdir(parents=True, exist_ok=True)
        ledger.write_text("{}\n")
        self.git("add", ".sancai/project/backlog.json")
        self.git("commit", "-qm", "ledger")
        ledger.write_text('{"new": "todo"}\n')
        self.run_script("sancai_state.py", "transition", "--to", "executing",
                        check=True)

    def test_overlap_rejected(self):
        self.run_script("sancai_state.py", "transition", "--to", "executing", check=True)
        self.run_script("sancai_state.py", "add-wo", "--id", "WO-001",
                        "--files", "a.txt", check=True)
        proc = self.run_script("sancai_state.py", "add-wo", "--id", "WO-002",
                               "--files", "a.txt")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("overlap", proc.stderr)

    def test_capability(self):
        self.start_execution()
        self.assertEqual(self.run_script("sancai_capability.py", "check",
                                         "--tool", "Write", "--path", "a.txt").returncode, 0)
        self.assertNotEqual(self.run_script("sancai_capability.py", "check",
                                            "--tool", "Write", "--path", "b.txt").returncode, 0)
        self.assertEqual(self.run_script("sancai_capability.py", "check",
                                         "--tool", "Bash", "--command", "npm test").returncode, 0)
        self.assertNotEqual(self.run_script("sancai_capability.py", "check",
                                            "--tool", "Bash", "--command", "rm -rf /").returncode, 0)
        self.assertNotEqual(self.run_script("sancai_capability.py", "check",
                                            "--tool", "SomeNewTool").returncode, 0)

    def test_bash_policy_rejects_residual_bypasses(self):
        self.start_execution()
        cases = [
            "npm test; rm -rf victim",
            "find . -fprint victim",
            "git diff --output=victim",
            "git commit -o a.txt",
            "cat /etc/passwd",
            "./sancai_capability.py check --tool Bash --command 'npm test'",
        ]
        for command in cases:
            proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                                   "--command", command, "--run", "001-test")
            self.assertNotEqual(proc.returncode, 0, command)

    def test_token_allows_irreversible_and_binds_diff(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        diff = self.run_script("sancai_capability.py", "diff-sha").stdout.strip()
        self.assertEqual(len(diff), 64)
        token = self.run_script("sancai_capability.py", "mint", "--run", "001-test",
                                "--action", "rm -rf build", "--diff-sha", diff).stdout.strip()
        self.assertTrue(os.path.isfile(token))
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                               "--command", "rm -rf build", "--run", "001-test")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed again\n")
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                               "--command", "rm -rf build", "--run", "001-test")
        self.assertNotEqual(proc.returncode, 0)

    def test_verdict_requires_evidence(self):
        self.start_execution()
        proc = self.run_script("sancai_verdict.py", "write", "--run", "001-test",
                               "--wo", "WO-001", "--verdict", "pass",
                               "--session-id", "s", "--context-id", "ctx-s", "--prompt-hash", "h")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("evidence not found", proc.stderr)

    def test_escalation_dedupe_and_approve(self):
        self.start_execution()
        args = ["new", "--run", "001-test", "--wo", "WO-001", "--type", "out_of_scope",
                "--what-tried", "edit b.txt", "--evidence", "diff", "--blocking"]
        first = self.run_script("sancai_escalate.py", *args)
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = self.run_script("sancai_escalate.py", *args)
        self.assertIn("duplicate", second.stdout)
        listing = self.run_script("sancai_escalate.py", "list", "--run", "001-test")
        self.assertIn("ESC-001", listing.stdout)
        card = self.bind_card("approve", "--run", "001-test", "--esc", "ESC-001")
        approved = self.run_script("sancai_escalate.py", "approve", "--run", "001-test",
                                   "--id", "ESC-001", "--message", "confirmed",
                                   "--card-id", card["card_id"],
                                   "--card-code", card["card_code"])
        self.assertEqual(approved.returncode, 0, approved.stdout + approved.stderr)

    def test_human_approval_requires_explicit_phrase(self):
        self.start_execution()
        self.run_script("sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
                        "--type", "out_of_scope", "--what-tried", "edit b.txt",
                        "--evidence", "diff", "--blocking", check=True)
        card = self.bind_card("approve", "--run", "001-test", "--esc", "ESC-001")
        vague = self.run_script("sancai_escalate.py", "approve", "--run", "001-test",
                                "--id", "ESC-001", "--message", "ok",
                                "--card-id", card["card_id"],
                                "--card-code", card["card_code"])
        self.assertNotEqual(vague.returncode, 0)
        explicit = self.run_script("sancai_escalate.py", "approve", "--run", "001-test",
                                   "--id", "ESC-001", "--message", "approved",
                                   "--card-id", card["card_id"],
                                   "--card-code", card["card_code"])
        self.assertEqual(explicit.returncode, 0, explicit.stdout + explicit.stderr)

    def test_human_reject_requires_reason(self):
        self.start_execution()
        self.run_script("sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
                        "--type", "out_of_scope", "--what-tried", "edit b.txt",
                        "--evidence", "diff", "--blocking", check=True)
        card = self.bind_card("approve", "--run", "001-test", "--esc", "ESC-001")
        no_reason = self.run_script("sancai_escalate.py", "reject", "--run", "001-test",
                                    "--id", "ESC-001", "--reason", "  ",
                                    "--card-id", card["card_id"],
                                    "--card-code", card["card_code"])
        self.assertNotEqual(no_reason.returncode, 0)
        rejected = self.run_script("sancai_escalate.py", "reject", "--run", "001-test",
                                   "--id", "ESC-001", "--reason", "plan risk too high",
                                   "--card-id", card["card_id"],
                                   "--card-code", card["card_code"])
        self.assertEqual(rejected.returncode, 0, rejected.stdout + rejected.stderr)
        esc = json.loads((pathlib.Path(self.tmp) / ".sancai" / "runs" / "001-test"
                          / "L3-intent" / "decisions" / "escalations" / "ESC-001.json").read_text())
        self.assertEqual(esc["status"], "rejected")


    def graph(self, *args):
        proc = self.run_script("sancai_graph.py", *args, check=True)
        return json.loads(proc.stdout)

    def card(self, *args):
        proc = self.run_script("sancai_card.py", *args, check=True)
        return json.loads(proc.stdout)

    def bind_card(self, kind, *args, tier="T0"):
        """Render and persist a card, returning it with card_id/card_code."""
        proc = self.run_script("sancai_card.py", kind, *args, "--json",
                               "--tier", tier, check=True)
        return json.loads(proc.stdout)

    def test_graph_position_and_intent_card(self):
        pos = self.graph("position", "--run", "001-test", "--json")
        self.assertEqual(pos["state"], "planning")
        self.assertEqual(pos["stage"], "Requirements")
        self.assertEqual(pos["layer"], "L3")
        card = self.card("current", "--run", "001-test", "--json")
        self.assertEqual(card["type"], "intent")
        self.assertEqual([o["label"] for o in card["options"]], ["Start", "Edit", "Cancel"])

    def test_graph_rejection_and_metrics(self):
        self.start_execution()
        a = pathlib.Path(self.tmp) / "a.txt"
        a.write_text("changed\n")
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        self.run_script("sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001", check=True)
        self.run_script("sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
                        "--verdict", "fail", "--session-id", "v1", "--context-id", "ctx-1",
                        "--prompt-hash", "h1",
                        check=True)
        failed = self.run_script("sancai_gate.py", "--run", "001-test",
                                 "--wo", "WO-001", "--apply")
        self.assertNotEqual(failed.returncode, 0)

        self.run_script("sancai_state.py", "claim", "--wo", "WO-001", check=True)
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "in_progress", check=True)
        a.write_text("changed again\n")
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        self.run_script("sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001", check=True)
        self.run_script("sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
                        "--verdict", "pass", "--session-id", "v2", "--context-id", "ctx-2",
                        "--prompt-hash", "h2",
                        check=True)
        self.run_script("sancai_gate.py", "--run", "001-test",
                        "--wo", "WO-001", "--apply", check=True)

        attempts = self.graph("attempts", "--run", "001-test", "--wo", "WO-001", "--json")
        self.assertEqual(len(attempts), 2)
        self.assertEqual(attempts[0]["id"], "ATT-001")
        self.assertEqual(attempts[1]["id"], "ATT-002")
        metrics = self.graph("metrics", "--run", "001-test", "--json")
        self.assertEqual(metrics["attempts"], 2)
        self.assertEqual(metrics["rework"], 1)
        self.assertEqual(metrics["rejections"], 1)
        shown = self.run_script("sancai_graph.py", "show", "--run", "001-test", check=True)
        self.assertIn("ATT-001", shown.stdout)
        self.assertIn("ATT-002", shown.stdout)
        self.assertIn("GATE-WO-001", shown.stdout)

    def test_card_approve_then_accept(self):
        self.start_execution()
        self.run_script("sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
                        "--type", "irreversible", "--what-tried", "force push",
                        "--evidence", "diff", "--blocking", check=True)
        card = self.bind_card("current", "--run", "001-test")
        self.assertEqual(card["type"], "approve")
        self.assertEqual(card["trigger"], "ESC-001")
        self.assertEqual(len(card["options"]), 4)
        self.assertEqual(card["layer"], "L3")

        self.run_script("sancai_escalate.py", "approve", "--run", "001-test",
                        "--id", "ESC-001", "--message", "confirmed",
                        "--card-id", card["card_id"],
                        "--card-code", card["card_code"], check=True)
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        self.run_script("sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001", check=True)
        self.run_script("sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
                        "--verdict", "pass", "--session-id", "sv", "--context-id", "ctx-sv",
                        "--prompt-hash", "h",
                        check=True)
        self.run_script("sancai_gate.py", "--run", "001-test",
                        "--wo", "WO-001", "--apply", check=True)

        card = self.card("current", "--run", "001-test", "--json")
        self.assertEqual(card["type"], "accept")
        self.assertEqual(card["layer"], "L3")
        self.assertEqual(len(card["options"]), 3)

    def test_card_out_of_scope_and_ambiguous(self):
        self.start_execution()
        self.run_script("sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
                        "--type", "out_of_scope", "--what-tried", "edit b.txt",
                        "--evidence", "diff", "--blocking", check=True)
        card = self.bind_card("current", "--run", "001-test")
        self.assertEqual(card["type"], "out-of-scope")
        self.assertEqual(card["trigger"], "ESC-001")

        self.run_script("sancai_escalate.py", "approve", "--run", "001-test",
                        "--id", "ESC-001", "--message", "confirmed",
                        "--card-id", card["card_id"],
                        "--card-code", card["card_code"], check=True)
        self.run_script("sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
                        "--type", "spec_ambiguous", "--what-tried", "two designs",
                        "--evidence", "notes", "--option", "A: smaller",
                        "--option", "B: complete", "--blocking", check=True)
        card = self.card("current", "--run", "001-test", "--json")
        self.assertEqual(card["type"], "ambiguous")
        self.assertEqual(card["trigger"], "ESC-002")
        self.assertEqual(len(card["options"]), 3)

    def test_card_blocked(self):
        self.start_execution()
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "blocked", check=True)
        card = self.card("current", "--run", "001-test", "--json")
        self.assertEqual(card["type"], "blocked")
        self.assertEqual(card["trigger"], "WO-001")
        self.assertEqual(card["layer"], "L3")
        self.assertEqual(len(card["options"]), 3)

    def test_bash_suffix_and_shell_meta_denied(self):
        self.start_execution()
        commands = [
            "npm test; rm -rf victim",
            "npm test && rm -rf victim",
            "npm test || rm -rf victim",
            "npm test `rm -rf victim`",
            "npm test $(rm -rf victim)",
            "npm test | tee /tmp/x",
        ]
        for cmd in commands:
            proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                                   "--command", cmd, "--run", "001-test")
            self.assertNotEqual(proc.returncode, 0, cmd)

    def test_agent_cannot_self_mint(self):
        self.start_execution()
        direct = f"{sys.executable} {SCRIPTS / 'sancai_capability.py'} mint --run 001-test --action 'rm -rf build' --diff-sha x"
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                               "--command", direct, "--run", "001-test")
        self.assertNotEqual(proc.returncode, 0)
        via_uv = f"uv run python {SCRIPTS / 'sancai_capability.py'} mint"
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                               "--command", via_uv, "--run", "001-test")
        self.assertNotEqual(proc.returncode, 0)

    def test_token_single_use(self):
        self.start_execution()
        diff = self.run_script("sancai_capability.py", "diff-sha").stdout.strip()
        self.run_script("sancai_capability.py", "mint", "--run", "001-test",
                        "--action", "rm -rf build", "--diff-sha", diff, check=True)
        first = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                                "--command", "rm -rf build", "--run", "001-test")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        second = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                                 "--command", "rm -rf build", "--run", "001-test")
        self.assertNotEqual(second.returncode, 0)
        self.assertIn("consumed", second.stdout + second.stderr)

    def test_state_machine_rejects_skips(self):
        proc = self.run_script("sancai_state.py", "transition", "--to", "reviewing")
        self.assertNotEqual(proc.returncode, 0)
        self.start_execution()
        proc = self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                               "--to", "verified")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("sancai_gate", proc.stderr)

    def test_verifier_context_must_differ(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        self.run_script("sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001", check=True)
        proc = self.run_script("sancai_verdict.py", "write", "--run", "001-test",
                               "--wo", "WO-001", "--verdict", "pass",
                               "--session-id", "v", "--context-id", "s1",
                               "--prompt-hash", "h")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("context", proc.stderr)

    def test_blocking_finding_blocks_gate_and_accept(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        self.run_script("sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001", check=True)
        proc = self.run_script("sancai_verdict.py", "write", "--run", "001-test",
                               "--wo", "WO-001", "--verdict", "pass",
                               "--session-id", "v", "--context-id", "ctx-v",
                               "--prompt-hash", "h", "--finding", "blocker|a.txt:1|missing test|add test")
        self.assertNotEqual(proc.returncode, 0)
        self.run_script("sancai_verdict.py", "write", "--run", "001-test",
                        "--wo", "WO-001", "--verdict", "fail",
                        "--session-id", "v", "--context-id", "ctx-v",
                        "--prompt-hash", "h", "--finding", "blocker|a.txt:1|missing test|add test", check=True)
        failed = self.run_script("sancai_gate.py", "--run", "001-test",
                                 "--wo", "WO-001", "--apply")
        self.assertNotEqual(failed.returncode, 0)
        accept_card = self.bind_card("accept", "--run", "001-test")
        accepted = self.run_script("sancai_state.py", "accept", "--message", "ok",
                                   "--session-id", "s-accept",
                                   "--card-id", accept_card["card_id"],
                                   "--card-code", accept_card["card_code"])
        self.assertNotEqual(accepted.returncode, 0)

    def test_hook_denies_write_outside_executing(self):
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "tool_name": "Write",
            "tool_input": {"file_path": os.path.join(self.tmp, "a.txt")},
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
            cwd=self.tmp, input=payload, capture_output=True, text=True, env=self.env,
        )
        self.assertEqual(proc.returncode, 0)
        output = json.loads(proc.stdout)
        self.assertEqual(output.get("hookSpecificOutput", {}).get("permissionDecision"), "deny")

    def test_hook_asks_for_decide_while_executing_with_claim(self):
        self.start_execution()
        commands = [
            (
                f"python3 {SCRIPTS / 'sancai_decide.py'} approve "
                "--run 001-test --id ESC-001 --message approved "
                "--card-id CARD-x --card-code y"
            ),
            (
                f"python3 {SCRIPTS / 'sancai_decide.py'} mint "
                "--run 001-test --action 'git push' --diff-sha abc"
            ),
            (
                f"python3 {SCRIPTS / 'sancai_decide.py'} abandon "
                "--run 001-test --reason 'scope changed'"
            ),
            (
                f"python3 {SCRIPTS / 'sancai_decide.py'} verifier-prepare "
                "--run 001-test --wo WO-001"
            ),
            (
                f"python3 {SCRIPTS / 'sancai_decide.py'} budget-grant "
                "--run 001-test --field max_attempts --to 12"
            ),
        ]
        for command in commands:
            payload = json.dumps({
                "cwd": self.tmp,
                "session_id": "s1",
                "tool_name": "Bash",
                "tool_input": {"command": command},
            })
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
                cwd=self.tmp, input=payload, capture_output=True, text=True,
                env=self.env,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            output = json.loads(proc.stdout)
            self.assertEqual(
                output.get("hookSpecificOutput", {}).get("permissionDecision"),
                "ask",
                command,
            )

    def test_state_abandon_requires_human_decision(self):
        command = (
            f"python3 {SCRIPTS / 'sancai_state.py'} abandon "
            "--run 001-test --reason 'scope changed'"
        )
        proc = self.run_script(
            "sancai_capability.py", "check", "--tool", "Bash",
            "--command", command,
        )
        self.assertIn("DENY", proc.stdout)
        self.assertIn("human decision", proc.stdout + proc.stderr)

    def test_init_refuses_while_another_run_is_open(self):
        self.start_execution()
        intent = pathlib.Path(self.tmp) / ".sancai/runs/001-test/L3-intent/intent.json"
        proc = self.run_script(
            "sancai_state.py", "init", "--run", "002-new",
            "--intent", str(intent),
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("active run is still open", proc.stderr + proc.stdout)

    def test_terminal_run_rejects_mutations(self):
        self.start_execution()
        self.run_script(
            "sancai_state.py", "abandon", "--reason", "test", check=True,
        )
        commands = [
            ("sancai_state.py", "add-wo", "--id", "WO-002",
             "--files", "a.txt"),
            ("sancai_state.py", "claim", "--wo", "WO-001"),
            ("sancai_state.py", "event", "--type", "note"),
            ("sancai_state.py", "progress", "--item", "late"),
        ]
        for name, *args in commands:
            proc = self.run_script(name, *args)
            out = proc.stderr + proc.stdout
            self.assertNotEqual(proc.returncode, 0, f"{name} {args}")
            self.assertTrue(
                "abandoned" in out or "no active Sancai run" in out,
                f"{name} {args}: {out}",
            )

        proc = self.run_script(
            "sancai_gate.py", "--run", "001-test", "--wo", "WO-001", "--apply",
        )
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("abandoned", proc.stderr + proc.stdout)

    def test_hidden_check_blocks_g0(self):
        self.start_execution()
        intent_path = pathlib.Path(self.tmp) / ".sancai/runs/001-test/L3-intent/intent.json"
        intent = json.loads(intent_path.read_text())
        intent["hidden_checks"] = [{
            "id": "H-1",
            "check": "command",
            "run": "false",
            "expect": "exit_code == 0",
        }]
        intent_path.write_text(json.dumps(intent))
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        proc = self.run_script(
            "sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001",
        )
        self.assertNotEqual(proc.returncode, 0)
        evidence = json.loads(
            (pathlib.Path(self.tmp)
             / ".sancai/runs/001-test/L2-harness/evidence/WO-001.json").read_text()
        )
        self.assertFalse(evidence["success"])
        self.assertEqual(evidence["hidden_passed"], 0)

    def test_read_and_git_escape_flags_are_denied(self):
        self.start_execution()
        commands = [
            "cat ~/.ssh/id_rsa",
            "rg x $HOME/.ssh",
            "sed -n 1p /etc/passwd",
            "git branch -D main",
            "git diff --no-index /etc/passwd /dev/null",
            "rg --pre 'cat' x .",
        ]
        for command in commands:
            proc = self.run_script(
                "sancai_capability.py", "check", "--tool", "Bash",
                "--command", command,
            )
            self.assertIn("DENY", proc.stdout, command)

    def test_verifier_token_is_required_and_single_use(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script(
            "sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001",
            check=True,
        )
        self.env.pop("SANCAI_ALLOW_UNATTESTED_VERDICT", None)
        write_args = (
            "--run", "001-test", "--wo", "WO-001", "--verdict", "pass",
            "--session-id", "v", "--context-id", "ctx-v", "--prompt-hash", "h",
        )
        denied = self.run_script("sancai_verdict.py", "write", *write_args)
        self.assertNotEqual(denied.returncode, 0)
        self.assertIn("verifier token required", denied.stderr + denied.stdout)

        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        prepare = self.run_script(
            "sancai_verdict.py", "prepare",
            "--run", "001-test", "--wo", "WO-001", check=True,
        )
        token = prepare.stdout.strip()
        accepted = self.run_script(
            "sancai_verdict.py", "write", *write_args,
            "--verifier-token", token, check=True,
        )
        self.assertEqual(accepted.returncode, 0)
        replay = self.run_script(
            "sancai_verdict.py", "write", *write_args,
            "--verifier-token", token,
        )
        self.assertNotEqual(replay.returncode, 0)
        self.assertIn("already used", replay.stderr + replay.stdout)

    def test_verifier_token_not_burned_on_invalid_verdict(self):
        self.start_execution()
        self.run_script(
            "sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001",
        )
        self.env.pop("SANCAI_ALLOW_UNATTESTED_VERDICT", None)
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        token = self.run_script(
            "sancai_verdict.py", "prepare",
            "--run", "001-test", "--wo", "WO-001", check=True,
        ).stdout.strip()
        invalid = self.run_script(
            "sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
            "--verdict", "pass", "--session-id", "v", "--context-id", "s1",
            "--prompt-hash", "h", "--verifier-token", token,
        )
        self.assertNotEqual(invalid.returncode, 0)
        self.assertIn("context", invalid.stderr + invalid.stdout)
        valid = self.run_script(
            "sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
            "--verdict", "pass", "--session-id", "v", "--context-id", "ctx-v",
            "--prompt-hash", "h", "--verifier-token", token, check=True,
        )
        self.assertEqual(valid.returncode, 0)

    def test_verifier_prepare_is_human_only(self):
        command = (
            f"python3 {SCRIPTS / 'sancai_verdict.py'} prepare "
            "--run 001-test --wo WO-001"
        )
        proc = self.run_script(
            "sancai_capability.py", "check", "--tool", "Bash",
            "--command", command,
        )
        self.assertIn("DENY", proc.stdout)
        self.assertIn("human decision", proc.stdout + proc.stderr)

    def test_intent_card_shows_acceptance_commands(self):
        proc = self.run_script(
            "sancai_card.py", "intent", "--run", "001-test", "--json",
            check=True,
        )
        card = json.loads(proc.stdout)
        self.assertTrue(
            any("grep -q changed" in line for line in card["what"]),
            card["what"],
        )

    def test_low_dwell_tier_is_clamped_without_override(self):
        env = dict(self.env)
        env.pop("SANCAI_ALLOW_CARD_TIER_OVERRIDE", None)
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_card.py"), "intent",
             "--run", "001-test", "--tier", "T0", "--json"],
            cwd=self.tmp, capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertEqual(json.loads(proc.stdout)["tier"], "T2")

    def test_subagent_stop_only_releases_the_verifier_claim(self):
        self.start_execution()
        for agent_type in ("general-purpose", "sancai-verifier"):
            payload = json.dumps({
                "cwd": self.tmp,
                "session_id": "s1",
                "agent_type": agent_type,
            })
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--subagent-stop"],
                cwd=self.tmp, input=payload, capture_output=True, text=True,
                env=self.env,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("permissionDecision", proc.stdout)
            self.assertNotIn('"decision"', proc.stdout)
            run_data = json.loads(pathlib.Path(
                self.tmp, ".sancai/runs/001-test/L2-harness/run.json"
            ).read_text())
            if agent_type == "sancai-verifier":
                self.assertIsNone(run_data["claim"])
                self.assertEqual(
                    run_data["work_orders"]["WO-001"]["state"],
                    "changes_requested",
                )
            else:
                self.assertIsNotNone(run_data["claim"])

    def test_verifier_stop_writes_attestation(self):
        self.start_execution()
        verdict = pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/verdicts/WO-001.json"
        )
        verdict.write_text(json.dumps({"evidence_sha": "sha256:evidence"}))
        transcript = pathlib.Path(self.tmp, "verifier-transcript.jsonl")
        transcript.write_text('{"type":"assistant"}\n')
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "agent_id": "agent-v",
            "agent_type": "sancai-verifier",
            "transcript_path": str(transcript),
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--subagent-stop"],
            cwd=self.tmp, input=payload, capture_output=True, text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("block", proc.stdout)
        attest = json.loads(pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/verifier/WO-001.attest.json"
        ).read_text())
        self.assertEqual(attest["agent_type"], "sancai-verifier")
        self.assertEqual(attest["evidence_sha"], "sha256:evidence")
        self.assertEqual(len(attest["verdict_sha"]), 64)
        self.assertEqual(len(attest["transcript_sha"]), 64)

    def test_gate_requires_verifier_attestation(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script(
            "sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001",
            check=True,
        )
        self.run_script(
            "sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
            "--verdict", "pass", "--session-id", "v", "--context-id", "ctx-v",
            "--prompt-hash", "h", check=True,
        )
        self.env.pop("SANCAI_ALLOW_UNATTESTED_VERDICT", None)
        proc = self.run_script(
            "sancai_gate.py", "--run", "001-test", "--wo", "WO-001", "--apply",
        )
        self.assertNotEqual(proc.returncode, 0)
        gate = json.loads(pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/gates/WO-001.json"
        ).read_text())
        self.assertEqual(gate["result"], "blocked")
        self.assertTrue(
            any("attestation" in reason for reason in gate["reasons"]),
            gate["reasons"],
        )

    def test_verifier_stop_prefers_agent_transcript(self):
        self.start_execution()
        verdict = pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/verdicts/WO-001.json"
        )
        verdict.parent.mkdir(parents=True, exist_ok=True)
        verdict.write_text(json.dumps({"evidence_sha": "sha256:evidence"}))
        agent = pathlib.Path(self.tmp, "agent-transcript.jsonl")
        agent.write_text('{"type":"agent"}\n')
        session = pathlib.Path(self.tmp, "session-transcript.jsonl")
        session.write_text('{"type":"session"}\n')
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "agent_id": "agent-v",
            "agent_type": "sancai-verifier",
            "agent_transcript_path": str(agent),
            "transcript_path": str(session),
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--subagent-stop"],
            cwd=self.tmp, input=payload, capture_output=True, text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        attest = json.loads(pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/verifier/WO-001.attest.json"
        ).read_text())
        self.assertEqual(attest["transcript_kind"], "agent")
        self.assertEqual(attest["transcript"], str(agent))
        self.assertEqual(
            attest["transcript_sha"],
            hashlib.sha256(agent.read_bytes()).hexdigest(),
        )

    def test_gate_tolerates_session_transcript_growth(self):
        self.prepare_verifiable_evidence()
        transcript_dir = tempfile.mkdtemp(prefix="sancai-transcript-")
        self.addCleanup(shutil.rmtree, transcript_dir, ignore_errors=True)
        transcript = pathlib.Path(transcript_dir, "session-transcript.jsonl")
        transcript.write_text('{"type":"assistant"}\n')
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "agent_id": "agent-v",
            "agent_type": "sancai-verifier",
            "transcript_path": str(transcript),
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--subagent-stop"],
            cwd=self.tmp, input=payload, capture_output=True, text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        attest = json.loads(pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/verifier/WO-001.attest.json"
        ).read_text())
        self.assertEqual(attest["transcript_kind"], "session")
        transcript.write_text(transcript.read_text() + '{"type":"user"}\n')
        proc = self.run_script(
            "sancai_gate.py", "--run", "001-test", "--wo", "WO-001", "--apply",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_gate_rejects_agent_transcript_tamper(self):
        self.prepare_verifiable_evidence()
        transcript_dir = tempfile.mkdtemp(prefix="sancai-transcript-")
        self.addCleanup(shutil.rmtree, transcript_dir, ignore_errors=True)
        transcript = pathlib.Path(transcript_dir, "agent-transcript.jsonl")
        transcript.write_text('{"type":"assistant"}\n')
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "agent_id": "agent-v",
            "agent_type": "sancai-verifier",
            "agent_transcript_path": str(transcript),
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--subagent-stop"],
            cwd=self.tmp, input=payload, capture_output=True, text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        transcript.write_text(transcript.read_text() + '{"type":"tampered"}\n')
        proc = self.run_script(
            "sancai_gate.py", "--run", "001-test", "--wo", "WO-001", "--apply",
        )
        self.assertNotEqual(proc.returncode, 0)
        gate = json.loads(pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/gates/WO-001.json"
        ).read_text())
        self.assertTrue(
            any("transcript changed" in reason for reason in gate["reasons"]),
            gate["reasons"],
        )

    def test_verifier_stop_without_claim_blocks_in_strict_mode(self):
        self.run_script("sancai_state.py", "transition", "--to", "executing", check=True)
        self.run_script("sancai_state.py", "add-wo", "--id", "WO-001",
                        "--files", "a.txt", "--reversible", "true", check=True)
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "agent_id": "agent-v",
            "agent_type": "sancai-verifier",
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--subagent-stop"],
            cwd=self.tmp, input=payload, capture_output=True, text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn('"decision": "block"', proc.stdout)
        self.assertIn("without an active claim", proc.stdout)
        events = pathlib.Path(
            self.tmp, ".sancai/runs/001-test/audit/events.jsonl"
        ).read_text()
        self.assertIn("verifier_stop_without_claim", events)

    def test_verifier_stop_without_claim_is_advisory_when_not_strict(self):
        self.run_script("sancai_state.py", "transition", "--to", "executing", check=True)
        self.run_script("sancai_state.py", "add-wo", "--id", "WO-001",
                        "--files", "a.txt", "--reversible", "true", check=True)
        env = dict(self.env)
        env["SANCAI_STRICT"] = "0"
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "agent_id": "agent-v",
            "agent_type": "sancai-verifier",
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--subagent-stop"],
            cwd=self.tmp, input=payload, capture_output=True, text=True, env=env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn('"decision"', proc.stdout)
        self.assertIn("systemMessage", proc.stdout)
        self.assertIn("without an active claim", proc.stdout)

    def test_gate_requires_science_audit(self):
        self.start_execution()
        intent_path = pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L3-intent/intent.json"
        )
        intent = json.loads(intent_path.read_text())
        intent["science"] = {
            "required": True,
            "signals": ["formula"],
            "reasons": ["formula test"],
            "agents": ["researcher", "science-auditor"],
            "confidence": "high",
        }
        intent_path.write_text(json.dumps(intent))
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script(
            "sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001",
            check=True,
        )
        self.run_script(
            "sancai_verdict.py", "write", "--run", "001-test", "--wo", "WO-001",
            "--verdict", "pass", "--session-id", "v", "--context-id", "ctx-v",
            "--prompt-hash", "h", check=True,
        )
        self.env.pop("SANCAI_ALLOW_UNATTESTED_VERDICT", None)
        proc = self.run_script(
            "sancai_gate.py", "--run", "001-test", "--wo", "WO-001", "--apply",
        )
        self.assertNotEqual(proc.returncode, 0)
        gate = json.loads(pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L2-harness/gates/WO-001.json"
        ).read_text())
        self.assertTrue(
            any("science audit" in reason for reason in gate["reasons"]),
            gate["reasons"],
        )

    def test_hook_allows_research_writes_during_h1(self):
        research = pathlib.Path(
            self.tmp, ".sancai/runs/001-test/L3-intent/research/inspect.md"
        )
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "tool_name": "Write",
            "tool_input": {"file_path": str(research)},
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
            cwd=self.tmp, input=payload, capture_output=True, text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotIn("permissionDecision", proc.stdout)

    def test_subagent_types_are_stage_limited(self):
        def run_task(subtype):
            payload = json.dumps({
                "cwd": self.tmp,
                "session_id": "s1",
                "tool_name": "Task",
                "tool_input": {"subagent_type": subtype},
            })
            proc = subprocess.run(
                [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
                cwd=self.tmp, input=payload, capture_output=True, text=True,
                env=self.env,
            )
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            return proc.stdout

        self.assertNotIn("permissionDecision", run_task("sancai-explorer"))
        self.assertNotIn("permissionDecision", run_task("sancai-researcher"))
        self.assertIn("permissionDecision", run_task("sancai-science-auditor"))
        self.assertIn("permissionDecision", run_task("general-purpose"))
        self.start_execution()
        self.assertNotIn("permissionDecision", run_task("sancai-executor"))
        self.assertNotIn("permissionDecision", run_task("sancai-verifier"))
        self.assertIn("permissionDecision", run_task("sancai-explorer"))
        self.assertIn("permissionDecision", run_task("sancai-researcher"))
        self.assertIn("permissionDecision", run_task("sancai-science-auditor"))

    def run_pre_tool(self, payload):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
            cwd=self.tmp, input=json.dumps(payload), capture_output=True, text=True,
            env=self.env,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else {}

    def pause_run(self):
        run_path = pathlib.Path(self.tmp, ".sancai/runs/001-test/L2-harness/run.json")
        data = json.loads(run_path.read_text())
        control = data.setdefault("control", {})
        control["status"] = "paused"
        control["pause_reason"] = "test pause"
        run_path.write_text(json.dumps(data))

    def test_paused_run_denies_mutations(self):
        self.start_execution()
        self.pause_run()
        a = str(pathlib.Path(self.tmp) / "a.txt")
        for tool, tool_input in (
            ("Write", {"file_path": a}),
            ("MultiEdit", {"file_path": a, "edits": []}),
            ("Task", {"subagent_type": "sancai-executor"}),
            ("Bash", {"command": "git add a.txt"}),
        ):
            out = self.run_pre_tool({
                "cwd": self.tmp, "session_id": "s1",
                "tool_name": tool, "tool_input": tool_input,
            })
            self.assertEqual(
                out.get("hookSpecificOutput", {}).get("permissionDecision"), "deny",
                f"{tool} should be denied while paused: {out}",
            )
        out = self.run_pre_tool({
            "cwd": self.tmp, "session_id": "s1", "tool_name": "Bash",
            "tool_input": {"command": f"{sys.executable} {SCRIPTS / 'sancai_state.py'} status"},
        })
        self.assertNotEqual(
            out.get("hookSpecificOutput", {}).get("permissionDecision"), "deny",
            out,
        )

    def test_multiedit_and_mcp_fail_closed_outside_claim(self):
        a = str(pathlib.Path(self.tmp) / "a.txt")
        for tool, tool_input in (
            ("MultiEdit", {"file_path": a, "edits": []}),
            ("mcp__unknown__write", {}),
            ("mcp__github__merge_pr", {"pr": 1}),
        ):
            out = self.run_pre_tool({
                "cwd": self.tmp, "session_id": "s1",
                "tool_name": tool, "tool_input": tool_input,
            })
            self.assertEqual(
                out.get("hookSpecificOutput", {}).get("permissionDecision"), "deny",
                f"{tool} should fail closed: {out}",
            )

    def test_record_intent_requires_decide_entrypoint(self):
        direct = (
            f"{sys.executable} {SCRIPTS / 'sancai_state.py'} record-intent "
            "--run 001-test --message confirmed --session-id s1"
        )
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                               "--command", direct, "--run", "001-test")
        self.assertNotEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        via_decide = (
            f"{sys.executable} {SCRIPTS / 'sancai_decide.py'} record-intent "
            "--run 001-test --message confirmed --session-id s1"
        )
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                               "--command", via_decide, "--run", "001-test")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_gate_rejects_unknown_or_escaping_work_order(self):
        self.start_execution()
        run_path = pathlib.Path(self.tmp, ".sancai/runs/001-test/L2-harness/run.json")
        before = run_path.read_text()
        for wo in ("WO-999", "../run", "../../../../project/requirements"):
            proc = self.run_script("sancai_gate.py", "--run", "001-test",
                                   "--wo", wo, "--apply")
            self.assertNotEqual(proc.returncode, 0, f"{wo} should be rejected")
        self.assertEqual(run_path.read_text(), before)

    def test_hook_stop_blocks_without_session(self):
        payload = json.dumps({"cwd": self.tmp})
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--stop"],
            cwd=self.tmp, input=payload, capture_output=True, text=True, env=self.env,
        )
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(json.loads(proc.stdout).get("decision"), "block")

    def test_absolute_owned_path_allowed(self):
        self.start_execution()
        a = str(pathlib.Path(self.tmp) / "a.txt")
        b = str(pathlib.Path(self.tmp) / "b.txt")
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Write",
                               "--path", a, "--run", "001-test")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertNotEqual(self.run_script("sancai_capability.py", "check", "--tool", "Write",
                                            "--path", b, "--run", "001-test").returncode, 0)

    def test_git_add_checks_already_staged_files(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "b.txt").write_text("staged outside owned\n")
        self.git("add", "b.txt")
        proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                               "--command", "git add a.txt", "--run", "001-test")
        self.assertNotEqual(proc.returncode, 0)

    def test_run_branch_creation_allowed(self):
        self.start_execution()
        for cmd in ("git switch -c sancai/001-test",
                    "git checkout -b sancai/001-test"):
            proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                                   "--command", cmd, "--run", "001-test")
            self.assertEqual(proc.returncode, 0, cmd + "\n" + proc.stdout + proc.stderr)
        for cmd in ("git switch main", "git switch -c feature/x",
                    "git checkout -b main"):
            proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                                   "--command", cmd, "--run", "001-test")
            self.assertNotEqual(proc.returncode, 0, cmd)

    def test_arbitrary_run_targets_need_token(self):
        self.start_execution()
        for cmd in ("npm run deploy", "make deploy", "go run ./cmd/server"):
            proc = self.run_script("sancai_capability.py", "check", "--tool", "Bash",
                                   "--command", cmd, "--run", "001-test")
            self.assertNotEqual(proc.returncode, 0, cmd)


    def test_status_line_dedup_and_idle(self):
        payload = json.dumps({"cwd": self.tmp, "session_id": "s1"})

        def status_line():
            return subprocess.run(
                [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--status-line"],
                cwd=self.tmp, input=payload, capture_output=True, text=True, env=self.env,
            )

        first = status_line()
        self.assertIn("Sancai 001-test", first.stdout)
        self.assertIn("additionalContext", first.stdout)
        self.assertEqual(status_line().stdout.strip(), "")
        self.assertEqual(status_line().stdout.strip(), "")
        self.assertIn("additionalContext", status_line().stdout)

        os.remove(pathlib.Path(self.tmp) / ".sancai" / "active")
        self.assertEqual(status_line().stdout.strip(), "")

    def test_status_line_terminal_pointer(self):
        self.run_script("sancai_state.py", "abandon", "--reason", "test")
        active = pathlib.Path(self.tmp) / ".sancai" / "active"
        self.assertFalse(active.exists(), "abandon must clear the active pointer")
        payload = json.dumps({"cwd": self.tmp})
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--status-line"],
            cwd=self.tmp, input=payload, capture_output=True, text=True, env=self.env,
        )
        self.assertEqual(proc.stdout.strip(), "")

    def test_timeline_and_progress_card(self):
        self.start_execution()
        timeline = self.graph("timeline", "--run", "001-test", "--last", "5", "--json")
        self.assertTrue(timeline)
        self.assertIn("claimed", [e["event"] for e in timeline])
        proc = self.run_script("sancai_graph.py", "timeline", "--run", "001-test", "--last", "3")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("→", proc.stdout)
        card = self.run_script("sancai_card.py", "status", "--run", "001-test")
        self.assertEqual(card.returncode, 0, card.stderr)
        self.assertIn("Sancai progress", card.stdout)
        self.assertIn("read-only", card.stdout)

    def _verified_wo(self):
        self.start_execution()
        (pathlib.Path(self.tmp) / "a.txt").write_text("changed\n")
        self.run_script("sancai_state.py", "wo-transition", "--wo", "WO-001",
                        "--to", "for_review", check=True)
        self.run_script("sancai_check_ac.py", "--run", "001-test", "--wo", "WO-001", check=True)
        self.run_script("sancai_verdict.py", "write", "--run", "001-test",
                        "--wo", "WO-001", "--verdict", "pass",
                        "--session-id", "sess-v", "--context-id", "ctx-v",
                        "--prompt-hash", "sha256:x", check=True)
        self.run_script("sancai_gate.py", "--run", "001-test",
                        "--wo", "WO-001", "--apply", check=True)

    def test_gate_refuses_to_downgrade_a_verified_work_order(self):
        self._verified_wo()
        self.run_script("sancai_verdict.py", "write", "--run", "001-test",
                        "--wo", "WO-001", "--verdict", "fail",
                        "--session-id", "sess-v", "--context-id", "ctx-v",
                        "--prompt-hash", "sha256:x", check=True)
        proc = self.run_script("sancai_gate.py", "--run", "001-test",
                               "--wo", "WO-001", "--apply")
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("refusing to overwrite the verified gate", proc.stderr)
        status = json.loads(self.run_script(
            "sancai_state.py", "status", "--run", "001-test", "--json"
        ).stdout)
        self.assertEqual(status["work_orders"]["WO-001"]["state"], "verified")

    def test_accept_rejects_evidence_changed_after_the_gate(self):
        self._verified_wo()
        evidence = pathlib.Path(self.tmp) / ".sancai" / "runs" / "001-test" / "L2-harness" / "evidence" / "WO-001.json"
        data = json.loads(evidence.read_text())
        data["success"] = False
        evidence.write_text(json.dumps(data))
        card = self.bind_card("accept", "--run", "001-test")
        proc = self.run_script("sancai_state.py", "accept", "--message", "confirmed",
                               "--session-id", "s-accept",
                               "--card-id", card["card_id"],
                               "--card-code", card["card_code"])
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("changed after the gate", proc.stderr)

    def test_deny_reason_includes_status_line(self):
        self.start_execution()
        payload = json.dumps({
            "cwd": self.tmp,
            "session_id": "s1",
            "tool_name": "Write",
            "tool_input": {"file_path": str(pathlib.Path(self.tmp) / "b.txt")},
        })
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS / "sancai_hook.py"), "--pre-tool"],
            cwd=self.tmp, input=payload, capture_output=True, text=True, env=self.env,
        )
        self.assertEqual(proc.returncode, 0)
        reason = json.loads(proc.stdout)["hookSpecificOutput"]["permissionDecisionReason"]
        self.assertIn("Sancai 001-test", reason)


    def test_accept_card_shows_acceptance_evidence_and_non_goals(self):
        self._verified_wo()
        card = self.bind_card("accept", "--run", "001-test")
        display = card["display"]
        self.assertEqual(display["acceptance"][0]["id"], "AC-1")
        self.assertEqual(display["acceptance"][0]["status"], "passed")
        self.assertIn("evidence/WO-001.json", display["acceptance"][0]["evidence"])
        self.assertEqual(display["work_orders"][0]["gate"], "verified")
        self.assertEqual(display["non_goals"], ["b.txt"])
        self.assertEqual(display["gaps"], [])
        rendered = self.run_script(
            "sancai_card.py", "accept", "--run", "001-test", "--tier", "T0"
        ).stdout
        self.assertIn("Acceptance checks", rendered)
        self.assertIn("AC-1 passed", rendered)
        self.assertIn("Non-goals", rendered)

    def test_accept_card_display_is_not_part_of_the_signature(self):
        self._verified_wo()
        card = self.bind_card("accept", "--run", "001-test")
        path = (
            pathlib.Path(self.tmp) / ".sancai" / "runs" / "001-test"
            / "L3-intent" / "decisions" / "cards" / f"{card['card_id']}.json"
        )
        persisted = json.loads(path.read_text())
        persisted["display"]["non_goals"] = ["tampered"]
        path.write_text(json.dumps(persisted))
        proc = self.run_script(
            "sancai_card.py", "verify", "--run", "001-test",
            "--card-id", card["card_id"], "--json"
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertTrue(json.loads(proc.stdout)["verification"]["ok"])

    def test_status_brief_exposes_acceptance_and_gaps(self):
        self._verified_wo()
        status = json.loads(self.run_script(
            "sancai_state.py", "status", "--run", "001-test", "--json"
        ).stdout)
        brief = status["brief"]
        self.assertEqual(brief["acceptance"][0]["status"], "passed")
        self.assertEqual(brief["work_orders"][0]["state"], "verified")
        self.assertEqual(brief["gaps"], [])
        self.assertEqual(brief["next"], status["next"])

    def test_status_brief_lists_open_escalations_as_gaps(self):
        self._verified_wo()
        self.run_script(
            "sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
            "--type", "out_of_scope", check=True
        )
        status = json.loads(self.run_script(
            "sancai_state.py", "status", "--run", "001-test", "--json"
        ).stdout)
        self.assertTrue(any(
            "ESC-001 is open" in item for item in status["brief"]["gaps"]
        ))

    def test_status_html_contains_evidence_brief(self):
        self._verified_wo()
        out = pathlib.Path(self.tmp) / "status.html"
        self.run_script(
            "sancai_view.py", "html", "--kind", "status",
            "--run", "001-test", "--out", str(out), check=True
        )
        html = out.read_text()
        self.assertIn("<table>", html)
        self.assertIn("Acceptance checks", html)
        self.assertIn("AC-1", html)
        self.assertIn("evidence/WO-001.json", html)
        self.assertIn("WO-001", html)

    def test_status_html_escapes_finding_text(self):
        self._verified_wo()
        verdict_path = (
            pathlib.Path(self.tmp) / ".sancai" / "runs" / "001-test"
            / "L2-harness" / "verdicts" / "WO-001.json"
        )
        verdict = json.loads(verdict_path.read_text())
        verdict["findings"] = [{
            "severity": "minor",
            "summary": "<script>alert(1)</script>",
        }]
        verdict_path.write_text(json.dumps(verdict))
        out = pathlib.Path(self.tmp) / "status.html"
        self.run_script(
            "sancai_view.py", "html", "--kind", "status",
            "--run", "001-test", "--out", str(out), check=True
        )
        html = out.read_text()
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)

    def test_approve_card_shows_irreversible_operation_fields(self):
        self.start_execution()
        self.run_script(
            "sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
            "--type", "irreversible", "--action", "rm -rf build",
            "--target", "build/", "--diff-sha", "sha256:deadbeef",
            "--irreversible-effect", "deletes build output",
            "--rollback", "restore from cache", check=True
        )
        card = self.bind_card(
            "approve", "--run", "001-test", "--esc", "ESC-001"
        )
        raw = "\n".join(card["what"])
        self.assertIn("Action: rm -rf build", raw)
        self.assertIn("Target: build/", raw)
        self.assertIn("Diff: sha256:deadbeef", raw)
        self.assertIn("Irreversible effect: deletes build output", raw)
        self.assertIn("Rollback: restore from cache", raw)
        self.assertEqual(card["operation"]["action"], "rm -rf build")
        path = (
            pathlib.Path(self.tmp) / ".sancai" / "runs" / "001-test"
            / "L3-intent" / "decisions" / "cards" / f"{card['card_id']}.json"
        )
        payload = json.loads(path.read_text())["payload"]
        self.assertEqual(payload["action"], "rm -rf build")
        self.assertEqual(payload["target"], "build/")

    def test_approve_card_warns_when_operation_fields_are_missing(self):
        self.start_execution()
        self.run_script(
            "sancai_escalate.py", "new", "--run", "001-test", "--wo", "WO-001",
            "--type", "irreversible", check=True
        )
        card = self.bind_card(
            "approve", "--run", "001-test", "--esc", "ESC-001"
        )
        self.assertTrue(any(
            "Missing: Action, Target, Diff, Irreversible effect, Rollback" in item
            for item in card["what"]
        ))


if __name__ == "__main__":
    unittest.main()
