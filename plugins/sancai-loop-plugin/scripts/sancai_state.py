#!/usr/bin/env python3
"""Sancai state machine (MVP).

State lives in .sancai/runs/<run>/L2-harness/run.json. All writes are atomic.
No daemon, no SQLite.

usage:
  sancai_state.py init --run 001-x --intent intent.json
  sancai_state.py status [--json]
  sancai_state.py transition --run executing
  sancai_state.py add-wo --id WO-001 --files "a.ts,b.ts" --reversible true
  sancai_state.py claim --wo WO-001 --by executor
  sancai_state.py release
  sancai_state.py wo-transition --wo WO-001 --to in_progress
  sancai_state.py abandon --reason "..."
  sancai_state.py event --type evidence --meta '{"k":"v"}'
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess

import sancai_paths as paths  # type: ignore
import sancai_advisory as advisory  # type: ignore

import re
import sys

import sancai_brief  # type: ignore
import sancai_cards  # type: ignore
import sancai_view  # type: ignore
import sancai_change as change  # type: ignore
import sancai_closeout as closeout  # type: ignore
import sancai_control as control  # type: ignore
import sancai_graph  # type: ignore
import sancai_integration as integration  # type: ignore
import sancai_requirements as requirements  # type: ignore
import sancai_science as science  # type: ignore

os.umask(0o077)

RUN_TRANSITIONS = {
    "planning": {"executing", "abandoned"},
    "executing": {"integrating", "reviewing", "abandoned"},
    "integrating": {"executing", "reviewing", "abandoned"},
    "reviewing": {"accepted", "executing", "abandoned"},
    "accepted": set(),
    "abandoned": set(),
}
WO_TRANSITIONS = {
    "pending": {"in_progress", "blocked"},
    "in_progress": {"for_review", "blocked"},
    "for_review": {"verified", "changes_requested", "blocked"},
    "changes_requested": {"in_progress", "blocked"},
    "verified": {"merged"},
    "merged": set(),
    "blocked": {"in_progress"},
}

ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
ALLOWED_APPROVALS = {"confirmed", "approve execution", "approved", "yes"}
ALLOWED_ACCEPTS = {"confirmed", "accept", "accepted", "yes"}
BLOCKING_SEVERITIES = {"blocker", "critical"}


def validate_id(value, label):
    if not value or not ID_RE.match(value) or ".." in value:
        sys.exit(f"invalid {label}: {value!r}")


def default_session(value=""):
    """Resolve the host session id, including Claude Code's current env name."""
    return (
        value
        or os.environ.get("CLAUDE_CODE_SESSION_ID", "")
        or os.environ.get("CLAUDE_SESSION_ID", "")
    )


def require_nonterminal(data, action):
    if data.get("state") in ("accepted", "abandoned"):
        sys.exit(f"cannot {action} a {data['state']} run")


def require_control(root, run, path, data, action="continue"):
    intent_path = paths.intent_path(root, run, data)
    intent = load(intent_path) if os.path.isfile(intent_path) else {}
    ctl = control.control_of(data)
    if ctl.get("status") == "paused":
        message = f"run is paused: {ctl.get('reason') or 'budget exhausted'}"
        if advisory.is_strict():
            sys.exit(message)
        advisory.emit(root, run, advisory.CAUTION, "state.paused", message,
                      would_have_blocked=True, action=action)
        return
    reason = control.deadline_reason(ctl, control.effective_budget(intent, ctl))
    if reason:
        if advisory.is_strict():
            control.pause(ctl, reason)
            save(path, data)
            append_event(root, run, "budget_exhausted", {"reason": reason, "action": action})
            sys.exit(reason)
        advisory.emit(root, run, advisory.CAUTION, "state.deadline_exceeded", reason,
                      would_have_blocked=True, action=action)


def resolve_run(root, args):
    run = args.run
    if not run:
        active = sancai_graph.read_active(root)
        if not active:
            sys.exit("no active Sancai run")
        run = active["run"]
    validate_id(run, "run")
    return run


