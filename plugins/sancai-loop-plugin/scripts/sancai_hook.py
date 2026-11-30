#!/usr/bin/env python3
"""Sancai hooks (guarded: no-op when .sancai is absent).

modes:
  --pre-tool     capability check for active executing run
  --post-tool    append evidence event
  --subagent-stop require verdict while a claim is active
  --stop         block ending a run that is not accepted/abandoned
  --precompact   no-op in MVP
  --status-line  UserPromptSubmit: inject one deduplicated status line
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os

import sancai_paths as paths  # type: ignore
import sancai_control as control  # type: ignore  # noqa: E402

import shlex
import sys

os.umask(0o077)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from sancai_capability import check as cap_check  # type: ignore  # noqa: E402
from sancai_capability import human_decision_command  # type: ignore  # noqa: E402
from sancai_graph import status_object  # type: ignore  # noqa: E402

STATUS: dict[str, str | None] = {"root": None, "run": None}


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_root(cwd=None):
    cur = os.path.abspath(cwd or os.getcwd())
    while True:
        if os.path.exists(os.path.join(cur, ".git")) or os.path.isdir(os.path.join(cur, ".sancai")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return os.getcwd()
        cur = parent


def read_payload():
    try:
        raw = sys.stdin.read()
        if not raw.strip():
            return None
        payload = json.loads(raw)
    except (json.JSONDecodeError, OSError):
        return None
    return payload if isinstance(payload, dict) else None


def active_run(root):
    path = paths.active_path(root)
    if not os.path.isfile(path):
        return None
    raw = open(path, encoding="utf-8").read().strip()
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("run"):
            return data["run"]
    except json.JSONDecodeError:
        pass
    return raw


def allow():
    sys.exit(0)


def status_line(root, run):
    """One-line human-readable status, or '' when it cannot be built."""
    try:
        status = status_object(root, run)
    except Exception:
        return ""
    if not status:
        return ""
    line = (
        f"Sancai {status['run']} | {status['state']} | {status['stage']} | "
        f"{status['progress']} | next={status['next']['action']}"
    )
    if status["open_escalations"]:
        line += f" | esc={','.join(status['open_escalations'])}"
    return line[:120]


def _status_suffix():
    line = status_line(STATUS.get("root"), STATUS.get("run"))
    return f"\n{line}" if line else ""


def _fingerprint(root, run):
    try:
        status = status_object(root, run)
    except Exception:
        return None
    if not status:
        return None
    claim = status.get("claim") or {}
    return "|".join(
        str(value) for value in (
            run,
            status.get("state"),
            claim.get("wo") or "",
            (status.get("progress_detail") or {}).get("verified", 0),
            ",".join(status.get("open_escalations") or []),
            (status.get("next") or {}).get("action"),
        )
    )


def _write_status_last(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)


def emit_status_line(root):
    """UserPromptSubmit: inject one line, deduplicated by state fingerprint."""
    run = active_run(root)
    if not run:
        return
    fingerprint = _fingerprint(root, run)
    if fingerprint is None:
        return
    path = paths.status_last_path(root)
    try:
        with open(path, encoding="utf-8") as f:
            last = json.load(f)
    except (OSError, json.JSONDecodeError):
        last = {}
    same = last.get("fingerprint") == fingerprint
    turns = int(last.get("turns_since_output", 0))
    if same and turns < 2:
        _write_status_last(path, {"fingerprint": fingerprint, "turns_since_output": turns + 1})
        return
    line = status_line(root, run)
    if not line:
        return
    _write_status_last(path, {"fingerprint": fingerprint, "turns_since_output": 0})
    output = {
        "hookSpecificOutput": {
            "hookEventName": "UserPromptSubmit",
            "additionalContext": line,
        }
    }
    if os.environ.get("SANCAI_STATUS_FALLBACK") == "1":
        output = {"systemMessage": line}
    print(json.dumps(output, ensure_ascii=False))
    sys.exit(0)


def deny(message):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": message + _status_suffix(),
        }
    }))
    sys.exit(0)


def ask(message):
    """Defer to Claude Code's native permission prompt.

    The human clicks Allow/Deny; no command copy or TTY wrapper is needed.
    """
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": message + _status_suffix(),
        }
    }))
    sys.exit(0)


def decision_call(command):
    """Return (subcommand, options) for a native-UI decision call."""
    if not command:
        return None
    try:
        tokens = shlex.split(command)
    except ValueError:
        return None
    for i, token in enumerate(tokens):
        if os.path.basename(token) != "sancai_decide.py":
            continue
        sub = tokens[i + 1] if i + 1 < len(tokens) else ""
        opts = {}
        j = i + 2
        while j < len(tokens):
            token = tokens[j]
            if token.startswith("--"):
                body = token[2:]
                if "=" in body:
                    key, value = body.split("=", 1)
                    opts[key] = value
                    j += 1
                    continue
                key = body
                if j + 1 < len(tokens) and not tokens[j + 1].startswith("--"):
                    opts[key] = tokens[j + 1]
                    j += 2
                else:
                    opts[key] = True
                    j += 1
            else:
                j += 1
        return sub, opts
    return None


def read_only_status_call(command):
    """True for status/card/timeline calls that remain safe while paused."""
    if not command:
        return False
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    for i, token in enumerate(tokens):
        base = os.path.basename(token)
        if base not in ("sancai_state.py", "sancai_graph.py", "sancai_card.py"):
            continue
        rest = [t for t in tokens[i + 1:] if not t.startswith("-")]
        sub = rest[0] if rest else ""
        return sub in ("status", "card", "timeline", "next")
    return False


def integrating_bash_call(command):
    """Only G0-R and the run transition are writable while integrating."""
    if not command:
        return False
    try:
        tokens = shlex.split(command)
    except ValueError:
        return False
    for i, token in enumerate(tokens):
        base = os.path.basename(token)
        rest = [t for t in tokens[i + 1:] if not t.startswith("-")]
        sub = rest[0] if rest else ""
        if base == "sancai_integration.py":
            return sub in ("check", "status")
        if base == "sancai_state.py":
            return sub == "transition"
    return read_only_status_call(command)


def paused_reason(run_data):
    ctl = control.control_of(run_data)
    if ctl.get("status") == "paused":
        return ctl.get("pause_reason") or "run is paused"
    return None



CARD_SUBS = {"sign", "approve", "reject", "accept"}
REQUIREMENT_SUBS = {
    "requirements-promote", "requirements-accept",
    "requirements-defer", "requirements-reject",
}
FROZEN_LEDGER_STATES = {"executing", "integrating", "reviewing"}


def _short(text, limit):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 3] + "..."


def _resolve_arg_path(root, path):
    if not path or path is True:
        return ""
    return path if os.path.isabs(path) else os.path.join(root, path)


def _ledger_item(root, item_id):
    sources = (
        ("backlog", paths.backlog_path(root), "items"),
        ("requirements", paths.requirements_path(root), "requirements"),
    )
    for _, path, key in sources:
        try:
            data = json.load(open(path, encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        items = data.get(key)
        if isinstance(items, dict) and item_id in items:
            return items[item_id]
    return {}


def _requirements_detail(root, sub, opts, state):
    item_id = opts.get("id") or ""
    detail = f" target={item_id}"
    item = _ledger_item(root, item_id)
    if item:
        if item.get("title"):
            detail += f" title='{_short(item['title'], 100)}'"
        if item.get("priority"):
            detail += f" priority={item['priority']}"
        if item.get("status"):
            detail += f" status={item['status']}"
        if item.get("req"):
            detail += f" current_req={item['req']}"
    if sub == "requirements-promote":
        raw = opts.get("acceptance")
        if opts.get("acceptance-file"):
            path = _resolve_arg_path(root, opts["acceptance-file"])
            detail += f" acceptance_source=file:{path}"
            try:
                from sancai_requirements import parse_acceptance
                criteria = parse_acceptance(path)
                detail += f" ac_count={len(criteria)}"
                if criteria:
                    detail += f" first_ac='{_short(criteria[0]['text'], 80)}'"
            except (OSError, ValueError):
                detail += " acceptance=<unreadable>"
        elif raw:
            detail += f" acceptance_source=text raw='{_short(raw, 120)}'"
        if opts.get("req-id"):
            detail += f" req_id={opts['req-id']}"
    elif sub in ("requirements-defer", "requirements-reject"):
        if opts.get("reason-file"):
            path = _resolve_arg_path(root, opts["reason-file"])
            detail += f" reason_source=file:{path}"
            try:
                with open(path, encoding="utf-8") as f:
                    detail += f" reason='{_short(f.read().strip(), 120)}'"
            except OSError:
                detail += " reason=<unreadable>"
        elif opts.get("reason"):
            detail += f" reason_source=text reason='{_short(opts['reason'], 120)}'"
    if state in FROZEN_LEDGER_STATES:
        detail += f" warning=ledger-frozen-in-{state}"
    return detail


def card_brief(root, run, card_id):
    """Short, display-safe summary of the card the human is approving."""
    if not card_id:
        return ""
    path = os.path.join(paths.cards_dir(root, run), card_id + ".json")
    if not os.path.isfile(path):
        return " card=<not found>"
    try:
        card = json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return " card=<unreadable>"
    payload = json.dumps(card.get("payload") or {}, ensure_ascii=False, sort_keys=True)
    if len(payload) > 240:
        payload = payload[:237] + "..."
    return (
        f" card_kind={card.get('kind')} card_tier={card.get('tier')} "
        f"card_payload={payload}"
    )


def ask_decision(decision, run, root, state=None):
    """Show one native prompt for a sancai_decide.py call."""
    sub, opts = decision
    run_arg = opts.get("run") or run
    target = opts.get("id") or ""
    if sub in REQUIREMENT_SUBS:
        ask(
            f"Sancai human decision: {sub} run={run_arg}"
            + _requirements_detail(root, sub, opts, state)
            + ". No card is required for requirement governance. "
            "Allow only if the target and criteria/reason match what you intend."
        )
        return
    detail = ""
    if sub == "record-intent":
        detail = f" message={opts.get('message')}"
    elif sub == "mint":
        detail = f" action={opts.get('action')} diff={opts.get('diff-sha')}"
    elif sub == "abandon":
        detail = f" reason={opts.get('reason')}"
    elif sub == "verifier-prepare":
        detail = f" work_order={opts.get('wo')}"
    elif sub == "budget-grant":
        detail = f" field={opts.get('field')} to={opts.get('to')}"
    if sub in CARD_SUBS:
        tail = (
            f" card={opts.get('card-id') or '<missing card>'}"
            + card_brief(root, run_arg, opts.get("card-id"))
            + ". Allow only if the card above matches what you intend."
        )
    else:
        tail = " Allow only if the action above matches what you intend."
    ask(
        f"Sancai human decision: {sub} run={run_arg}"
        + (f" target={target}" if target else "")
        + detail
        + tail
    )


def block(reason):
    print(json.dumps({"decision": "block", "reason": reason}))
    sys.exit(0)


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--pre-tool", action="store_true")
    g.add_argument("--post-tool", action="store_true")
    g.add_argument("--subagent-stop", action="store_true")
    g.add_argument("--stop", action="store_true")
    g.add_argument("--precompact", action="store_true")
    g.add_argument("--status-line", action="store_true")
    args = ap.parse_args()

    payload = read_payload()
    if payload is None:
        if args.pre_tool:
            deny("malformed hook payload; failing closed")
        return
    root = find_root(payload.get("cwd"))
    run = active_run(root)
    if args.pre_tool:
        ti = payload.get("tool_input") or {}
        tool_name = payload.get("tool_name") or ""
        if tool_name == "Bash":
            command = ti.get("command")
            decision = decision_call(command)
            if not run and decision and decision[0] in REQUIREMENT_SUBS:
                ask_decision(decision, "", root, None)
            human = human_decision_command(command)
            if human is not None:
                deny(
                    f"human decision command '{human[0]} {human[1]}' must be run by a human; "
                    "agent Bash is denied"
                )
    if args.status_line:
        emit_status_line(root)

    if not run:
        allow()
    assert run is not None
    STATUS["root"] = root
    STATUS["run"] = run

    run_path = paths.run_path(root, run)
    if not os.path.isfile(run_path):
        reason = f"Sancai active run {run} has no {run_path}; refusing to continue blindly"
        if args.pre_tool:
            deny(reason)
        if args.stop:
            block(reason)
        allow()
        return
    try:
        run_data = json.load(open(run_path, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        reason = f"cannot read Sancai run state {run_path}: {exc}"
        if args.pre_tool:
            deny(reason)
        if args.stop:
            block(reason)
        allow()
        return

    if args.pre_tool:
        tool = payload.get("tool_name", "")
        ti = payload.get("tool_input") or {}
        command = ti.get("command")
        path = ti.get("file_path") or ti.get("path")
        state = run_data.get("state")
        claim = run_data.get("claim")
        paused = paused_reason(run_data)

        if paused:
            if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                deny(f"Sancai: run is paused ({paused}); writes are disabled")
            if tool in ("Task", "Agent"):
                deny(f"Sancai: run is paused ({paused}); subagents are disabled")
            if tool == "Bash":
                ok, reason = cap_check(root, tool, command, path, run)
                if not ok:
                    deny(f"Sancai capability denied: {reason}")
                decision = decision_call(command)
                if decision and decision[0] in (
                    "budget-grant", "abandon", "accept", "sign", "record-intent",
                ):
                    ask_decision(decision, run, root, state)
                if read_only_status_call(command):
                    allow()
                deny(
                    f"Sancai: run is paused ({paused}); use budget-grant, accept, "
                    "abandon, or status before mutating anything"
                )
            if tool.startswith("mcp__"):
                deny(f"Sancai: run is paused ({paused}); external tools are disabled")

        if tool in ("Task", "Agent"):
            subtype = str(ti.get("subagent_type") or "")
            allowed = {
                "planning": {
                    "sancai-explorer", "sancai-design-critic",
                    "sancai-researcher",
                },
                "executing": {
                    "sancai-executor", "sancai-verifier",
                },
                "reviewing": {
                    "sancai-verifier", "sancai-science-auditor",
                },
            }.get(state, set())
            if subtype in allowed:
                allow()
            deny(
                f"Sancai: subagent {subtype or '<missing>'} is not allowed "
                f"while state={state}; use a role from the H1/L2 role table"
            )

        if state == "integrating":
            if tool in ("Task", "Agent"):
                deny("Sancai: subagents are disabled while the run is integrating")
            if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                deny("Sancai: code writes are disabled while the run is integrating")
            if tool.startswith("mcp__"):
                deny("Sancai: external tools are disabled while the run is integrating")
            if tool == "Bash":
                ok, reason = cap_check(root, tool, command, path, run)
                if not ok:
                    deny(f"Sancai capability denied: {reason}")
                decision = decision_call(command)
                if decision and (
                    decision[0] == "abandon" or decision[0] in REQUIREMENT_SUBS
                ):
                    ask_decision(decision, run, root, state)
                if integrating_bash_call(command):
                    allow()
                deny(
                    "Sancai: only integration check/status and run transition are "
                    "allowed while integrating"
                )

        if state == "executing" and claim:
            ok, reason = cap_check(root, tool, command, path, run)
            if not ok:
                deny(f"Sancai capability denied: {reason}")
            if tool == "Bash":
                decision = decision_call(command)
                if decision:
                    ask_decision(decision, run, root, state)
            allow()

        # Outside an active execution claim, code writes are denied. The only
        # exceptions are the H1 intent draft, H1 research artifacts, and the
        # science audit written by the independent auditor.
        if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
            intent_path = paths.intent_path(root, run, run_data)
            research_root = os.path.realpath(paths.research_dir(root, run))
            audit_root = os.path.realpath(paths.science_audit_dir(root, run))
            real = os.path.realpath(path) if path else ""
            if state == "planning" and real and (
                real == os.path.realpath(intent_path)
                or real.startswith(research_root + os.sep)
            ):
                allow()
            if state in ("executing", "reviewing") and real.startswith(audit_root + os.sep):
                allow()
            deny(f"Sancai: code writes are not allowed while state={state}")

        # Harness scripts and read-only commands remain available; mutations
        # such as git add/commit require an active claim and are denied here.
        if tool == "Bash":
            ok, reason = cap_check(root, tool, command, path, run)
            if not ok:
                deny(f"Sancai capability denied: {reason}")
            decision = decision_call(command)
            if decision:
                ask_decision(decision, run, root, state)
            allow()

        if tool.startswith("mcp__"):
            ok, reason = cap_check(root, tool, command, path, run)
            if not ok:
                deny(f"Sancai capability denied: {reason}")
            allow()

        allow()

    if args.post_tool:
        ev = paths.events_path(root, run)
        response = payload.get("tool_response") or payload.get("tool_result") or ""
        try:
            response_bytes = json.dumps(response, sort_keys=True, ensure_ascii=False).encode()
        except TypeError:
            response_bytes = str(response).encode()
        rec = {
            "ts": now(),
            "run": run,
            "event": "tool_used",
            "actor": "agent",
            "meta": {
                "tool": payload.get("tool_name"),
                "session_id": payload.get("session_id"),
                "input_keys": sorted((payload.get("tool_input") or {}).keys()),
                "command": (payload.get("tool_input") or {}).get("command"),
                "path": (payload.get("tool_input") or {}).get("file_path") or (payload.get("tool_input") or {}).get("path"),
                "response_sha": hashlib.sha256(response_bytes).hexdigest(),
            },
        }
        with open(ev, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        allow()

    if args.subagent_stop:
        claim = run_data.get("claim")
        if not claim:
            allow()
        agent_type = str(
            payload.get("agent_type")
            or payload.get("subagent_type")
            or payload.get("agent_name")
            or ""
        ).lower()
        if "verifier" not in agent_type:
            allow()
        wo = claim.get("wo") or "UNKNOWN"
        verdict = os.path.join(paths.verdicts_dir(root, run), f"{wo}.json")
        if not os.path.isfile(verdict):
            wo_data = (run_data.get("work_orders") or {}).get(wo)
            if wo_data and wo_data.get("state") in ("in_progress", "for_review"):
                wo_data["state"] = "changes_requested"
            run_data["claim"] = None
            _write_status_last(paths.run_path(root, run), run_data)
            try:
                with open(paths.events_path(root, run), "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "ts": now(),
                        "run": run,
                        "event": "verifier_stopped_without_verdict",
                        "actor": "harness",
                        "meta": {"wo": wo},
                    }, ensure_ascii=False) + "\n")
            except OSError:
                pass
            allow()
        transcript = (
            payload.get("transcript_path")
            or payload.get("agent_transcript_path")
            or payload.get("transcriptPath")
        )
        if not transcript or not os.path.isfile(str(transcript)):
            if os.environ.get("SANCAI_ALLOW_UNATTESTED_VERDICT") == "1":
                allow()
            block(
                f"Sancai: verifier stopped without a readable transcript for {wo}; "
                "refusing to treat narration as verification"
            )
        verdict_sha = hashlib.sha256(open(verdict, "rb").read()).hexdigest()
        transcript_sha = hashlib.sha256(open(str(transcript), "rb").read()).hexdigest()
        try:
            verdict_data = json.load(open(verdict, encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            verdict_data = {}
        attest_dir = os.path.join(paths.l2_dir(root, run), "verifier")
        os.makedirs(attest_dir, exist_ok=True)
        attest = {
            "run": run,
            "wo": wo,
            "agent_id": payload.get("agent_id"),
            "agent_type": agent_type,
            "session_id": payload.get("session_id"),
            "evidence_sha": verdict_data.get("evidence_sha"),
            "verdict_sha": verdict_sha,
            "transcript_sha": transcript_sha,
            "transcript": str(transcript),
            "stopped_at": now(),
        }
        _write_status_last(os.path.join(attest_dir, f"{wo}.attest.json"), attest)
        allow()

    if args.stop:
        if os.environ.get("SANCAI_SKIP_STOP") == "1":
            allow()
        if run_data.get("state") in ("accepted", "abandoned", "reviewing"):
            allow()
        intent_path = paths.intent_path(root, run, run_data)
        try:
            intent = json.load(open(intent_path, encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            intent = {}
        ctl = control.control_of(run_data)
        budget = control.effective_budget(intent, ctl)
        if ctl.get("status") == "paused":
            allow()
        fp = control.fingerprint(root, run, run_data, intent)
        exhausted = control.observe_progress(ctl, fp, budget["max_attempts"])
        save_path = paths.run_path(root, run)
        try:
            _write_status_last(save_path, run_data)
        except OSError:
            pass
        if exhausted:
            reason = (
                "no-progress lease exhausted: "
                f"{ctl.get('no_progress_streak', 0)} identical stops"
            )
            control.pause(ctl, reason)
            _write_status_last(save_path, run_data)
            try:
                with open(paths.events_path(root, run), "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "ts": now(),
                        "run": run,
                        "event": "budget_exhausted",
                        "actor": "harness",
                        "meta": {"reason": reason},
                    }, ensure_ascii=False) + "\n")
            except OSError:
                pass
            allow()
        sid = payload.get("session_id")
        run_sid = run_data.get("session_id")
        if not run_sid:
            block(
                f"Sancai run {run} has no recorded session id; refuse to end it blindly. "
                f"Finish with /sancai accept, /sancai abandon \"...\", or set SANCAI_SKIP_STOP=1 if you accept the risk."
            )
        if not sid:
            block(
                f"Sancai stop hook has no session id for run {run}; refuse to end it blindly. "
                f"Use /sancai accept, /sancai abandon \"...\", or set SANCAI_SKIP_STOP=1."
            )
        if sid != run_sid:
            allow()
        block(
            f"Sancai run {run} is {run_data.get('state')}; "
            f"finish with /sancai accept (or /sancai approve for irreversible actions), "
            f"or run /sancai abandon \"...\""
        )

    if args.precompact:
        allow()


if __name__ == "__main__":
    main()
