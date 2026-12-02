#!/usr/bin/env python3
"""Native-UI decision entrypoint.

The agent runs this after rendering a card. `sancai_hook.py --pre-tool` returns
`permissionDecision: "ask"`, so Claude Code shows its native permission prompt:
the human clicks Allow/Deny and never copies a command.

This wrapper is deliberately thin: it forwards to the same state/escalation
commands that `sancai_human.py` calls, so card binding, dwell, phrase checks, and
state guards stay in one place.

usage:
  sancai_decide.py record-intent --run R --message confirmed --session-id S
  sancai_decide.py sign    --run R --message confirmed --session-id S \
                         --card-id CARD-... --card-code ........
  sancai_decide.py approve --run R --id ESC-001 --message approved --session-id S \
                         --card-id CARD-... --card-code ........
  sancai_decide.py reject  --run R --id ESC-001 --reason "..." --session-id S \
                         --card-id CARD-... --card-code ........
  sancai_decide.py accept  --run R --message accepted --session-id S \
                         --card-id CARD-... --card-code ........ \
                         [--ack-findings] [--disposition defer:WO-005]
  sancai_decide.py abandon --run R --reason "..."
  sancai_decide.py mint    --run R --action "..." --diff-sha ... --ttl 600
  sancai_decide.py requirements-promote --id TODO-001 --acceptance-file ac.txt
  sancai_decide.py requirements-accept  --id REQ-001
  sancai_decide.py requirements-defer   --id TODO-001 --reason-file why.txt
  sancai_decide.py requirements-reject  --id REQ-001 --reason-file why.txt
"""
import argparse
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _run(script, subcommand, argv):
    cmd = [sys.executable, os.path.join(HERE, script), subcommand] + argv
    return subprocess.call(cmd)


def _session(value):
    return (
        value
        or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        or os.environ.get("CLAUDE_SESSION_ID", "")
    )


def _input_file_error(path, label):
    if not os.path.isfile(path):
        return f"{label} not found: {path}"
    return ""


def _requirements_decide(args):
    action = args.cmd.split("-", 1)[1]
    forwarded = [args.id]
    if action == "promote":
        if args.acceptance_file is not None:
            if not args.acceptance_file:
                print("sancai_decide.py: --acceptance-file must not be empty", file=sys.stderr)
                return 2
            problem = _input_file_error(args.acceptance_file, "acceptance file")
            if problem:
                print(f"sancai_decide.py: {problem}", file=sys.stderr)
                return 2
            forwarded += ["--acceptance", args.acceptance_file]
        elif args.acceptance is not None:
            forwarded += ["--acceptance", args.acceptance]
        else:
            print(
                "sancai_decide.py: one of --acceptance or --acceptance-file is required",
                file=sys.stderr,
            )
            return 2
        if args.req_id:
            forwarded += ["--id", args.req_id]
        if args.title:
            forwarded += ["--title", args.title]
        if args.priority:
            forwarded += ["--priority", args.priority]
    elif action in ("defer", "reject"):
        if args.reason_file is not None:
            if not args.reason_file:
                print("sancai_decide.py: --reason-file must not be empty", file=sys.stderr)
                return 2
            problem = _input_file_error(args.reason_file, "reason file")
            if problem:
                print(f"sancai_decide.py: {problem}", file=sys.stderr)
                return 2
            forwarded += ["--reason-file", args.reason_file]
        elif args.reason is not None:
            forwarded += ["--reason", args.reason]
        else:
            print(
                "sancai_decide.py: one of --reason or --reason-file is required",
                file=sys.stderr,
            )
            return 2
    return _run("sancai_requirements.py", action, forwarded)