def write_active(root, run, state):
    path = paths.active_path(root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    data = {
        "run": run,
        "state": state,
        "updated_at": now(),
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def clear_active(root, run):
    active = sancai_graph.read_active(root)
    if not active or active.get("run") != run:
        return
    for path in (paths.active_path(root), paths.status_last_path(root)):
        try:
            os.remove(path)
        except FileNotFoundError:
            pass


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def intent_snapshot(intent):
    clean = {k: v for k, v in intent.items() if k != "approval"}
    return "sha256:" + hashlib.sha256(canonical(clean).encode()).hexdigest()


def validate_intent(intent, root=None, run=None):
    if not isinstance(intent, dict):
        sys.exit("intent must be a JSON object")
    control.budget_of(intent)
    science.validate_block(intent)
    try:
        change.validate_test_policy(intent.get("test_policy"), run)
        change.validate_change_policy(intent.get("change_policy"))
        integration.validate_policy(intent.get("integration_policy"), run)
    except (change.ChangeError, integration.IntegrationError) as exc:
        sys.exit(f"invalid test/change/integration policy: {exc}")
    refs = intent.get("research_refs")
    if refs is not None:
        if not isinstance(refs, list) or len(refs) > 20:
            sys.exit("intent.research_refs must be a list of at most 20 paths")
        for ref in refs:
            if not isinstance(ref, str) or not ref.strip():
                sys.exit("intent.research_refs entries must be non-empty strings")
            if os.path.isabs(ref) or ".." in ref.split("/"):
                sys.exit(f"intent.research_refs must be relative and stay inside the run: {ref!r}")
    goal = intent.get("goal")
    if not isinstance(goal, str) or not goal.strip():
        sys.exit("intent.goal must be a non-empty string")
    acceptance = intent.get("acceptance")
    if not isinstance(acceptance, list) or not acceptance:
        sys.exit("intent.acceptance must be a non-empty list")
    manual = 0
    for ac in acceptance:
        if not isinstance(ac, dict):
            sys.exit("each acceptance criterion must be an object")
        for key in ("id", "run", "expect"):
            if not ac.get(key):
                sys.exit(f"acceptance criterion missing {key}: {ac}")
        if ac.get("check") == "manual" or ac.get("type") == "manual":
            manual += 1
    if manual / len(acceptance) > 0.2 + 1e-9:
        message = f"manual acceptance criteria exceed 20% ({manual}/{len(acceptance)})"
        if advisory.is_strict():
            sys.exit(message)
        if root:
            advisory.emit(
                root, run, advisory.CAUTION, "intent.manual_ac", message,
                actor="harness", would_have_blocked=True,
            )
    if "requirements" not in intent:
        return
    selected = intent.get("requirements")
    if not isinstance(selected, list) or not selected:
        sys.exit("intent.requirements must be a non-empty list when present")
    if len(set(selected)) != len(selected):
        sys.exit("intent.requirements must not contain duplicates")
    revision = intent.get("revision")
    if not isinstance(revision, int) or revision < 1:
        sys.exit("intent.revision must be an integer >= 1")
    project_requirements, _ = requirements.load_ledger(root or find_root())
    for req_id in selected:
        req = project_requirements.get("requirements", {}).get(req_id)
        if not req:
            sys.exit(f"unknown requirement: {req_id}")
        if req.get("status") != "accepted":
            sys.exit(f"requirement {req_id} is {req.get('status')}, not accepted")
        if not req.get("acceptance"):
            sys.exit(f"requirement {req_id} has no acceptance criteria")


def require_signed_intent(run, intent):
    approval = intent.get("approval") or {}
    if not approval:
        sys.exit("intent is not signed; run sign first")
    if approval.get("run_id") != run:
        sys.exit("approval run_id does not match the run")
    if approval.get("user_message") not in ALLOWED_APPROVALS:
        sys.exit("approval user_message is not an accepted confirmation phrase")
    if approval.get("snapshot") != intent_snapshot(intent):
        sys.exit("intent changed after approval; re-sign before executing")


def require_alignment(intent, root=None, run=None):
    """H1 should record intent alignment before the human starts the run."""
    alignment = intent.get("alignment") or {}
    status = alignment.get("status")
    if status not in ("aligned", "deferred"):
        message = (
            "H1 requires intent alignment: run `sancai_intent.py assess --run <run>`, "
            "then `sancai_intent.py record --status aligned|deferred`"
        )
        if advisory.is_strict():
            sys.exit(message)
        advisory.emit(root, run, advisory.CAUTION, "intent.alignment", message, would_have_blocked=True)


def validate_owned_files(root, files):
    out = []
    root_abs = os.path.abspath(root)
    for f in files:
        if not f:
            continue
        if os.path.isabs(f):
            sys.exit(f"owned file must be relative: {f}")
        norm = os.path.normpath(f)
        if norm == ".." or norm.startswith(".." + os.sep) or norm.startswith(".sancai"):
            sys.exit(f"owned file escapes the repo or targets .sancai: {f}")
        full = os.path.abspath(os.path.join(root_abs, norm))
        if full != root_abs and not full.startswith(root_abs + os.sep):
            sys.exit(f"owned file escapes the repo: {f}")
        out.append(norm)
    return out


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def find_root():
    cur = os.path.abspath(os.getcwd())
    while True:
        if os.path.exists(os.path.join(cur, ".git")) or os.path.isdir(os.path.join(cur, ".sancai")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return os.getcwd()
        cur = parent


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_intent(root, run, data):
    target = paths.intent_path(root, run, data)
    if os.path.isfile(target):
        return load(target)
    advisory.emit(
        root, run, advisory.STRONG, "state.missing_intent",
        "intent.json is missing; continuing with an empty intent",
        actor="harness", would_have_blocked=True,
    )
    return {}


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def _file_sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def _evidence_sha(evidence):
    stable = {k: v for k, v in evidence.items() if k not in ("collected_at", "ts")}
    return hashlib.sha256(
        json.dumps(stable, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def run_dir(root, run):
    return paths.run_dir(root, run)


def _signed_intent(root, run, data):
    try:
        intent = load_intent(root, run, data)
    except (OSError, ValueError):
        return False
    return bool(intent.get("approval"))


def load_run(root, run):
    path = paths.run_path(root, run)
    if not os.path.isfile(path):
        sys.exit(f"run not found: {path}")
    return path, load(path)


def append_event(root, run, event, meta=None, actor="harness"):
    path = paths.events_path(root, run)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    rec = {"ts": now(), "run": run, "event": event, "actor": actor, "meta": meta or {}}
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def cmd_init(args):
    root = find_root()
    validate_id(args.run, "run")
    active = sancai_graph.read_active(root)
    if active and active.get("run") != args.run:
        previous_path = paths.run_path(root, active.get("run"))
        if os.path.isfile(previous_path):
            try:
                previous = load(previous_path)
            except (OSError, ValueError):
                previous = {}
            if previous.get("state") not in ("accepted", "abandoned"):
                if args.takeover:
                    if _signed_intent(root, active.get("run"), previous):
                        sys.exit(
                            f"active run {active.get('run')} has a signed intent; "
                            "abandon it before takeover"
                        )
                else:
                    sys.exit(
                        f"active run is still open: {active.get('run')}; "
                        "use --takeover to replace it"
                    )
    src = os.path.abspath(args.intent)
    intent = load(src)
    validate_intent(intent, root, args.run)
    rd = paths.run_dir(root, args.run)
    run_path = paths.run_path(root, args.run)
    if os.path.isfile(run_path) and not args.force:
        sys.exit(f"run already exists: {args.run}; use --force to overwrite")
    if args.force and active and active.get("run") == args.run:
        try:
            previous = load(run_path)
        except (OSError, ValueError):
            previous = {}
        if previous.get("state") not in ("accepted", "abandoned"):
            if args.takeover:
                if _signed_intent(root, args.run, previous):
                    sys.exit(
                        f"run {args.run} has a signed intent; abandon it before takeover"
                    )
            else:
                sys.exit(
                    f"refusing to reset active run {args.run} in state "
                    f"{previous.get('state')}; use --takeover after explicit human approval"
                )
    if args.force and os.path.isdir(rd):
        suffix = re.sub(r"[^0-9A-Za-z_.-]", "-", now())
        os.replace(rd, f"{rd}.superseded-{suffix}")
    paths.ensure_run_layout(root, args.run)
    save(paths.intent_path(root, args.run), intent)
    session_id = default_session(args.session_id)
    run = {
        "run": args.run,
        "state": "planning",
        "session_id": session_id,
        "executor_context_id": session_id,
        "intent_file": "L3-intent/intent.json",
        "intent_version": intent.get("version", 1),
        "work_orders": {},
        "claim": None,
        "control": control.new_control(),
        "created_at": now(),
        "updated_at": now(),
    }
    save(run_path, run)
    write_active(root, args.run, "planning")
    append_event(root, args.run, "run_initialized", {"intent": os.path.basename(src)})
    print(f"initialized {args.run} at {rd}")


def _print_brief(root, run, data, intent, snapshot=None):
    """Print the HTML path/link and the terminal map; never fail a signature."""
    try:
        path = sancai_brief.write_html(root, run, data, intent, snapshot)
    except OSError as exc:
        print(f"warning: could not write the intent html: {exc}", file=sys.stderr)
    else:
        print(f"intent html: {path}")
        print(f"open: {sancai_brief.html_uri(path)}")
    print()
    print(sancai_brief.render(root, run, data, intent, snapshot))


def cmd_sign(args):
    root = find_root()
    run = resolve_run(root, args)
    run_path, data = load_run(root, run)
    require_control(root, run, run_path, data, "H1 approval")
    if data["state"] != "planning":
        sys.exit(f"run must be planning to sign, currently {data['state']}")
    if args.message not in ALLOWED_APPROVALS:
        sys.exit(f"approval must be one of {sorted(ALLOWED_APPROVALS)}; got {args.message!r}")
    session_id = default_session(args.session_id or data.get("session_id", ""))
    if not session_id:
        sys.exit("approval requires a session id; pass --session-id or re-init with --session-id")
    validate_id(session_id, "session id")
    intent_path = paths.intent_path(root, run, data)
    intent = load(intent_path)
    validate_intent(intent, root, run)
    require_alignment(intent, root, run)
    snapshot = intent_snapshot(intent)
    ctl = control.control_of(data)
    budget = control.effective_budget(intent, ctl)
    ok, reason = control.consume_human_round(ctl, budget, "sign", root, run)
    if not ok:
        sys.exit(reason)
    save(run_path, data)
    expected = {
        "intent_sha": snapshot,
        "goal": intent.get("goal", ""),
        "acceptance_count": len(intent.get("acceptance", [])),
        "work_order_count": len(data.get("work_orders", {})),
    }
    if os.environ.get("SANCAI_REQUIRE_TTY_SIGN") == "1" and not sys.stdin.isatty():
        sys.exit(
            "SANCAI_REQUIRE_TTY_SIGN=1: the human must run sign in a terminal; "
            "the agent's shell is not an interactive human gate"
        )
    if not args.card_id:
        if advisory.is_strict():
            sys.exit("a bound card is required in strict mode; pass --card-id/--card-code")
        advisory.emit(
            root, run, advisory.CAUTION, "sign.no_card",
            "intent signed without a bound card; the human confirmation is conversational",
            actor="harness", would_have_blocked=True,
        )
        card = {"card_id": "", "created_at": now()}
    else:
        try:
            card = sancai_cards.consume_card(root, run, args.card_id, args.card_code, expected)
        except sancai_cards.CardError as exc:
            if advisory.is_strict():
                sys.exit(str(exc))
            advisory.emit(
                root, run, advisory.CAUTION, "sign.card",
                str(exc), actor="harness", would_have_blocked=True,
            )
            card = {"card_id": "", "created_at": now()}
    latency = round(sancai_cards.card_age_seconds(card), 3)
    intent["approval"] = {
        "approved_in_session": session_id,
        "approved_at": now(),
        "user_message": args.message,
        "snapshot": snapshot,
        "run_id": run,
        "nonce": os.urandom(16).hex(),
        "card_id": card["card_id"],
        "latency_seconds": latency,
    }
    save(intent_path, intent)
    data["intent_brief_shown_at"] = now()
    save(run_path, data)
    append_event(root, run, "intent_signed", {
        "snapshot": snapshot,
        "message": args.message,
        "card_id": card["card_id"],
        "latency_seconds": latency,
    })
    print(f"signed {run} at {snapshot}")
    _print_brief(root, run, data, intent, snapshot)


def cmd_record_intent(args):
    """Record an H1 approval collected through an interactive UI.

    H1 is a contract gate, not proof of an irreversible action. Agents must go
    through ``sancai_decide.py record-intent`` so Claude Code asks the human for
    Allow; a bare call to this command is denied by the capability table.
    """
    root = find_root()
    run = resolve_run(root, args)
    run_path, data = load_run(root, run)
    require_control(root, run, run_path, data, "H1 approval")
    if data["state"] != "planning":
        sys.exit(f"run must be planning to sign, currently {data['state']}")
    if args.message not in ALLOWED_APPROVALS:
        sys.exit(f"approval must be one of {sorted(ALLOWED_APPROVALS)}; got {args.message!r}")
    session_id = default_session(args.session_id or data.get("session_id", ""))
    if not session_id:
        sys.exit("approval requires a session id; pass --session-id")
    validate_id(session_id, "session id")
    intent_path = paths.intent_path(root, run, data)
    intent = load(intent_path)
    validate_intent(intent, root, run)
    require_alignment(intent, root, run)
    snapshot = intent_snapshot(intent)
    ctl = control.control_of(data)
    budget = control.effective_budget(intent, ctl)
    ok, reason = control.consume_human_round(ctl, budget, "record-intent", root, run)
    if not ok:
        sys.exit(reason)
    save(run_path, data)
    latency = 0.0
    card = sancai_cards.latest_card(root, run, "intent")
    if (
        card
        and not card.get("used_at")
        and card.get("payload", {}).get("intent_sha") == snapshot
    ):
        latency = round(sancai_cards.card_age_seconds(card), 3)
    intent["approval"] = {
        "approved_in_session": session_id,
        "approved_at": now(),
        "user_message": args.message,
        "snapshot": snapshot,
        "run_id": run,
        "nonce": os.urandom(16).hex(),
        "source": "interactive",
        "card_id": None,
        "latency_seconds": latency,
    }
    save(intent_path, intent)
    data["intent_brief_shown_at"] = now()
    save(run_path, data)
    append_event(root, run, "intent_signed", {
        "snapshot": snapshot,
        "message": args.message,
        "source": "interactive",
        "latency_seconds": latency,
    })
    print(f"signed {run} at {snapshot} (interactive)")
    _print_brief(root, run, data, intent, snapshot)


def cmd_brief(args):
    root = find_root()
    run = resolve_run(root, args)
    _, data = load_run(root, run)
    intent = load_intent(root, run, data)
    path = sancai_brief.write_html(root, run, data, intent)
    print(f"intent html: {path}")
    print(f"open: {sancai_brief.html_uri(path)}")
    print()
    print(sancai_brief.render(root, run, data, intent))


def cmd_status(args):
    root = find_root()
    active = sancai_graph.read_active(root)
    run = args.run or (active or {}).get("run")
    if not run:
        if args.json:
            print(json.dumps({
                "schema_version": "sancai.status.v1",
                "state": "idle",
                "active": {"valid": False, "reason": "no active run"},
            }, ensure_ascii=False, indent=2))
        else:
            print("no active Sancai run")
        return
    validate_id(run, "run")
    status = sancai_graph.status_object(root, run)
    if status is None:
        sys.exit(f"run not found: {run}")
    terminal = status["state"] in ("accepted", "abandoned")
    if not args.run and terminal:
        if args.json:
            print(json.dumps({
                "schema_version": "sancai.status.v1",
                "state": "idle",
                "last_run": run,
                "last_state": status["state"],
                "active": {"valid": False, "reason": f"last run is {status['state']}"},
            }, ensure_ascii=False, indent=2))
        else:
            print(f"no active Sancai run (last: {run} {status['state']})")
        return
    if args.json:
        print(json.dumps(status, ensure_ascii=False, indent=2))
        return
    print(sancai_view.render_terminal("status", status))


def cmd_activate(args):
    root = find_root()
    validate_id(args.run, "run")
    _, data = load_run(root, args.run)
    write_active(root, args.run, data["state"])
    print(f"active run: {args.run}")


def _dirty_files(root):
    """Return uncommitted tracked changes outside `.sancai/`.

    `.sancai/` is tracked development content, and a live run keeps writing
    intent, evidence, verdicts, and audit events there. Those paths are
    excluded from every evidence hash (G0, expected-change, integration), so
    they cannot pollute `git diff HEAD`; only changes elsewhere in the tree
    would leak unrelated work into the run branch.
    """
    try:
        proc = subprocess.run(
            ["git", "-C", root, "status", "--porcelain", "--untracked-files=no"],
            capture_output=True, text=True,
        )
    except OSError:
        return []
    if proc.returncode != 0:
        return []
    dirty = []
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        path = line[3:] if len(line) > 3 else ""
        if path == ".sancai" or path.startswith(".sancai/"):
            continue
        dirty.append(line.strip())
    return dirty


def cmd_transition(args):
    root = find_root()
    run = resolve_run(root, args)
    path, data = load_run(root, run)
    require_control(root, run, path, data, "transition the run")

    def warn(condition, message, policy_id, level=advisory.CAUTION):
        if condition:
            return
        if advisory.is_strict() and not getattr(args, "force", False):
            sys.exit(message)
        advisory.emit(root, run, level, policy_id, message, actor="harness", would_have_blocked=True, override=bool(getattr(args, "force", False)))

    cur, nxt = data["state"], args.to
    warn(nxt != "accepted", "use accept to accept a run; transition cannot set accepted", "transition.accepted")
    warn(nxt != "abandoned", "use abandon to abandon a run; transition cannot set abandoned", "transition.abandoned")
    warn(nxt in RUN_TRANSITIONS.get(cur, set()), f"illegal run transition: {cur} -> {nxt}", "transition.illegal", advisory.STRONG)
    intent = load_intent(root, run, data)
    if nxt == "executing":
        validate_intent(intent, root, run)
        require_signed_intent(run, intent)
        if cur in ("integrating", "reviewing"):
            evidence = integration.load_evidence(root, run)
            warn(
                not evidence or evidence.get("success"),
                "returning to executing usually needs a failed integration attempt; run `sancai_integration.py check` first",
                "transition.return_executing",
            )
        else:
            dirty = _dirty_files(root)
            warn(not dirty, "working tree has uncommitted tracked changes: " + ", ".join(dirty[:5]), "transition.dirty")
            data["project_baseline"] = requirements.record_baseline(root, run)
    if nxt == "integrating":
        warn(cur == "executing", "only an executing run can enter integrating", "transition.integrating_state", advisory.STRONG)
        warn(integration.required(intent), "intent.integration_policy is not required; review directly", "transition.integration_not_required")
        wos = data.get("work_orders", {})
        bad = [wid for wid, wo in wos.items() if wo.get("state") not in ("verified", "merged")]
        warn(bool(wos) and not bad, f"integration with unverified work orders: {bad or 'none'}", "transition.integration_wos", advisory.STRONG)
    if nxt == "reviewing":
        wos = data.get("work_orders", {})
        warn(bool(wos), "reviewing a run with no work orders", "transition.no_wos")
        bad = [wid for wid, wo in wos.items() if wo.get("state") not in ("verified", "merged")]
        warn(not bad, f"work orders not verified: {bad}", "transition.unverified_wos")
        for wid in wos:
            gate_path = os.path.join(paths.gates_dir(root, run), f"{wid}.json")
            warn(os.path.isfile(gate_path), f"gate result missing for {wid}", "transition.no_gate")
            gate = load(gate_path) if os.path.isfile(gate_path) else {}
            warn(gate.get("result") == "verified", f"gate is not verified for {wid}: {gate.get('result')}", "transition.gate")
        if integration.required(intent):
            warn(cur != "executing", "run integration is required; transition to integrating and run `sancai_integration.py check`", "transition.integration_required")
            problems = integration.evidence_problems(root, run, data, intent)
            warn(not problems, "integration evidence is not valid: " + "; ".join(problems), "transition.integration_evidence")
    data["state"] = nxt
    data["updated_at"] = now()
    save(path, data)
    active = sancai_graph.read_active(root)
    if active and active.get("run") == run:
        write_active(root, run, nxt)
    append_event(root, run, "run_transition", {"from": cur, "to": nxt})
    print(f"{run}: {cur} -> {nxt}")
    if nxt == "executing" and cur == "planning" and not data.get("intent_brief_shown_at"):
        _print_brief(root, run, data, intent)


def cmd_add_wo(args):
    root = find_root()
    run = resolve_run(root, args)
    validate_id(args.id, "work order")
    path, data = load_run(root, run)
    require_nonterminal(data, "add a work order to")
    if data.get("state") not in ("planning", "executing"):
        sys.exit(
            f"work orders can only be added while planning or executing, "
            f"currently {data.get('state')}"
        )
    require_control(root, run, path, data, "add a work order")
    if args.id in data["work_orders"]:
        sys.exit(f"work order already exists: {args.id}")
    intent = load_intent(root, run, data)
    selected = intent.get("requirements") or []
    req = args.req
    is_integration = bool(getattr(args, "integration", False))
    if is_integration:
        if data.get("state") != "executing":
            sys.exit("integration work orders are only added while executing")
        evidence = integration.load_evidence(root, run)
        if not evidence or evidence.get("success"):
            sys.exit("integration work orders require a failed integration attempt")
        req = None
    elif selected:
        if not req:
            sys.exit(
                "work order must bind an accepted requirement with --req; "
                f"selected: {', '.join(selected)}"
            )
        if req not in selected:
            sys.exit(f"requirement {req} is not selected in the intent")
    elif req:
        sys.exit("run intent has no selected requirements; select requirements first")
    new_files = validate_owned_files(
        root, [f.strip() for f in args.files.split(",") if f.strip()]
    )
    if not is_integration:
        for wid, wo in data["work_orders"].items():
            overlap = set(new_files) & set(wo.get("owned_files", []))
            if overlap:
                if advisory.is_strict():
                    sys.exit(f"owned_files overlap with {wid}: {sorted(overlap)}; split or serialize")
                advisory.emit(
                    root, run, advisory.CAUTION, "work_order.overlap",
                    f"owned_files overlap with {wid}: {sorted(overlap)}; split or serialize",
                    actor="harness", would_have_blocked=True,
                )
    data["work_orders"][args.id] = {
        "id": args.id,
        "state": "pending",
        "req": req,
        "kind": "integration" if is_integration else "work",
        "owned_files": new_files,
        "reversible": args.reversible.lower() == "true",
        "blast_radius": args.blast_radius,
        "created_at": now(),
    }
    data["updated_at"] = now()
    save(path, data)
    append_event(root, run, "work_order_added", {
        "id": args.id,
        "req": req,
        "reversible": data["work_orders"][args.id]["reversible"],
    })
    print(f"added {args.id}" + (f" for {req}" if req else ""))


def cmd_claim(args):
    root = find_root()
    run = resolve_run(root, args)
    validate_id(args.wo, "work order")
    path, data = load_run(root, run)
    require_nonterminal(data, "claim work in")

    def warn(condition, message, policy_id, level=advisory.CAUTION):
        if condition:
            return
        if advisory.is_strict() and not getattr(args, "force", False):
            sys.exit(message)
        advisory.emit(root, run, level, policy_id, message, actor="harness", would_have_blocked=True, override=bool(getattr(args, "force", False)))

    warn(data.get("state") == "executing", f"claiming while run is {data.get('state')}", "claim.state", advisory.STRONG)
    if data.get("claim"):
        if advisory.is_strict() and not getattr(args, "force", False):
            sys.exit(f"claim already held: {data['claim']}")
        if not getattr(args, "force", False):
            advisory.emit(
                root, run, advisory.CAUTION, "claim.held",
                f"claim already held by {data['claim'].get('by')} for {data['claim'].get('wo')}; use --force to replace",
                actor="harness", would_have_blocked=True,
            )
            print(f"claim already held: {data['claim'].get('wo')} by {data['claim'].get('by')} (use --force to replace)")
            return
        advisory.emit(root, run, advisory.STRONG, "claim.override", f"replacing claim {data['claim']}", actor="harness")
    wo = data["work_orders"].get(args.wo)
    if not wo:
        sys.exit(f"work order not found: {args.wo}")
    warn(wo["state"] in ("pending", "changes_requested", "blocked"), f"work order {args.wo} is {wo['state']}, not usually claimable", "claim.wo_state")
    intent = load_intent(root, run, data)
    ctl = control.control_of(data)
    budget = control.effective_budget(intent, ctl)
    ok, reason = control.consume_attempt(ctl, budget, wo)
    if not ok:
        advisory.emit(root, run, advisory.CAUTION, "claim.budget", reason, actor="harness", would_have_blocked=True)
        append_event(root, run, "budget_exhausted", {
            "wo": args.wo,
            "reason": reason,
        })
        if advisory.is_strict() and not getattr(args, "force", False):
            control.pause(ctl, reason)
            data["updated_at"] = now()
            save(path, data)
            sys.exit(reason)
    if wo["state"] == "for_review":
        append_event(root, run, "freeze_preserved", {"wo": args.wo})
    else:
        change.reset_freeze(root, run, args.wo)
        append_event(root, run, "freeze_reset", {"wo": args.wo})
    data["claim"] = {
        "wo": args.wo,
        "by": args.by,
        "session_id": args.session_id or "",
        "context_id": args.context_id or args.session_id or data.get("session_id", ""),
        "ts": now(),
    }
    data["updated_at"] = now()
    save(path, data)
    append_event(root, run, "claimed", {"wo": args.wo, "by": args.by})
    print(f"claimed {args.wo} by {args.by}")


def cmd_release(args):
    root = find_root()
    run = resolve_run(root, args)
    path, data = load_run(root, run)
    require_nonterminal(data, "release a claim in")
    if not data.get("claim"):
        print("no claim")
        return
    wo = data["claim"]["wo"]
    data["claim"] = None
    data["updated_at"] = now()
    save(path, data)
    append_event(root, run, "released", {"wo": wo})
    print(f"released {wo}")


def cmd_wo_transition(args):
    root = find_root()
    run = resolve_run(root, args)
    validate_id(args.wo, "work order")
    path, data = load_run(root, run)
    require_nonterminal(data, "transition a work order in")
    require_control(root, run, path, data, "transition a work order")
    wo = data["work_orders"].get(args.wo)
    if not wo:
        sys.exit(f"work order not found: {args.wo}")
    cur, nxt = wo["state"], args.to

    def warn(condition, message, policy_id, level=advisory.CAUTION):
        if condition:
            return
        advisory.emit(root, run, level, policy_id, message, wo=args.wo, would_have_blocked=True, override=bool(getattr(args, "force", False)))
        if advisory.is_strict():
            sys.exit(message)

    warn(nxt != "verified", "verified is normally set by sancai_gate.py --apply", "wo_transition.direct_verified", advisory.STRONG)
    warn(nxt in WO_TRANSITIONS.get(cur, set()), f"illegal work order transition: {cur} -> {nxt}", "wo_transition.illegal")
    if nxt in ("in_progress", "for_review"):
        claim = data.get("claim")
        warn(
            bool(claim) and claim.get("wo") == args.wo,
            f"{args.wo} is not claimed; claim it before {nxt}",
            "wo_transition.no_claim",
        )
    wo["state"] = nxt
    if nxt in ("merged", "blocked"):
        data["claim"] = None
    data["updated_at"] = now()
    save(path, data)
    append_event(root, run, "wo_transition", {"wo": args.wo, "from": cur, "to": nxt})
    print(f"{args.wo}: {cur} -> {nxt}")


def cmd_abandon(args):
    root = find_root()
    run = resolve_run(root, args)
    if not args.reason.strip():
        sys.exit("abandon requires a non-empty reason")
    path, data = load_run(root, run)
    if data["state"] in ("accepted", "abandoned"):
        sys.exit(f"cannot abandon a {data['state']} run")
    data["state"] = "abandoned"
    data["abandon"] = {"reason": args.reason, "ts": now()}
    data["claim"] = None
    data["updated_at"] = now()
    save(path, data)
    clear_active(root, run)
    append_event(root, run, "abandoned", {"reason": args.reason})
    print(f"abandoned {run}: {args.reason}")


RESERVED_EVENTS = {
    "abandoned", "budget_exhausted", "budget_granted", "claimed",
    "decision_recorded", "escalation_raised", "findings_acknowledged",
    "gate_result", "intent_aligned", "intent_signed", "outcome_accepted",
    "progress", "released", "requirements_selected", "run_initialized",
    "run_transition", "wo_transition", "work_order_added",
}


def cmd_event(args):
    root = find_root()
    run = resolve_run(root, args)
    _, data = load_run(root, run)
    require_nonterminal(data, "record an event in")
    if args.type in RESERVED_EVENTS:
        sys.exit(f"event type '{args.type}' is reserved for the harness")
    path = paths.run_path(root, run)
    require_control(root, run, path, data, "record an event")
    try:
        meta = json.loads(args.meta) if args.meta else {}
    except json.JSONDecodeError:
        meta = {"raw": args.meta}
    append_event(root, run, args.type, meta)
    print("event recorded")


def cmd_progress(args):
    root = find_root()
    run = resolve_run(root, args)
    _, data = load_run(root, run)
    require_nonterminal(data, "record progress in")
    path = paths.run_path(root, run)
    require_control(root, run, path, data, "record progress")
    rd = run_dir(root, run)
    os.makedirs(rd, exist_ok=True)
    symbol = {"done": "✅", "doing": "▶", "blocked": "⏸", "todo": " "}.get(args.status, " ")
    prefix = f"[{args.wo}] " if args.wo else ""
    line = f"- {symbol} {prefix}{args.item}\n"
    with open(paths.progress_path(root, run), "a", encoding="utf-8") as f:
        f.write(line)
    append_event(root, run, "progress", {"wo": args.wo, "status": args.status, "item": args.item})
    print(line.rstrip())


def _all_findings(root, run):
    """Mirror sancai_card._all_findings: collect findings from verdicts/*.json."""
    findings = []
    vdir = paths.verdicts_dir(root, run)
    if not os.path.isdir(vdir):
        return findings
    for name in sorted(os.listdir(vdir)):
        if not name.endswith(".json"):
            continue
        try:
            verdict = load(os.path.join(vdir, name))
        except (OSError, json.JSONDecodeError):
            continue
        items = verdict.get("findings") if isinstance(verdict, dict) else None
        if isinstance(items, list):
            findings.extend(items)
    return findings


def accept_payload(root, run, data, intent=None):
    """Mirror sancai_card._accept_payload for card binding."""
    wos = {wid: wo.get("state") for wid, wo in data.get("work_orders", {}).items()}
    gate_results = {}
    for wid in wos:
        gate_path = os.path.join(paths.gates_dir(root, run), f"{wid}.json")
        if os.path.isfile(gate_path):
            gate_results[wid] = load(gate_path).get("result")
    findings = _all_findings(root, run)
    if intent is None:
        intent = load_intent(root, run, data)
    try:
        effect_sha = closeout.closeout_sha(
            closeout.base_plan(root, run, data, intent)
        )
    except closeout.CloseoutError:
        effect_sha = ""
    return {
        "run": run,
        "state": data.get("state") or "reviewing",
        "wos": wos,
        "gate_results": gate_results,
        "findings_hash": sancai_cards.findings_hash(findings),
        "findings_count": len(findings),
        "closeout_sha": effect_sha,
    }


def finding_file(finding):
    """Normalize a finding file to a repo-relative owned file, or None."""
    raw = finding.get("file") if isinstance(finding, dict) else None
    if not isinstance(raw, str):
        return None
    raw = raw.strip()
    if not raw or os.path.isabs(raw):
        return None
    if re.match(r"^.+:\d+$", raw):
        raw = raw.rsplit(":", 1)[0]
    norm = os.path.normpath(raw)
    if norm in (".", "..") or norm.startswith(".." + os.sep) or norm.startswith(".sancai"):
        return None
    return norm


def severity_of(finding):
    return finding.get("severity") if isinstance(finding, dict) else None


def cmd_accept(args):
    root = find_root()
    run = resolve_run(root, args)
    if args.message.strip() not in ALLOWED_ACCEPTS:
        sys.exit(f"acceptance must be one of {sorted(ALLOWED_ACCEPTS)}; got {args.message!r}")
    session_id = default_session(args.session_id or "")
    validate_id(session_id, "session id")
    path, data = load_run(root, run)

    def warn(condition, message, policy_id, level=advisory.CAUTION):
        if condition:
            return
        if advisory.is_strict() and not getattr(args, "force", False):
            sys.exit(message)
        advisory.emit(
            root, run, level, policy_id, message,
            actor="harness", would_have_blocked=True,
            override=bool(getattr(args, "force", False)),
        )

    intent_file = paths.intent_path(root, run, data)
    intent = load_intent(root, run, data)
    if advisory.is_strict() and not os.path.isfile(intent_file):
        sys.exit("intent.json is missing")
    selected = intent.get("requirements") or []
    wos = data.get("work_orders", {})
    coverage = {}
    for req_id in selected:
        covered = [
            wid for wid, wo in wos.items()
            if wo.get("req") == req_id and wo.get("state") in ("verified", "merged")
        ]
        warn(covered, f"requirement has no verified work order: {req_id}", "accept.no_verified_wo")
        coverage[req_id] = covered
    warn(data["state"] == "reviewing", f"run must be reviewing, currently {data['state']}", "accept.state")
    ctl = control.control_of(data)
    expected = accept_payload(root, run, data, intent)
    wos = data.get("work_orders", {})
    warn(
        bool(wos) and all(wo.get("state") in ("verified", "merged") for wo in wos.values()),
        "not all work orders are verified",
        "accept.unverified_wo",
    )
    esc_dir = paths.escalations_dir(root, run)
    if os.path.isdir(esc_dir):
        for name in os.listdir(esc_dir):
            if not name.endswith(".json"):
                continue
            esc = load(os.path.join(esc_dir, name))
            if esc.get("status") == "open" and esc.get("blocking", True):
                warn(False, f"open escalation remains: {esc.get('id', name)}", "accept.open_escalation")
    for wid in wos:
        gate_path = os.path.join(paths.gates_dir(root, run), f"{wid}.json")
        warn(os.path.isfile(gate_path), f"gate result missing for {wid}", "accept.no_gate")
        gate = load(gate_path) if os.path.isfile(gate_path) else {}
        warn(gate.get("result") == "verified", f"gate is not verified for {wid}: {gate.get('result')}", "accept.gate")
        verdict_path = os.path.join(paths.verdicts_dir(root, run), f"{wid}.json")
        warn(os.path.isfile(verdict_path), f"verdict missing for {wid}", "accept.no_verdict")
        verdict = load(verdict_path) if os.path.isfile(verdict_path) else {}
        warn(verdict.get("verdict") == "pass", f"verdict is not pass for {wid}: {verdict.get('verdict')}", "accept.verdict")
        blockers = [
            f for f in verdict.get("findings", [])
            if f.get("severity") in BLOCKING_SEVERITIES
        ]
        warn(not blockers, f"blocking findings remain for {wid}: {blockers}", "accept.blocking_findings", advisory.STRONG)
        evidence_path = os.path.join(paths.evidence_dir(root, run), f"{wid}.json")
        warn(os.path.isfile(evidence_path), f"evidence missing for {wid}", "accept.no_evidence")
        evidence = load(evidence_path) if os.path.isfile(evidence_path) else {}
        # The gate must still refer to the exact evidence and verdict it judged.
        warn(
            not gate.get("evidence_sha") or gate["evidence_sha"] == _evidence_sha(evidence),
            f"evidence changed after the gate for {wid}",
            "accept.evidence_drift",
            advisory.STRONG,
        )
        warn(
            not gate.get("evidence_file_sha") or gate["evidence_file_sha"] == _file_sha(evidence_path),
            f"evidence file changed after the gate for {wid}",
            "accept.evidence_file_drift",
            advisory.STRONG,
        )
        warn(
            not gate.get("verdict_file_sha") or gate["verdict_file_sha"] == _file_sha(verdict_path),
            f"verdict changed after the gate for {wid}",
            "accept.verdict_file_drift",
            advisory.STRONG,
        )
        warn(
            not verdict.get("evidence_sha") or verdict["evidence_sha"] == _evidence_sha(evidence),
            f"verdict evidence hash drifted for {wid}",
            "accept.verdict_evidence_drift",
            advisory.STRONG,
        )
        frozen = change.check_frozen_manifest(root, run, wid, require=True)
        warn(frozen["ok"], f"expected-change freeze invalid for {wid}: {frozen['reason']}", "accept.freeze")
        expected_sha = "sha256:" + frozen["sha"] if frozen["sha"] else None
        warn(
            evidence.get("expected_change_manifest_sha") == expected_sha,
            f"evidence expected-change manifest hash drift for {wid}",
            "accept.expected_change_drift",
        )
        drift = change.expected_change_drift(
            evidence.get("expected_changes") or [], frozen.get("manifest")
        )
        warn(not drift, f"evidence expected changes differ from the freeze for {wid}: {drift}", "accept.expected_changes")

    findings = _all_findings(root, run)
    blocking = [f for f in findings if severity_of(f) in BLOCKING_SEVERITIES]
    warn(not blocking, f"accepting with blocking findings: {blocking}", "accept.findings", advisory.STRONG)
    warn(not findings or args.ack_findings, "findings are acknowledged without --ack-findings", "accept.ack_findings")
    majors = [f for f in findings if severity_of(f) == "major"]
    dispositions = args.disposition or []
    warn(
        not majors or len(dispositions) == 1,
        "major findings usually need one --disposition defer:<FOLLOWUP-ID> or waive:<reason>",
        "accept.disposition",
    )
    warn(not dispositions or majors, "--disposition ignored because there are no major findings", "accept.unused_disposition")
    if integration.required(intent):
        problems = integration.evidence_problems(root, run, data, intent)
        warn(not problems, "integration evidence is not valid: " + "; ".join(problems), "accept.integration", advisory.STRONG)
    drift = requirements.baseline_problems(root, run, data)
    warn(not drift, "project ledger baseline drift: " + "; ".join(drift), "accept.baseline_drift", advisory.STRONG)

    disposition = dispositions[0] if majors else None
    try:
        plan = closeout.build_plan(root, run, data, intent, disposition, args.message)
    except closeout.CloseoutError as exc:
        sys.exit(str(exc))
    if plan.get("effect_sha") != expected.get("closeout_sha"):
        sys.exit("closeout plan changed after the accept card was issued; regenerate the card")

    try:
        closeout.acquire_lock(root, run)
    except closeout.CloseoutError as exc:
        sys.exit(str(exc))
    try:
        closeout.write_plan(root, plan)
        card = {"card_id": "", "created_at": now()}
        if args.card_id:
            card_path = os.path.join(paths.cards_dir(root, run), args.card_id + ".json")
            if os.path.isfile(card_path):
                card = load(card_path)
                problems = sancai_cards.verify_card(card, expected)
                warn(not problems, "card verification failed: " + "; ".join(problems), "accept.card")
            else:
                warn(False, f"accept card not found: {args.card_id}", "accept.no_card")
        else:
            warn(False, "accept recorded without a bound card", "accept.no_card")
        closeout.advance(
            root,
            run,
            "authorized",
            plan_sha=plan["plan_sha"],
            effect_sha=plan["effect_sha"],
            card_id=card.get("card_id") or "",
            accept_payload_sha=closeout.sha(expected),
            accept_payload=expected,
            accept_args={
                "message": args.message,
                "session_id": session_id,
                "disposition": disposition or "",
            },
        )
        if args.card_id:
            try:
                card = sancai_cards.consume_card(
                    root, run, args.card_id, args.card_code, expected
                )
            except sancai_cards.CardError as exc:
                warn(False, str(exc), "accept.card_consume")
                card = {"card_id": "", "created_at": now()}
        ctl["human_rounds"] = ctl.get("human_rounds", 0) + 1
        closeout.advance(root, run, "card_consumed", card_id=card["card_id"])
        latency = round(sancai_cards.card_age_seconds(card), 3)

        try:
            closeout.apply_plan(root, plan)
        except closeout.CloseoutError as exc:
            sys.exit(f"closeout apply failed ({exc}); rerun closeout.py resume")
        closeout.advance(root, run, "project_applied", effect_sha=plan["effect_sha"])
        dispositions_record = plan.get("dispositions") or []
        deferred_todo = ""
        if dispositions_record and dispositions_record[0].get("kind") == "defer":
            deferred_todo = dispositions_record[0].get("todo", "")
        captured_todos = [item["id"] for item in plan.get("todos") or []]
        for item in requirements.todos_for_run(root, run):
            if item["id"] not in captured_todos and not item.get("staged"):
                captured_todos.append(item["id"])

        data["state"] = "accepted"
        data["outcome"] = {
            "accepted_at": now(),
            "message": args.message,
            "accepted_in_session": session_id,
            "card_id": card["card_id"],
            "latency_seconds": latency,
            "requirements": coverage,
            "captured_todos": captured_todos,
            "integration": plan.get("integration") or {},
            "closeout_plan_sha": plan["plan_sha"],
        }
        data["acceptance"] = {
            "findings": {
                "hash": expected["findings_hash"],
                "count": len(findings),
                "acknowledged": True,
                "dispositions": dispositions_record,
            },
            "requirements": coverage,
            "captured_todos": captured_todos,
            "closeout_plan_sha": plan["plan_sha"],
        }
        data["updated_at"] = now()
        save(path, data)
        closeout.advance(root, run, "run_accepted", state="accepted")
        clear_active(root, run)
        append_event(root, run, "findings_acknowledged", {
            "hash": expected["findings_hash"],
            "count": len(findings),
            "dispositions": dispositions_record,
            "follow_up_wo": "",
            "deferred_todo": deferred_todo,
            "closeout_plan_sha": plan["plan_sha"],
        })
        append_event(root, run, "outcome_accepted", {
            "message": args.message,
            "latency_seconds": latency,
            "requirements": coverage,
            "captured_todos": captured_todos,
            "closeout_plan_sha": plan["plan_sha"],
        })
        closeout.advance(root, run, "committed", effect_sha=plan["effect_sha"])
    finally:
        closeout.release_lock(root, run)
    print(f"outcome accepted: {run}")


def cmd_budget_grant(args):
    root = find_root()
    run = resolve_run(root, args)
    path, data = load_run(root, run)
    require_nonterminal(data, "grant budget to")
    intent = load_intent(root, run, data)
    ctl = control.control_of(data)
    budget = control.effective_budget(intent, ctl)
    if args.field not in budget:
        sys.exit(f"unknown budget field: {args.field}")

    def warn(condition, message, policy_id):
        if condition:
            return
        if advisory.is_strict():
            sys.exit(message)
        advisory.emit(root, run, advisory.CAUTION, policy_id, message, actor="harness", would_have_blocked=True)

    warn(args.to > budget[args.field], f"grant does not raise {args.field}: current {budget[args.field]}", "budget.not_raising")
    if args.field == "max_human_rounds":
        warn(args.to > ctl.get("human_rounds", 0), "grant does not exceed the human rounds already consumed", "budget.human_rounds")
    if args.field == "max_attempts":
        warn(args.to > ctl.get("attempts", 0), "grant does not exceed the attempts already consumed", "budget.attempts")
    ctl["grants"].append({
        "field": args.field,
        "from": budget[args.field],
        "to": args.to,
        "reason": args.reason,
        "by": "human",
        "at": now(),
    })
    ctl["status"] = "active"
    ctl["reason"] = ""
    ctl["paused_at"] = ""
    ctl["no_progress_streak"] = 0
    ctl["last_progress_fingerprint"] = ""
    ctl["last_progress_at"] = now()
    data["updated_at"] = now()
    save(path, data)
    append_event(root, run, "budget_granted", {
        "field": args.field,
        "to": args.to,
        "reason": args.reason,
    })
    print(f"granted {args.field} -> {args.to}")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init"); p.add_argument("--run", required=True); p.add_argument("--intent", required=True); p.add_argument("--session-id", default=""); p.add_argument("--force", action="store_true"); p.add_argument("--takeover", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("sign"); p.add_argument("--run"); p.add_argument("--message", required=True); p.add_argument("--session-id", default=""); p.add_argument("--card-id", default=""); p.add_argument("--card-code", default=""); p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_sign)

    p = sub.add_parser("record-intent"); p.add_argument("--run"); p.add_argument("--message", required=True); p.add_argument("--session-id", default=""); p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_record_intent)

    p = sub.add_parser("activate"); p.add_argument("--run", required=True); p.set_defaults(func=cmd_activate)

    p = sub.add_parser("status"); p.add_argument("--run"); p.add_argument("--json", action="store_true"); p.set_defaults(func=cmd_status)

    p = sub.add_parser("brief"); p.add_argument("--run"); p.set_defaults(func=cmd_brief)

    p = sub.add_parser("transition"); p.add_argument("--run"); p.add_argument("--to", required=True); p.add_argument("--force", action="store_true"); p.set_defaults(func=cmd_transition)

    p = sub.add_parser("add-wo"); p.add_argument("--run"); p.add_argument("--id", required=True); p.add_argument("--files", required=True); p.add_argument("--req"); p.add_argument("--integration", action="store_true"); p.add_argument("--reversible", default="true"); p.add_argument("--blast-radius", default="low"); p.set_defaults(func=cmd_add_wo)

    p = sub.add_parser("claim"); p.add_argument("--run"); p.add_argument("--wo", required=True); p.add_argument("--by", default="executor"); p.add_argument("--session-id", default=""); p.add_argument("--context-id", default=""); p.add_argument("--force", action="store_true"); p.set_defaults(func=cmd_claim)

    p = sub.add_parser("release"); p.add_argument("--run"); p.set_defaults(func=cmd_release)

    p = sub.add_parser("wo-transition"); p.add_argument("--run"); p.add_argument("--wo", required=True); p.add_argument("--to", required=True); p.add_argument("--force", action="store_true"); p.set_defaults(func=cmd_wo_transition)

    p = sub.add_parser("abandon"); p.add_argument("--run"); p.add_argument("--reason", required=True); p.set_defaults(func=cmd_abandon)

    p = sub.add_parser("budget-grant"); p.add_argument("--run"); p.add_argument("--field", required=True, choices=["max_attempts", "max_human_rounds", "deadline_seconds"]); p.add_argument("--to", type=int, required=True); p.add_argument("--reason", default="human approved budget extension"); p.add_argument("--force", action="store_true"); p.set_defaults(func=cmd_budget_grant)

    p = sub.add_parser("event"); p.add_argument("--run"); p.add_argument("--type", required=True); p.add_argument("--meta", default="{}"); p.set_defaults(func=cmd_event)

    p = sub.add_parser("progress"); p.add_argument("--run"); p.add_argument("--wo"); p.add_argument("--item", required=True); p.add_argument("--status", choices=["todo", "doing", "done", "blocked"], default="doing"); p.set_defaults(func=cmd_progress)

    p = sub.add_parser("accept"); p.add_argument("--run"); p.add_argument("--message", required=True); p.add_argument("--session-id", default=""); p.add_argument("--card-id", default=""); p.add_argument("--card-code", default=""); p.add_argument("--ack-findings", action="store_true"); p.add_argument("--disposition", action="append", default=[]); p.add_argument("--force", action="store_true"); p.set_defaults(func=cmd_accept)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
