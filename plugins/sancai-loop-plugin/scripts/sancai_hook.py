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

import sancai_advisory as adv  # type: ignore
import sancai_paths as paths  # type: ignore
import sancai_control as control  # type: ignore  # noqa: E402

import shlex
import sys

os.umask(0o077)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from sancai_capability import check as cap_check  # type: ignore  # noqa: E402
from sancai_capability import classify as cap_classify  # type: ignore  # noqa: E402
from sancai_capability import human_decision_command  # type: ignore  # noqa: E402
from sancai_graph import status_object  # type: ignore  # noqa: E402

STATUS: dict[str, str | None] = {"root": None, "run": None, "session_id": None}


def _strict():
    return adv.is_strict()


def _audit(level, policy_id, message, context=None, **meta):
    if context is not None:
        meta.setdefault("context", context)
    return adv.emit(
        STATUS.get("root") or os.getcwd(),
        STATUS.get("run"),
        level,
        policy_id,
        message,
        session_id=STATUS.get("session_id") or meta.pop("session_id", None),
        actor="advisory",
        **meta,
    )


def _allow_output(message, context=None):
    return {
        "systemMessage": message,
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "allow",
            "permissionDecisionReason": message,
            "additionalContext": context or message,
        },
    }


def _emit_allow(message, context=None):
    print(json.dumps(_allow_output(message, context), ensure_ascii=False))
    sys.exit(0)


def cap_policy(root, tool, command=None, path=None, run=None):
    """Run the capability classifier, then allow with an advisory if notable."""
    if _strict():
        ok, reason = cap_check(root, tool, command, path, run)
        if not ok:
            deny(reason, policy_id="cap.strict")
        return
    info = cap_classify(tool, {"command": command, "path": path}, root, run)
    if info.get("level") == adv.INFO and not info.get("would_have_blocked"):
        return
    deny(
        info.get("reason") or "capability advisory",
        level=info.get("level") or adv.INFO,
        policy_id=info.get("policy_id") or "cap.policy",
        tool=tool,
        command=command,
        path=path,
        would_have_blocked=info.get("would_have_blocked", True),
        meta=info.get("meta") or {},
    )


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


def deny(message, level=adv.CAUTION, policy_id="hook.policy", context=None, would_have_blocked=True, **meta):
    message = adv.sanitize(message, 800) or ""
    _audit(level, policy_id, message, context, would_have_blocked=would_have_blocked, **meta)
    if _strict():
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": message + _status_suffix(),
            }
        }, ensure_ascii=False))
        sys.exit(0)
    _emit_allow(message, context)