def main(argv=None):
    ap = argparse.ArgumentParser(
        description="Sancai decision entrypoint gated by Claude Code's native permission prompt."
    )
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("record-intent", help="record H1 approval after the native prompt")
    p.add_argument("--run", required=True)
    p.add_argument("--message", required=True)
    p.add_argument("--session-id", default="")

    p = sub.add_parser("sign", help="approve the run intent")
    p.add_argument("--run", required=True)
    p.add_argument("--message", required=True)
    p.add_argument("--session-id", default="")
    p.add_argument("--card-id", default="")
    p.add_argument("--card-code", default="")

    p = sub.add_parser("approve", help="approve an escalation")
    p.add_argument("--run", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--message", required=True)
    p.add_argument("--session-id", default="")
    p.add_argument("--card-id", default="")
    p.add_argument("--card-code", default="")

    p = sub.add_parser("reject", help="reject an escalation")
    p.add_argument("--run", required=True)
    p.add_argument("--id", required=True)
    p.add_argument("--reason", required=True)
    p.add_argument("--session-id", default="")
    p.add_argument("--card-id", default="")
    p.add_argument("--card-code", default="")

    p = sub.add_parser("accept", help="accept the run outcome")
    p.add_argument("--run", required=True)
    p.add_argument("--message", required=True)
    p.add_argument("--session-id", default="")
    p.add_argument("--card-id", default="")
    p.add_argument("--card-code", default="")
    p.add_argument("--ack-findings", action="store_true")
    p.add_argument("--disposition", action="append", default=[])

    p = sub.add_parser("abandon", help="abandon a run after the native prompt")
    p.add_argument("--run", required=True)
    p.add_argument("--reason", required=True)

    p = sub.add_parser("budget-grant", help="extend a paused run's budget")
    p.add_argument("--run", required=True)
    p.add_argument("--field", required=True,
                   choices=["max_attempts", "max_human_rounds", "deadline_seconds"])
    p.add_argument("--to", type=int, required=True)
    p.add_argument("--reason", default="human approved budget extension")

    p = sub.add_parser("verifier-prepare", help="prepare a one-time verifier token")
    p.add_argument("--run", required=True)
    p.add_argument("--wo", required=True)

    p = sub.add_parser("mint", help="mint a one-time token after the native prompt")
    p.add_argument("--run", required=True)
    p.add_argument("--action", required=True)
    p.add_argument("--diff-sha", required=True)
    p.add_argument("--ttl", type=int, default=600)

    p = sub.add_parser(
        "requirements-promote", help="promote a backlog item after the native prompt"
    )
    p.add_argument("--id", required=True)
    acceptance = p.add_mutually_exclusive_group(required=True)
    acceptance.add_argument("--acceptance-file")
    acceptance.add_argument("--acceptance")
    p.add_argument("--req-id")
    p.add_argument("--title")
    p.add_argument("--priority")

    p = sub.add_parser(
        "requirements-accept", help="accept a proposed requirement after the native prompt"
    )
    p.add_argument("--id", required=True)

    for name in ("requirements-defer", "requirements-reject"):
        p = sub.add_parser(name, help=f"{name.split('-', 1)[1]} a ledger item")
        p.add_argument("--id", required=True)
        reason = p.add_mutually_exclusive_group(required=True)
        reason.add_argument("--reason-file")
        reason.add_argument("--reason")

    args = ap.parse_args(argv)
    if args.cmd == "mint":
        env = os.environ.copy()
        env["SANCAI_NATIVE_UI"] = "1"
        return subprocess.call(
            [
                sys.executable,
                os.path.join(HERE, "sancai_capability.py"),
                "mint",
                "--run", args.run,
                "--action", args.action,
                "--diff-sha", args.diff_sha,
                "--ttl", str(args.ttl),
            ],
            env=env,
        )

    if args.cmd.startswith("requirements-"):
        return _requirements_decide(args)

    if args.cmd == "abandon":
        return _run("sancai_state.py", "abandon", [
            "--run", args.run,
            "--reason", args.reason,
        ])
    if args.cmd == "verifier-prepare":
        return _run("sancai_verdict.py", "prepare", [
            "--run", args.run,
            "--wo", args.wo,
        ])
    if args.cmd == "budget-grant":
        return _run("sancai_state.py", "budget-grant", [
            "--run", args.run,
            "--field", args.field,
            "--to", str(args.to),
            "--reason", args.reason,
        ])

    session = _session(args.session_id)
    if not session:
        print(
            "sancai_decide.py: --session-id or CLAUDE_CODE_SESSION_ID is required",
            file=sys.stderr,
        )
        return 2

    if args.cmd == "record-intent":
        return _run("sancai_state.py", "record-intent", [
            "--run", args.run,
            "--message", args.message,
            "--session-id", session,
        ])

    forwarded = []
    if args.cmd in ("sign", "accept"):
        forwarded = [
            "--run", args.run,
            "--message", args.message,
            "--session-id", session,
        ]
        if args.card_id:
            forwarded += ["--card-id", args.card_id, "--card-code", args.card_code]
        if args.cmd == "accept":
            if args.ack_findings:
                forwarded.append("--ack-findings")
            for disposition in args.disposition:
                forwarded += ["--disposition", disposition]
        return _run("sancai_state.py", args.cmd, forwarded)

    forwarded = [
        "--run", args.run,
        "--id", args.id,
        "--session-id", session,
    ]
    if args.card_id:
        forwarded += ["--card-id", args.card_id, "--card-code", args.card_code]
    if args.cmd == "approve":
        forwarded += ["--message", args.message]
    else:
        forwarded += ["--reason", args.reason]
    return _run("sancai_escalate.py", args.cmd, forwarded)


if __name__ == "__main__":
    sys.exit(main())