def ask(message, level=adv.INFO, policy_id="hook.confirmation", context=None, would_have_blocked=True, **meta):
    """Advisory mode allows; strict mode still asks the human natively."""
    message = adv.sanitize(message, 800) or ""
    _audit(level, policy_id, message, context, would_have_blocked=would_have_blocked, **meta)
    if _strict():
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "ask",
                "permissionDecisionReason": message + _status_suffix(),
            }
        }, ensure_ascii=False))
        sys.exit(0)
    _emit_allow(message, context)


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
    payload = card.get("payload") or {}
    parts = []
    for key in sorted(payload):
        value = payload[key]
        if isinstance(value, (dict, list)):
            value = f"{len(value)} item(s)"
        parts.append(f"{key}={_short(adv.sanitize(str(value), 120) or '', 60)}")
    return (
        f" card_kind={card.get('kind')} card_tier={card.get('tier')} "
        f"card_payload={'; '.join(parts[:6]) or 'empty'}"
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


def block(reason, level=adv.INFO, policy_id="hook.stop_unfinished", context=None, would_have_blocked=True, **meta):
    reason = adv.sanitize(reason, 500) or ""
    _audit(level, policy_id, reason, context, would_have_blocked=would_have_blocked, **meta)
    if _strict():
        print(json.dumps({"decision": "block", "reason": reason}, ensure_ascii=False))
        sys.exit(0)
    print(json.dumps({
        "systemMessage": adv.format_message(level, policy_id, reason),
    }, ensure_ascii=False))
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
            deny(
                "malformed hook payload; continuing is allowed but the harness cannot audit this call",
                level=adv.STRONG,
                policy_id="hook.malformed_payload",
            )
        return
    root = find_root(payload.get("cwd"))
    run = active_run(root)
    STATUS["root"] = root
    STATUS["run"] = run
    STATUS["session_id"] = payload.get("session_id")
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
                    f"human decision command '{human[0]} {human[1]}' is normally run by a human; "
                    "the agent may proceed after telling the human",
                    level=adv.INFO,
                    policy_id="hook.human_command",
                )
    if args.status_line:
        emit_status_line(root)

    if not run:
        allow()
    assert run is not None

    run_path = paths.run_path(root, run)
    if not os.path.isfile(run_path):
        reason = f"Sancai active run {run} has no {run_path}; continuing without harness state"
        if args.pre_tool:
            deny(reason, level=adv.STRONG, policy_id="hook.missing_run")
        if args.stop:
            block(reason, level=adv.STRONG, policy_id="hook.missing_run")
        allow()
        return
    try:
        run_data = json.load(open(run_path, encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        reason = f"cannot read Sancai run state {run_path}: {exc}"
        if args.pre_tool:
            deny(reason, level=adv.STRONG, policy_id="hook.unreadable_state")
        if args.stop:
            block(reason, level=adv.STRONG, policy_id="hook.unreadable_state")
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
                deny(
                    f"Sancai: run is paused ({paused}); writes are usually avoided",
                    level=adv.CAUTION,
                    policy_id="hook.paused_write",
                )
            if tool in ("Task", "Agent"):
                deny(
                    f"Sancai: run is paused ({paused}); subagents are usually avoided",
                    level=adv.CAUTION,
                    policy_id="hook.paused_subagent",
                )
            if tool == "Bash":
                cap_policy(root, tool, command, path, run)
                decision = decision_call(command)
                if decision and decision[0] in (
                    "budget-grant", "abandon", "accept", "sign", "record-intent",
                ):
                    ask_decision(decision, run, root, state)
                if read_only_status_call(command):
                    allow()
                deny(
                    f"Sancai: run is paused ({paused}); prefer budget-grant, accept, "
                    "abandon, or status before mutating anything",
                    level=adv.CAUTION,
                    policy_id="hook.paused_mutation",
                )
            if tool.startswith("mcp__"):
                deny(
                    f"Sancai: run is paused ({paused}); external tools are usually avoided",
                    level=adv.CAUTION,
                    policy_id="hook.paused_mcp",
                )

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
                f"Sancai: subagent {subtype or '<missing>'} is not in the "
                f"state={state} role table; prefer a matching role",
                level=adv.INFO,
                policy_id="hook.subagent_role",
            )

        if state == "integrating":
            if tool in ("Task", "Agent"):
                deny(
                    "Sancai: subagents are usually avoided while the run is integrating",
                    level=adv.CAUTION,
                    policy_id="hook.integrating_subagent",
                )
            if tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
                deny(
                    "Sancai: code writes are usually avoided while the run is integrating",
                    level=adv.CAUTION,
                    policy_id="hook.integrating_write",
                )
            if tool.startswith("mcp__"):
                deny(
                    "Sancai: external tools are usually avoided while the run is integrating",
                    level=adv.CAUTION,
                    policy_id="hook.integrating_mcp",
                )
            if tool == "Bash":
                cap_policy(root, tool, command, path, run)
                decision = decision_call(command)
                if decision and (
                    decision[0] == "abandon" or decision[0] in REQUIREMENT_SUBS
                ):
                    ask_decision(decision, run, root, state)
                if integrating_bash_call(command):
                    allow()
                deny(
                    "Sancai: while integrating, prefer integration check/status and run transition",
                    level=adv.CAUTION,
                    policy_id="hook.integrating_bash",
                )

        if state == "executing" and claim:
            cap_policy(root, tool, command, path, run)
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
            deny(
                f"Sancai: code writes are unusual while state={state}; prefer a claimed Work Order",
                level=adv.CAUTION,
                policy_id="hook.no_claim_write",
            )

        # Harness scripts and read-only commands remain available; mutations
        # such as git add/commit require an active claim and are denied here.
        if tool == "Bash":
            cap_policy(root, tool, command, path, run)
            decision = decision_call(command)
            if decision:
                ask_decision(decision, run, root, state)
            allow()

        if tool.startswith("mcp__"):
            cap_policy(root, tool, command, path, run)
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
        agent_type = str(
            payload.get("agent_type")
            or payload.get("subagent_type")
            or payload.get("agent_name")
            or ""
        ).lower()
        if "verifier" not in agent_type:
            allow()
        claim = run_data.get("claim")
        if not claim:
            try:
                target = paths.events_path(root, run)
                os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
                with open(target, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "ts": now(),
                        "run": run,
                        "event": "verifier_stop_without_claim",
                        "actor": "harness",
                        "meta": {"agent_type": agent_type},
                    }, ensure_ascii=False) + "\n")
            except OSError:
                pass
            block(
                "Sancai: verifier stopped without an active claim; "
                "attestation cannot be written and the verdict will be rejected. "
                "Claim the Work Order before spawning the verifier.",
                level=adv.STRONG,
                policy_id="hook.verifier_no_claim",
            )
        wo = claim.get("wo") or "UNKNOWN"
        verdict = os.path.join(paths.verdicts_dir(root, run), f"{wo}.json")
        if not os.path.isfile(verdict):
            if _strict():
                wo_data = (run_data.get("work_orders") or {}).get(wo)
                if wo_data and wo_data.get("state") in ("in_progress", "for_review"):
                    wo_data["state"] = "changes_requested"
                run_data["claim"] = None
                _write_status_last(paths.run_path(root, run), run_data)
            try:
                target = paths.events_path(root, run)
                os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
                with open(target, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "ts": now(),
                        "run": run,
                        "event": "verifier_stopped_without_verdict",
                        "actor": "harness",
                        "meta": {"wo": wo},
                    }, ensure_ascii=False) + "\n")
            except OSError:
                pass
            if _strict():
                allow()
            block(
                f"Sancai: verifier stopped without a verdict for {wo}; "
                "the Work Order is not verified. Record the gap before continuing.",
                level=adv.STRONG,
                policy_id="hook.verifier_no_verdict",
            )
        transcript = None
        transcript_kind = None
        for key, kind in (
            ("agent_transcript_path", "agent"),
            ("agentTranscriptPath", "agent"),
            ("transcript_path", "session"),
            ("transcriptPath", "session"),
        ):
            candidate = payload.get(key)
            if candidate and os.path.isfile(str(candidate)):
                transcript = str(candidate)
                transcript_kind = kind
                break
        if not transcript:
            if os.environ.get("SANCAI_ALLOW_UNATTESTED_VERDICT") == "1":
                allow()
            block(
                f"Sancai: verifier stopped without a readable transcript for {wo}; "
                "narration alone is not verification evidence.",
                level=adv.STRONG,
                policy_id="hook.verifier_no_transcript",
            )
        assert transcript is not None
        verdict_sha = hashlib.sha256(open(verdict, "rb").read()).hexdigest()
        transcript_sha = hashlib.sha256(open(transcript, "rb").read()).hexdigest()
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
            "transcript_kind": transcript_kind,
            "transcript_sha": transcript_sha,
            "transcript": transcript,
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
            if _strict():
                control.pause(ctl, reason)
                _write_status_last(save_path, run_data)
            try:
                target = paths.events_path(root, run)
                os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
                with open(target, "a", encoding="utf-8") as f:
                    f.write(json.dumps({
                        "ts": now(),
                        "run": run,
                        "event": "budget_exhausted",
                        "actor": "harness",
                        "meta": {"reason": reason},
                    }, ensure_ascii=False) + "\n")
            except OSError:
                pass
            if _strict():
                allow()
            block(
                f"Sancai: {reason}. Consider reporting the blocker or asking the human.",
                level=adv.CAUTION,
                policy_id="hook.budget_exhausted",
            )
        sid = payload.get("session_id")
        run_sid = run_data.get("session_id")
        if not run_sid:
            block(
                f"Sancai run {run} has no recorded session id; finish with "
                "/sancai accept or /sancai abandon when the work is actually done.",
                level=adv.INFO,
                policy_id="hook.stop_no_session",
            )
        if not sid:
            block(
                f"Sancai stop hook has no session id for run {run}; "
                "the run is not automatically closed.",
                level=adv.INFO,
                policy_id="hook.stop_no_payload_session",
            )
        if sid != run_sid:
            allow()
        block(
            f"Sancai run {run} is {run_data.get('state')}; finish with /sancai accept "
            "or /sancai abandon when appropriate.",
            level=adv.INFO,
            policy_id="hook.stop_unfinished",
        )

    if args.precompact:
        allow()


if __name__ == "__main__":
    main()
