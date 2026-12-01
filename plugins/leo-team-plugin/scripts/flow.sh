#!/usr/bin/env bash
# flow.sh — leo-team-plugin run state controller (bash + python3, no jq).
# This is the ONLY writer of flow.json: every mutation bumps `seq`, re-stamps
# `digest`, and appends a line to events.jsonl.
#
# Usage:
#   flow.sh init --run <name>
#   flow.sh next | status | checkpoint --note "<text>"
#   flow.sh transition --to <state> [--unit <WP-ID>] [--by <name>]
#   flow.sh add-unit --id <WP-ID> --owner <role> --files "<glob,glob>" [--by <name>]
#   flow.sh claim --unit <WP-ID> [--files "<glob,glob>"] | release
#   flow.sh reopen --unit <WP-ID> --reason <text> [--force true]
#   flow.sh recover | set [--science-gate-researcher true|false]
#               [--science-gate-auditor true|false] [--branch <b>] [--round <n>]
#   flow.sh unit set-files --unit <U> --files "<glob,glob>"
#   flow.sh unit split --unit <U> --into <V> --files "<glob,glob>"
#   flow.sh unit move-file --from <U> --to <V> --file <glob>
#   flow.sh scope request --unit <U> --file <path> --reason <text>
#   flow.sh scope grant|revoke --id <S-id> | scope list
#   flow.sh grant request --scope push|merge|force_push --branch <b> [--remote origin]
#   flow.sh grant approve --id <G-id> --evidence "<user words>" [--ttl-minutes 15]
#   flow.sh grant revoke --id <G-id> | grant list
#   flow.sh await --unit <U> --until <lane> [--timeout 100]
#   flow.sh lease acquire|renew|release [--session <id>] [--force true]
#   flow.sh verify-state [--repair | --ack-loss --note <text>]
#
# State: <repo>/.team/<run>/{flow.json,authority.json,events.jsonl}
#        (base dir override: LEO_TEAM_DIR)
# Scope: validates transition legality and records authority; content gates live
#        in phases/*.md and check-team-complete.sh.
set -euo pipefail

LEO_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export LEO_SCRIPT_DIR

python3 - "$@" <<'PY'
import json
import fcntl
import hashlib
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = 2

MISSION_STATES = ["planning", "gate", "executing", "reviewing", "verified", "blocked"]
MISSION_TRANSITIONS = {
    "planning": {"gate", "blocked"},
    "gate": {"executing", "blocked"},
    "executing": {"reviewing", "blocked"},
    "reviewing": {"verified", "blocked"},
    "verified": {"blocked"},
    "blocked": set(),
}

UNIT_STATES = [
    "pending", "in_progress", "for_review", "approved",
    "merged", "verified", "changes_requested", "blocked",
]
UNIT_TRANSITIONS = {
    "pending": {"in_progress", "blocked"},
    "in_progress": {"for_review", "blocked"},
    "for_review": {"approved", "changes_requested", "blocked"},
    "changes_requested": {"in_progress", "blocked"},
    "approved": {"merged", "blocked"},
    "merged": {"verified", "blocked"},
    "verified": {"blocked"},
    "blocked": set(),
}
CLAIMABLE_LANES = {"pending", "in_progress", "changes_requested"}

GRANT_SCOPES = {"push", "merge", "force_push"}
BROAD_GLOBS = {"*", "**", "**/*", "**/**", "/*", "./**"}
MAX_INLINE_EVENTS = 200


def fail(msg, code=1):
    print(f"Error: {msg}", file=sys.stderr)
    sys.exit(code)


def now_dt():
    return datetime.now(timezone.utc)


def now_iso():
    return now_dt().strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_in(minutes):
    return (now_dt() + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def base_dir():
    env = os.environ.get("LEO_TEAM_DIR")
    return Path(env) if env else Path.cwd() / ".team"


def find_flow(base):
    direct = base / "flow.json"
    if direct.is_file():
        return direct
    if base.is_dir():
        cands = sorted(base.glob("*/flow.json"), key=lambda p: p.stat().st_mtime, reverse=True)
        if cands:
            return cands[0]
    return None


def migrate(flow):
    schema = int(flow.get("schema", 1) or 1)
    if schema > SCHEMA:
        fail(f"flow.json schema {schema} is newer than this flow.sh ({SCHEMA}); upgrade the plugin first")
    flow.setdefault("scope_grants", [])
    flow.setdefault("scope_requests", [])
    flow.setdefault("lease", None)
    flow.setdefault("seq", len(flow.get("events") or []))
    flow["schema"] = SCHEMA
    return flow


_LOCK_HANDLE = None


def acquire_lock(path, timeout=10.0):
    """Hold an exclusive lock for the life of the process.

    Every mutating verb is read-modify-write; without this two concurrent
    invocations both read seq=N and one update is silently lost.
    """
    global _LOCK_HANDLE
    if _LOCK_HANDLE is not None:
        return
    handle = open(path.parent / ".flow.lock", "a+")
    deadline = time.time() + timeout
    while True:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            _LOCK_HANDLE = handle
            return
        except OSError:
            if time.time() > deadline:
                fail("another flow.sh process is holding the run lock; retry in a moment")
            time.sleep(0.05)


def load_flow(lock=True):
    path = find_flow(base_dir())
    if path is None:
        fail(f"flow.json not found (dir: {base_dir()}). Run flow.sh init --run <name> first")
    if lock:
        acquire_lock(path)
    try:
        return path, migrate(json.loads(path.read_text(encoding="utf-8")))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"Cannot read {path}: {exc}")


def compute_digest(flow):
    payload = {k: v for k, v in flow.items() if k != "digest"}
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def append_event(flow, event):
    event = {"ts": now_iso(), **event}
    events = flow.setdefault("events", [])
    events.append(event)
    if len(events) > MAX_INLINE_EVENTS:
        del events[:len(events) - MAX_INLINE_EVENTS]
    return event


def save_flow(path, flow, action=None, detail=None, by=None):
    migrate(flow)
    flow["seq"] = int(flow.get("seq", 0)) + 1
    flow.pop("digest", None)
    flow["digest"] = compute_digest(flow)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(flow, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    if action:
        record = {"seq": flow["seq"], "ts": now_iso(), "actor": by or actor({}), "action": action}
        if detail:
            record["detail"] = detail
        try:
            with open(path.parent / "events.jsonl", "a", encoding="utf-8") as fh:
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError:
            pass


def parse_opts(args, flags=()):
    """Parse --key value pairs. Bare flags listed in `flags` are stored as __<name>.

    A missing value is only fatal for the last argument; `--key --other valid` is
    rejected so a typo never silently swallows the next option.
    """
    opts = {}
    i = 0
    while i < len(args):
        arg = args[i]
        if not arg.startswith("--"):
            fail(f"Unknown argument: {arg}")
        name = arg[2:]
        if name in flags:
            if i + 1 < len(args) and args[i + 1].lower() in ("true", "false", "1", "0", "yes", "no"):
                opts[f"__{name}"] = args[i + 1].lower() in ("true", "1", "yes")
                i += 2
            else:
                opts[f"__{name}"] = True
                i += 1
            continue
        if i + 1 >= len(args) or args[i + 1].startswith("--"):
            fail(f"Argument {arg} is missing a value")
        opts[name] = args[i + 1]
        i += 2
    return opts


def require(opts, key):
    value = opts.get(key, "").strip()
    if not value:
        fail(f"Missing --{key}")
    return value


def bin_cmd():
    """The exact command line that runs this controller, for `next` hints."""
    script_dir = os.environ.get("LEO_SCRIPT_DIR")
    if script_dir:
        return "bash " + os.path.join(script_dir, "flow.sh")
    return "bash flow.sh"


def actor(opts):
    return opts.get("by", "").strip() or os.environ.get("USER") or "flow.sh"


def require_open(flow, action):
    """A verified run is closed: only a new run may reshape it."""
    if flow.get("mission") == "verified":
        fail(f"mission is verified; the run is closed, so {action} is refused. Reopen the "
             f"round to continue: {bin_cmd()} reopen --unit <U-ID> --reason \"<why>\" --force true")


def session_hint(flow):
    """` --session <id>` when a lease is live, so a printed hint runs as printed."""
    lease = flow.get("lease") or {}
    holder = lease.get("session") if lease else ""
    return f" --session {holder}" if holder else ""


def caller_session(opts):
    return opts.get("session", "").strip() or os.environ.get("LEO_SESSION_ID", "").strip()


def require_lease(flow, opts, action):
    """When a live lease exists, only its holder may change the run."""
    lease = flow.get("lease") or {}
    if not lease:
        return
    if (parse_ts(lease.get("expires_at")) or 0) <= now_dt().timestamp():
        return
    session = caller_session(opts)
    if session and session == lease.get("session"):
        return
    fail(f"lease held by {lease.get('session')} until {lease.get('expires_at')}; {action} "
         f"is refused. Pass --session {lease.get('session')} (or set LEO_SESSION_ID) to act as "
         f"the holder, or wait for the lease to expire.")


def find_unit(flow, unit_id):
    for unit in flow.get("units", []):
        if unit.get("id") == unit_id:
            return unit
    fail(f"unit {unit_id} does not exist. Existing: "
         f"{', '.join(u.get('id', '') for u in flow.get('units', [])) or 'none'}")


def split_globs(raw):
    globs = [g.strip() for g in raw.split(",") if g.strip()]
    if not globs:
        fail("--files requires at least one glob")
    broad = [g for g in globs if g in BROAD_GLOBS]
    if broad:
        fail(f"glob {broad[0]!r} is too broad; name the files or a directory prefix")
    return globs


def next_id(items, prefix):
    highest = 0
    for item in items:
        ident = str(item.get("id", ""))
        if ident.startswith(prefix + "-"):
            try:
                highest = max(highest, int(ident.split("-", 1)[1]))
            except ValueError:
                pass
    return f"{prefix}-{highest + 1:03d}"


def last_block_event(flow, unit=None):
    for ev in reversed(flow.get("events", [])):
        if ev.get("to") != "blocked":
            continue
        if unit is None or ev.get("unit") == unit:
            return ev
    return None


def block_detail(flow, unit=None):
    ev = last_block_event(flow, unit)
    if ev:
        return f" (by {ev.get('by') or 'unknown'} @ {ev.get('ts', '')})"
    return ""


def compute_next(flow):
    mission = flow.get("mission", "planning")
    units = flow.get("units", [])
    claim = flow.get("claim")

    if mission == "blocked":
        return f"Human decision required: mission is blocked{block_detail(flow)}", "human", "-"
    blocked_units = [u for u in units if u.get("lane") == "blocked"]
    if blocked_units:
        unit = blocked_units[0]
        return f"Human decision required: {unit['id']} is blocked{block_detail(flow, unit['id'])}", "human", unit["id"]
    if mission == "planning":
        return "N1 Phase A: write init.md", "n1", "-"
    if mission == "gate":
        return "N2 hard gate: waiting for user confirmed", "n2", "-"
    stuck = [u for u in units if u.get("lane") == "changes_requested" and u.get("failures", 0) >= 3]
    if stuck:
        unit = stuck[0]
        return f"Human decision required: {unit['id']} failed {unit.get('failures', 0)} times in a row", "human", unit["id"]
    if mission == "executing":
        if claim is not None:
            unit = claim.get("unit", "-")
            return f"Executing: {unit} (claim held)", "execute", unit
        pending = [u for u in units if u.get("lane") == "pending"]
        if pending:
            return f"claim and execute {pending[0]['id']}", "claim", pending[0]["id"]
        reviewing = [u for u in units if u.get("lane") == "for_review"]
        if reviewing:
            return f"Review {reviewing[0]['id']}", "review", reviewing[0]["id"]
        if units and all(u.get("lane") in ("approved", "merged", "verified") for u in units):
            return "All units reviewed or merged; transition --to reviewing", "n5", "-"
        return "N5 Round Review", "round_review", "-"

    # mission is reviewing or verified
    reviewing = [u for u in units if u.get("lane") == "for_review"]
    if reviewing:
        return f"Review {reviewing[0]['id']}", "review", reviewing[0]["id"]
    approved = [u for u in units if u.get("lane") == "approved"]
    if approved:
        return f"Merge {approved[0]['id']} — push the run branch, then grant merge if needed", "merge", approved[0]["id"]
    merged = [u for u in units if u.get("lane") == "merged"]
    if merged:
        return f"Verify {merged[0]['id']}", "verify", merged[0]["id"]
    pending = [u for u in units if u.get("lane") == "pending"]
    if pending:
        return f"Unit {pending[0]['id']} is still pending; reopen the round before merging", "blocked_pending", pending[0]["id"]
    if claim is not None:
        unit = claim.get("unit", "-")
        return f"Executing: {unit} (claim held)", "execute", unit
    all_verified = bool(units) and all(u.get("lane") == "verified" for u in units)
    if all_verified and mission != "verified":
        return "Enter N6 integration verification", "n6", "-"
    if all_verified and mission == "verified":
        return "All done (mission=verified)", "done", "-"
    return "N5 Round Review", "round_review", "-"


# ---------------------------------------------------------------- authority

def authority_path(path):
    return path.parent / "authority.json"


def load_authority(path):
    target = authority_path(path)
    empty = {"version": 1, "grants": []}
    if not target.is_file():
        return empty
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return empty
    if not isinstance(payload, dict) or not isinstance(payload.get("grants"), list):
        return empty
    return payload


def save_authority(path, auth):
    target = authority_path(path)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(auth, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, target)


def grant_state(grant):
    if grant.get("status") == "revoked":
        return "revoked"
    expires = parse_ts(grant.get("expires_at"))
    if grant.get("status") == "active" and expires and expires < now_dt().timestamp():
        return "expired"
    if grant.get("status") == "active" and grant.get("one_time") and grant.get("used_at"):
        return "used"
    return grant.get("status", "pending")


# ---------------------------------------------------------------- commands

def cmd_init(args):
    opts = parse_opts(args)
    run = require(opts, "run")
    if "/" in run or run in (".", ".."):
        fail("run name must not contain / or be . / ..")
    base = base_dir()
    run_dir = base / run
    flow_path = run_dir / "flow.json"
    if flow_path.exists():
        fail(f"{flow_path} already exists, refusing to overwrite (delete it manually first to start over)")
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "snapshots").mkdir(exist_ok=True)
    (run_dir / "prompts").mkdir(exist_ok=True)
    (run_dir / "verdicts").mkdir(exist_ok=True)
    flow = {
        "schema": SCHEMA,
        "run": run,
        "seq": 0,
        "round": 1,
        "mission": "planning",
        "science_gate": {"researcher": False, "auditor": False},
        "branch": f"feat/{run}",
        "units": [],
        "claim": None,
        "scope_grants": [],
        "scope_requests": [],
        "lease": None,
        "counters": {"consecutive_same_error": 0},
        "events": [],
    }
    save_flow(flow_path, flow, action="init", detail={"run": run}, by=actor(opts))
    print(f"Initialized run {run}: {flow_path}")
    return 0


def cmd_next(args):
    parse_opts(args)
    _, flow = load_flow()
    text, action, unit = compute_next(flow)
    print(f"Suggested action: {text}")
    print(f"KEY action={action} unit={unit} mission={flow.get('mission', '?')}")
    return 0


def cmd_transition(args):
    opts = parse_opts(args)
    target = require(opts, "to")
    unit_id = opts.get("unit", "").strip()
    by = actor(opts)
    path, flow = load_flow()
    require_lease(flow, opts, "a transition")

    if unit_id:
        if flow.get("mission") == "verified":
            fail("mission is verified; the run is closed. Reopen the round first: "
                 f"{bin_cmd()} reopen --unit <U-ID> --reason \"<why>\" --force true")
        if target not in UNIT_STATES:
            fail(f"Unknown unit state: {target}. Valid states: {', '.join(UNIT_STATES)}")
        unit = find_unit(flow, unit_id)
        current = unit.get("lane", "pending")
        allowed = UNIT_TRANSITIONS.get(current, set())
        if target not in allowed:
            fail(f"Illegal unit transition: {current} → {target}. Allowed targets: "
                 f"{', '.join(sorted(allowed)) or 'none'}")
        if current == "pending" and target == "in_progress" and not unit.get("owner"):
            fail(f"Precondition not met: {unit_id} has no owner, cannot enter in_progress")
        if current == "changes_requested" and target == "in_progress" and unit.get("failures", 0) >= 3:
            fail(f"Precondition not met: {unit_id} failures={unit.get('failures', 0)} >= 3, human decision required")
        unit["lane"] = target
        if target == "changes_requested":
            unit["failures"] = unit.get("failures", 0) + 1
        if target == "for_review" and (flow.get("claim") or {}).get("unit") == unit_id:
            flow["claim"] = None
        append_event(flow, {"type": "transition", "unit": unit_id, "to": target, "by": by})
        save_flow(path, flow, action="transition",
                  detail={"unit": unit_id, "from": current, "to": target}, by=by)
        print(f"{unit_id}: {current} → {target} (by {by})")
        return 0

    if target not in MISSION_STATES:
        fail(f"Unknown mission state: {target}. Valid states: {', '.join(MISSION_STATES)}")
    current = flow.get("mission", "planning")
    allowed = MISSION_TRANSITIONS.get(current, set())
    if target not in allowed:
        fail(f"Illegal mission transition: {current} → {target}. Allowed targets: "
             f"{', '.join(sorted(allowed)) or 'none'}")
    flow["mission"] = target
    append_event(flow, {"type": "transition", "to": target, "by": by})
    save_flow(path, flow, action="transition", detail={"from": current, "to": target}, by=by)
    print(f"mission: {current} → {target} (by {by})")
    return 0


def covered_by(glob, owned):
    """Whether glob is covered by an owned_files entry (conservative check)."""
    if glob == owned:
        return True
    if owned.endswith("/**"):
        prefix = owned[:-3]
        return glob == prefix or glob.startswith(prefix + "/")
    return False


def cmd_claim(args):
    opts = parse_opts(args)
    unit_id = require(opts, "unit")
    files_raw = opts.get("files", "").strip()
    by = actor(opts)
    path, flow = load_flow()
    require_open(flow, "claiming a unit")
    require_lease(flow, opts, "claiming a unit")
    if flow.get("claim") is not None:
        held = flow["claim"].get("unit", "?")
        fail(f"claim already held ({held}); clear it first: {bin_cmd()} release")
    unit = find_unit(flow, unit_id)
    lane = unit.get("lane", "pending")
    if lane not in CLAIMABLE_LANES:
        fail(f"{unit_id} current lane={lane}, cannot claim (claimable: {', '.join(sorted(CLAIMABLE_LANES))})")
    owned = unit.get("owned_files") or []
    if not owned:
        fail(f"{unit_id} has no owned_files, cannot claim")
    if files_raw:
        globs = split_globs(files_raw)
        widened = [g for g in globs if not any(covered_by(g, o) for o in owned)]
        if widened:
            fail(f"claim scope exceeds {unit_id} owned_files: {', '.join(widened)};"
                 f"allowed: {', '.join(owned)}")
    else:
        globs = list(owned)
    flow["claim"] = {"unit": unit_id, "files": globs, "by": by, "ts": now_iso()}
    append_event(flow, {"type": "claim", "unit": unit_id, "files": globs, "by": by})
    save_flow(path, flow, action="claim", detail={"unit": unit_id, "files": globs}, by=by)
    print(f"Claimed {unit_id} (files: {', '.join(globs)})")
    return 0


def cmd_release(args):
    opts = parse_opts(args)
    path, flow = load_flow()
    require_lease(flow, opts, "releasing a claim")
    claim = flow.get("claim")
    if claim is None:
        print("No claim currently held; nothing to release")
        return 0
    flow["claim"] = None
    save_flow(path, flow, action="release", detail={"unit": claim.get("unit")}, by=actor(opts))
    print(f"Released {claim.get('unit', '?')}")
    return 0


def cmd_status(args):
    parse_opts(args)
    path, flow = load_flow()
    units = flow.get("units", [])
    claim = flow.get("claim")
    gate = flow.get("science_gate", {})
    lease = flow.get("lease") or {}
    print(f"Run: {flow.get('run', '?')}")
    print(f"Mission: {flow.get('mission', '?')}")
    print(f"Round: {flow.get('round', '?')}")
    print(f"Branch: {flow.get('branch', '?')}")
    digest_note = "" if flow.get("digest") else "  (v1, not yet migrated — any flow.sh write upgrades it)"
    print(f"Schema: {flow.get('schema', '?')}  seq={flow.get('seq', '?')}{digest_note}")
    print(f"Science gate: researcher={str(bool(gate.get('researcher'))).lower()} "
          f"auditor={str(bool(gate.get('auditor'))).lower()}")
    print("Units:")
    if not units:
        print("  (none)")
    for unit in units:
        line = (f"  {unit.get('id', '?'):<8} {unit.get('lane', '?'):<18} "
                f"owner={unit.get('owner') or '-'}")
        files = unit.get("owned_files") or []
        if files:
            line += f"  files={','.join(files)}"
        if claim and claim.get("unit") == unit.get("id"):
            line += "  [claim]"
        print(line)
    if claim:
        print(f"Claim: {claim.get('unit', '?')} (by {claim.get('by', '?')})")
    else:
        print("Claim: none")
    grants = load_authority(path).get("grants", [])
    active = [g for g in grants if grant_state(g) in ("active", "pending")]
    if active:
        print("Grants:")
        for grant in active:
            print(f"  {grant.get('id')} {grant.get('scope'):<10} {grant.get('remote')}:{grant.get('branch')}"
                  f"  status={grant_state(grant)}"
                  + (f"  expires={grant.get('expires_at')}" if grant.get("expires_at") else ""))
    else:
        print("Grants: none")
    if lease:
        state = "expired" if (parse_ts(lease.get("expires_at")) or 0) < now_dt().timestamp() else "active"
        print(f"Lease: {lease.get('session', '?')} ({state})")
    waiting = path.parent / "WAITING.json"
    if waiting.is_file():
        print(f"Waiting: {waiting} (a human decision is pending)")
    blockers = []
    if flow.get("mission") == "blocked":
        blockers.append("mission is blocked")
    for unit in units:
        if unit.get("lane") == "blocked":
            blockers.append(f"{unit.get('id')} is blocked")
        elif unit.get("lane") == "changes_requested" and unit.get("failures", 0) >= 3:
            blockers.append(f"{unit.get('id')} failed {unit.get('failures')} times in a row")
    print("Blockers: " + ("; ".join(blockers) if blockers else "none"))
    print(f"Next: {compute_next(flow)[0]}")
    return 0


def cmd_checkpoint(args):
    opts = parse_opts(args)
    note = opts.get("note", "")
    path, flow = load_flow()
    require_lease(flow, opts, "writing a checkpoint")
    snap_dir = path.parent / "snapshots"
    snap_dir.mkdir(parents=True, exist_ok=True)
    ts = now_dt()
    snap = snap_dir / f"{ts.strftime('%Y%m%dT%H%M%S%fZ')}.json"
    payload = {"ts": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "note": note, "flow": flow}
    snap.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Checkpoint written {snap}")
    return 0


def cmd_add_unit(args):
    opts = parse_opts(args)
    unit_id = require(opts, "id")
    owner = require(opts, "owner")
    globs = split_globs(require(opts, "files"))
    by = actor(opts)
    path, flow = load_flow()
    units = flow.setdefault("units", [])
    require_open(flow, "adding a unit")
    require_lease(flow, opts, "adding a unit")
    if any(u.get("id") == unit_id for u in units):
        fail(f"unit {unit_id} already exists")
    units.append({
        "id": unit_id,
        "lane": "pending",
        "owner": owner,
        "owned_files": globs,
        "failures": 0,
    })
    append_event(flow, {"type": "add_unit", "unit": unit_id, "owner": owner, "files": globs, "by": by})
    save_flow(path, flow, action="add_unit",
              detail={"unit": unit_id, "owner": owner, "files": globs}, by=by)
    print(f"Added {unit_id} (owner: {owner}, files: {', '.join(globs)})")
    return 0


def cmd_reopen(args):
    opts = parse_opts(args)
    unit_id = require(opts, "unit")
    reason = require(opts, "reason")
    force = opts.get("force", "").strip().lower() in ("true", "yes", "1")
    by = actor(opts)
    path, flow = load_flow()
    require_lease(flow, opts, "reopening a unit")
    unit = find_unit(flow, unit_id)
    current = unit.get("lane", "pending")
    if flow.get("mission") == "verified":
        if not force:
            fail("mission is verified; reopening starts a new round on a closed run. "
                 "Add --force true and say why.")
        flow["mission"] = "executing"
        flow["round"] = int(flow.get("round") or 1) + 1
        append_event(flow, {"type": "reopen_round", "round": flow["round"],
                            "reason": reason, "by": by})
    if unit.get("failures", 0) >= 3 and not force:
        fail(f"{unit_id} failures={unit.get('failures', 0)} >= 3, human decision required;"
             f"after user confirmation add --force true and state the reason")
    unit["lane"] = "pending"
    if flow.get("claim") and flow["claim"].get("unit") == unit_id:
        flow["claim"] = None
    append_event(flow, {"type": "reopen", "unit": unit_id, "from": current, "reason": reason, "by": by})
    save_flow(path, flow, action="reopen",
              detail={"unit": unit_id, "from": current, "reason": reason}, by=by)
    print(f"{unit_id}: {current} → pending (reopen: {reason})")
    return 0


def cmd_recover(args):
    opts = parse_opts(args)
    by = actor(opts)
    path, flow = load_flow()
    require_lease(flow, opts, "recovering the run")
    changed = []
    claim = flow.get("claim")
    if claim is not None:
        changed.append(f"Released stale claim ({claim.get('unit', '?')})")
        flow["claim"] = None
    if flow.get("lease") and (parse_ts(flow["lease"].get("expires_at")) or 0) < now_dt().timestamp():
        changed.append(f"Cleared expired lease ({flow['lease'].get('session', '?')})")
        flow["lease"] = None
    if flow.get("mission") == "blocked":
        units = flow.get("units", [])
        resumed = "executing" if units else "planning"
        flow["mission"] = resumed
        changed.append(f"mission blocked → {resumed}")
    save_flow(path, flow, action="recover", detail={"changes": changed}, by=by)
    print("Recovery complete: " + ("; ".join(changed) if changed else "no changes"))
    return 0


def cmd_set(args):
    opts = parse_opts(args)
    path, flow = load_flow()
    require_open(flow, "changing run settings")
    require_lease(flow, opts, "changing run settings")
    changed = []
    gate = flow.setdefault("science_gate", {"researcher": False, "auditor": False})
    for key, flag in (("researcher", "science-gate-researcher"), ("auditor", "science-gate-auditor")):
        raw = opts.get(flag, "").strip().lower()
        if not raw:
            continue
        if raw not in ("true", "false"):
            fail(f"--{flag} only accepts true / false")
        gate[key] = raw == "true"
        changed.append(f"science_gate.{key}={raw}")
    branch = opts.get("branch", "").strip()
    if branch:
        if flow.get("mission") in ("blocked", "verified"):
            lease = flow.get("lease") or {}
            holder = lease.get("session") if lease else ""
            who = f" --session {holder}" if holder else ""
            fail(f"mission is {flow.get('mission')}; the run's branch cannot be changed now. "
                 f"Resume the run first: {bin_cmd()} recover{who}   (or reopen the round)")
        flow["branch"] = branch
        changed.append(f"branch={branch}")
    round_raw = opts.get("round", "").strip()
    if round_raw:
        try:
            round_no = int(round_raw)
        except ValueError:
            fail("--round only accepts an integer")
        if round_no < 1:
            fail("--round must be >= 1")
        flow["round"] = round_no
        changed.append(f"round={round_no}")
    if not changed:
        fail("No fields to set")
    save_flow(path, flow, action="set", detail={"changes": changed}, by=actor(opts))
    print("Set: " + "; ".join(changed))
    return 0


# ---------------------------------------------------------------- unit verbs

def cmd_unit(args):
    if not args:
        fail("usage: flow.sh unit <set-files|split|move-file> ...")
    verb, rest = args[0], args[1:]
    if verb == "set-files":
        return unit_set_files(rest)
    if verb == "split":
        return unit_split(rest)
    if verb == "move-file":
        return unit_move_file(rest)
    fail(f"Unknown unit verb: {verb}. Available: set-files, split, move-file")


def unit_set_files(args):
    opts = parse_opts(args)
    unit_id = require(opts, "unit")
    globs = split_globs(require(opts, "files"))
    by = actor(opts)
    path, flow = load_flow()
    unit = find_unit(flow, unit_id)
    previous = unit.get("owned_files") or []
    require_open(flow, "changing a unit's files")
    require_lease(flow, opts, "changing a unit's files")
    unit["owned_files"] = globs
    append_event(flow, {"type": "unit_set_files", "unit": unit_id,
                        "from": previous, "to": globs, "by": by})
    save_flow(path, flow, action="unit.set_files",
              detail={"unit": unit_id, "from": previous, "to": globs}, by=by)
    print(f"{unit_id} owned_files: {', '.join(globs)}")
    return 0


def unit_split(args):
    opts = parse_opts(args)
    unit_id = require(opts, "unit")
    into = require(opts, "into")
    globs = split_globs(require(opts, "files"))
    by = actor(opts)
    path, flow = load_flow()
    require_open(flow, "splitting a unit")
    require_lease(flow, opts, "splitting a unit")
    if into == unit_id:
        fail("--into must differ from --unit")
    if any(u.get("id") == into for u in flow.get("units", [])):
        fail(f"unit {into} already exists")
    unit = find_unit(flow, unit_id)
    owned = unit.get("owned_files") or []
    missing = [g for g in globs if g not in owned]
    if missing:
        fail(f"{', '.join(missing)} is not owned by {unit_id}; available: {', '.join(owned) or 'none'}")
    remaining = [g for g in owned if g not in globs]
    if not remaining:
        fail(f"{unit_id} would be left with no owned_files; a unit with an empty lane "
             f"cannot be claimed or executed. Keep at least one file on {unit_id}.")
    unit["owned_files"] = remaining
    flow.setdefault("units", []).append({
        "id": into,
        "lane": "pending",
        "owner": unit.get("owner"),
        "owned_files": globs,
        "failures": 0,
    })
    append_event(flow, {"type": "unit_split", "from": unit_id, "into": into, "files": globs, "by": by})
    save_flow(path, flow, action="unit.split",
              detail={"from": unit_id, "into": into, "files": globs}, by=by)
    print(f"Split {unit_id} → {into}: {', '.join(globs)}")
    return 0


def unit_move_file(args):
    opts = parse_opts(args)
    source = require(opts, "from")
    target = require(opts, "to")
    glob = require(opts, "file")
    by = actor(opts)
    path, flow = load_flow()
    src = find_unit(flow, source)
    require_open(flow, "moving a file between units")
    require_lease(flow, opts, "moving a file between units")
    dst = find_unit(flow, target)
    if glob not in (src.get("owned_files") or []):
        fail(f"{glob} is not owned by {source}; available: {', '.join(src.get('owned_files') or []) or 'none'}")
    remaining = [g for g in src["owned_files"] if g != glob]
    if not remaining:
        fail(f"{source} would be left with no owned_files and could never be claimed again. "
             f"Keep at least one file on it, or fold the unit into {target} instead.")
    src["owned_files"] = remaining
    dst.setdefault("owned_files", []).append(glob)
    append_event(flow, {"type": "unit_move_file", "from": source, "to": target, "file": glob, "by": by})
    save_flow(path, flow, action="unit.move_file",
              detail={"from": source, "to": target, "file": glob}, by=by)
    print(f"Moved {glob}: {source} → {target}")
    return 0


# ---------------------------------------------------------------- scope verbs

def cmd_scope(args):
    if not args:
        fail("usage: flow.sh scope <request|grant|revoke|list> ...")
    verb, rest = args[0], args[1:]
    if verb == "request":
        return scope_request(rest)
    if verb == "grant":
        return scope_grant(rest)
    if verb == "revoke":
        return scope_revoke(rest)
    if verb == "list":
        return scope_list(rest)
    fail(f"Unknown scope verb: {verb}. Available: request, grant, revoke, list")


def scope_request(args):
    opts = parse_opts(args)
    unit_id = require(opts, "unit")
    file_path = require(opts, "file")
    reason = require(opts, "reason")
    by = actor(opts)
    path, flow = load_flow()
    find_unit(flow, unit_id)
    request = {
        "id": next_id(flow.setdefault("scope_requests", []), "S"),
        "unit": unit_id,
        "files": [file_path],
        "reason": reason,
        "status": "pending",
        "requested_by": by,
        "ts": now_iso(),
    }
    flow["scope_requests"].append(request)
    save_flow(path, flow, action="scope.request",
              detail={"id": request["id"], "unit": unit_id, "file": file_path}, by=by)
    print(f"Requested {request['id']}: {unit_id} may write {file_path}")
    print(f"Ask the user to confirm, then: {bin_cmd()} scope grant --id {request['id']}")
    return 0


def scope_grant(args):
    opts = parse_opts(args)
    _, _flow = load_flow()
    require_lease(_flow, opts, "granting write scope")
    request_id = require(opts, "id")
    by = actor(opts)
    path, flow = load_flow()
    request = next((r for r in flow.get("scope_requests", []) if r.get("id") == request_id), None)
    if request is None:
        fail(f"scope request {request_id} does not exist")
    if request.get("status") != "pending":
        fail(f"scope request {request_id} is already {request.get('status')}")
    request["status"] = "granted"
    grant = {
        "id": request_id,
        "unit": request.get("unit"),
        "files": request.get("files") or [],
        "reason": request.get("reason"),
        "granted_by": by,
        "ts": now_iso(),
        "revoked": False,
    }
    flow.setdefault("scope_grants", []).append(grant)
    save_flow(path, flow, action="scope.grant",
              detail={"id": request_id, "unit": grant["unit"], "files": grant["files"]}, by=by)
    print(f"Granted {request_id}: {grant['unit']} may write {', '.join(grant['files'])}")
    return 0


def scope_revoke(args):
    opts = parse_opts(args)
    _, _flow = load_flow()
    require_lease(_flow, opts, "revoking write scope")
    grant_id = require(opts, "id")
    by = actor(opts)
    path, flow = load_flow()
    grant = next((g for g in flow.get("scope_grants", []) if g.get("id") == grant_id), None)
    if grant is None:
        fail(f"scope grant {grant_id} does not exist")
    grant["revoked"] = True
    save_flow(path, flow, action="scope.revoke", detail={"id": grant_id}, by=by)
    print(f"Revoked {grant_id}")
    return 0


def scope_list(args):
    parse_opts(args)
    _, flow = load_flow()
    grants = flow.get("scope_grants", [])
    requests = flow.get("scope_requests", [])
    if not grants and not requests:
        print("No scope grants or requests")
        return 0
    for request in requests:
        print(f"  request {request.get('id'):<6} {request.get('status', '?'):<8} "
              f"{request.get('unit', '?')}  {', '.join(request.get('files') or [])}")
    for grant in grants:
        state = "revoked" if grant.get("revoked") else "active"
        print(f"  grant   {grant.get('id'):<6} {state:<8} "
              f"{grant.get('unit', '?')}  {', '.join(grant.get('files') or [])}")
    return 0


# ---------------------------------------------------------------- grants

def cmd_grant(args):
    if not args:
        fail("usage: flow.sh grant <request|approve|revoke|list> ...")
    verb, rest = args[0], args[1:]
    if verb == "request":
        return cmd_grant_request(rest)
    if verb == "approve":
        return cmd_grant_approve(rest)
    if verb == "revoke":
        return cmd_grant_revoke(rest)
    if verb == "list":
        return cmd_grant_list(rest)
    fail(f"Unknown grant verb: {verb}. Available: request, approve, revoke, list")


def cmd_grant_request(args):
    opts = parse_opts(args)
    scope = require(opts, "scope")
    if scope not in GRANT_SCOPES:
        fail(f"--scope must be one of: {', '.join(sorted(GRANT_SCOPES))}")
    branch = require(opts, "branch")
    remote = opts.get("remote", "").strip() or "origin"
    by = actor(opts)
    path, _ = load_flow()
    auth = load_authority(path)
    existing = [g for g in auth["grants"]
                if grant_state(g) in ("pending", "active")
                and g.get("scope") == scope
                and g.get("branch") == branch
                and (g.get("remote") or "origin") == remote]
    if existing:
        fail(f"a grant for {scope} on {remote}:{branch} already exists ({existing[0]['id']}), "
             f"status={grant_state(existing[0])}")
    grant = {
        "id": next_id(auth["grants"], "G"),
        "scope": scope,
        "remote": remote,
        "branch": branch,
        "status": "pending",
        "requested_by": by,
        "requested_at": now_iso(),
        "granted_by": None,
        "granted_at": None,
        "expires_at": None,
        "one_time": True,
        "evidence": None,
        "used_at": None,
    }
    auth["grants"].append(grant)
    save_authority(path, auth)
    print(f"Requested {grant['id']}: {scope} on {remote}:{branch}")
    print(f"Ask the user to confirm, then: {bin_cmd()} grant approve --id {grant['id']} "
          f'--evidence "<the user\'s words>"')
    return 0


def cmd_grant_approve(args):
    opts = parse_opts(args)
    grant_id = require(opts, "id")
    evidence = require(opts, "evidence")
    ttl_raw = opts.get("ttl-minutes", "").strip() or str(policy_value("grant.ttl_minutes", 15))
    by = actor(opts)
    path, flow = load_flow()
    require_lease(flow, opts, "approving a grant")
    auth = load_authority(path)
    grant = next((g for g in auth["grants"] if g.get("id") == grant_id), None)
    if grant is None:
        fail(f"grant {grant_id} does not exist; list them: {bin_cmd()} grant list")
    if grant_state(grant) not in ("pending",):
        fail(f"grant {grant_id} is {grant_state(grant)}, cannot approve")
    try:
        ttl = int(ttl_raw) if ttl_raw else 15
    except ValueError:
        fail("--ttl-minutes only accepts an integer")
    if ttl < 1 or ttl > 1440:
        fail("--ttl-minutes must be between 1 and 1440")
    grant["status"] = "active"
    grant["granted_by"] = by
    grant["granted_at"] = now_iso()
    grant["expires_at"] = iso_in(ttl)
    grant["evidence"] = evidence
    save_authority(path, auth)
    detail = {"id": grant_id, "scope": grant.get("scope"), "branch": grant.get("branch"),
              "evidence": evidence, "expires_at": grant["expires_at"]}
    try:
        with open(path.parent / "events.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": now_iso(), "actor": by, "action": "grant.approve",
                                 "detail": detail}, ensure_ascii=False) + "\n")
    except OSError:
        pass
    print(f"Approved {grant_id}: {grant.get('scope')} on {grant.get('remote')}:{grant.get('branch')} "
          f"until {grant['expires_at']} (one-time)")
    print(f"Evidence recorded: {evidence}")
    return 0


def cmd_grant_revoke(args):
    opts = parse_opts(args)
    grant_id = require(opts, "id")
    by = actor(opts)
    path, flow = load_flow()
    require_lease(flow, opts, "revoking a grant")
    auth = load_authority(path)
    grant = next((g for g in auth["grants"] if g.get("id") == grant_id), None)
    if grant is None:
        fail(f"grant {grant_id} does not exist")
    grant["status"] = "revoked"
    grant["revoked_by"] = by
    grant["revoked_at"] = now_iso()
    save_authority(path, auth)
    print(f"Revoked {grant_id}")
    return 0


def cmd_grant_list(args):
    parse_opts(args)
    path, _ = load_flow()
    grants = load_authority(path).get("grants", [])
    if not grants:
        print("No grants")
        return 0
    for grant in grants:
        line = (f"  {grant.get('id'):<6} {grant.get('scope', '?'):<11} "
                f"{(grant.get('remote') or 'origin')}:{grant.get('branch', '?'):<20} "
                f"{grant_state(grant)}")
        if grant.get("expires_at"):
            line += f"  expires={grant['expires_at']}"
        if grant.get("evidence"):
            line += f"  evidence={grant['evidence']!r}"
        print(line)
    return 0


# ---------------------------------------------------------------- await / lease

def cmd_await(args):
    opts = parse_opts(args)
    unit_id = require(opts, "unit")
    until = opts.get("until", "").strip() or "for_review"
    if until not in UNIT_STATES:
        fail(f"--until must be one of: {', '.join(UNIT_STATES)}")
    try:
        timeout = int(opts.get("timeout", "100"))
    except ValueError:
        fail("--timeout only accepts an integer")
    timeout = max(1, min(timeout, policy_value("limits.await_max_seconds", 110)))
    path, flow = load_flow(lock=False)   # waiting must not hold the write lock
    deadline = time.time() + timeout
    last = None
    while True:
        try:
            flow = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            fail(f"Cannot read {path}: {exc}")
        unit = find_unit(flow, unit_id)
        lane = unit.get("lane", "pending")
        if lane != last:
            print(f"{unit_id}: {lane}")
            last = lane
        if lane == until:
            print(f"Reached {until} after {int(timeout - (deadline - time.time()))}s")
            return 0
        if lane in ("blocked",) or (lane == "changes_requested" and unit.get("failures", 0) >= 3):
            print(f"Stopped: {unit_id} is {lane} and needs a human decision", file=sys.stderr)
            return 2
        if time.time() >= deadline:
            print(f"Timeout after {timeout}s: {unit_id} is {lane}, not {until}", file=sys.stderr)
            print("Do not sleep-poll. End the turn: the SubagentStop hook wakes you when the "
                  "teammate reports back.", file=sys.stderr)
            return 2
        time.sleep(1)


def cmd_lease(args):
    if not args:
        fail("usage: flow.sh lease <acquire|renew|release|list> [--session <id>]")
    verb, rest = args[0], args[1:]
    opts = parse_opts(rest, flags=("force",))
    if verb == "list":
        _, flow = load_flow()
        current = flow.get("lease") or {}
        if not current:
            print("No lease held")
            return 0
        live = (parse_ts(current.get("expires_at")) or 0) > now_dt().timestamp()
        print(f"  {current.get('session')}  {'active' if live else 'expired'}  until {current.get('expires_at')}")
        return 0
    session = opts.get("session", "").strip() or os.environ.get("LEO_SESSION_ID", "").strip()
    if not session:
        fail("--session <id> is required (or set LEO_SESSION_ID); without it a lease cannot be enforced")
    try:
        ttl = int(opts.get("ttl-minutes", "") or policy_value("limits.lease_ttl_minutes", 30))
    except ValueError:
        fail("--ttl-minutes only accepts an integer")
    path, flow = load_flow()
    current = flow.get("lease") or {}
    live = bool(current) and (parse_ts(current.get("expires_at")) or 0) > now_dt().timestamp()
    held_by_other = live and current.get("session") != session

    if verb in ("acquire", "renew"):
        if held_by_other and not opts.get("__force"):
            fail(f"lease held by {current.get('session')} until {current.get('expires_at')}; "
                 f"another session is driving this run. Use --force true only after confirming it is dead.")
        flow["lease"] = {"session": session, "ts": now_iso(), "expires_at": iso_in(ttl)}
        save_flow(path, flow, action=f"lease.{verb}", detail={"session": session}, by=session)
        label = "acquired" if verb == "acquire" else "renewed"
        print(f"Lease {label} by {session} until {flow['lease']['expires_at']}")
        return 0
    if verb == "release":
        if live and current.get("session") != session:
            fail(f"lease is held by {current.get('session')}, not {session}")
        flow["lease"] = None
        save_flow(path, flow, action="lease.release", detail={"session": session}, by=session)
        print(f"Lease released by {session}")
        return 0
    fail(f"Unknown lease verb: {verb}. Available: acquire, renew, release")


# ---------------------------------------------------------------- verification

def policy_value(dotted, default):
    """Read a dotted key from the plugin's policy.json.

    Only the shipped file counts. A copy in the run directory would be writable
    by the agents it constrains, so a limit the user can edit is a limit anyone
    can edit.
    """
    script_dir = os.environ.get("LEO_SCRIPT_DIR")
    if not script_dir:
        return default
    try:
        data = json.loads((Path(script_dir) / "policy.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default
    node = data
    for part in dotted.split("."):
        node = node.get(part) if isinstance(node, dict) else None
    if isinstance(node, (int, float)):
        return int(node)
    return default


def _seq_ranges(nums):
    """[4,5,7] -> "4-5, 7" so one gap reads as one line."""
    out = []
    for n in sorted(nums):
        if out and n == out[-1][1] + 1:
            out[-1][1] = n
        else:
            out.append([n, n])
    return ", ".join(f"{a}-{b}" if a != b else str(a) for a, b in out)


def cmd_verify_state(args):
    """Check that flow.json and events.jsonl tell the same story.

    A missing event is not repair-able: re-stamping the digest would erase the
    only record that something is gone. It can only be acknowledged, and an
    acknowledgement is itself an event with a watermark, so a *later* loss is
    still reported.
    """
    opts = parse_opts(args, flags=("repair", "ack-loss"))
    path, flow = load_flow()
    problems = []
    expected = flow.get("digest")
    if not expected:
        problems.append("flow.json has no digest (schema v1 or hand-written file)")
    elif compute_digest(flow) != expected:
        problems.append("digest mismatch: flow.json was edited outside flow.sh")

    events_file = path.parent / "events.jsonl"
    seqs = set()
    ack_seqs = set()
    event_count = 0
    if events_file.is_file():
        try:
            for line in events_file.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line:
                    continue
                event_count += 1
                try:
                    event = json.loads(line)
                    seqs.add(int(event.get("seq", 0)))
                    if event.get("action") == "verify.ack_loss":
                        ack_seqs.update(int(n) for n in (event.get("detail") or {}).get("missing") or [])
                except (json.JSONDecodeError, ValueError, TypeError):
                    problems.append("events.jsonl contains an unreadable line")
        except OSError as exc:
            problems.append(f"cannot read events.jsonl: {exc}")
    current_seq = int(flow.get("seq", 0))
    missing = [n for n in range(1, current_seq + 1) if n not in seqs]
    # An acknowledgement counts only if the event log records it: a hand-written
    # state_loss_acks in flow.json is exactly the edit verify-state exists to catch.
    acked = [n for n in missing if n in ack_seqs]
    live = [n for n in missing if n not in ack_seqs]
    ahead = [n for n in seqs if n > current_seq]
    if ahead:
        problems.append(f"events.jsonl has seq {_seq_ranges(ahead)} beyond flow.json seq={current_seq}: "
                        "flow.json was rolled back")
    if live and seqs:
        problems.append(f"events.jsonl is missing seq {_seq_ranges(live)} "
                        f"({event_count} events present, flow.json seq={current_seq})")
    if current_seq and not seqs:
        problems.append("events.jsonl is empty: the run log was wiped")
    for unit in flow.get("units", []):
        for glob in unit.get("owned_files") or []:
            if glob in BROAD_GLOBS:
                problems.append(f"{unit.get('id')} owned_files contains the broad glob {glob!r}")

    log_problems = [p for p in problems if "events.jsonl" in p or "rolled back" in p.lower()]

    if opts.get("__ack-loss"):
        note = (opts.get("note") or "").strip()
        if not note:
            fail("--ack-loss needs --note: write down what was lost and how you know")
        if not live:
            print("Nothing to acknowledge: no event is missing beyond what is already on record.")
            return 0
        require_lease(flow, opts, "acknowledging a lost event log")
        flow.setdefault("state_loss_acks", []).append(
            {"ts": now_dt().strftime("%Y-%m-%dT%H:%M:%SZ"), "note": note,
             "missing": live, "by": actor(opts)})
        save_flow(path, flow, action="verify.ack_loss", detail={"missing": live}, by=actor(opts))
        print(f"Acknowledged: seq {_seq_ranges(live)} is lost and cannot be rebuilt. "
              "verify-state will report it as acknowledged, not as OK.")
        return 0

    if not problems:
        if acked:
            print(f"State OK with {len(acked)} acknowledged loss(es): seq {_seq_ranges(acked)} (on record)")
        else:
            print(f"State OK: schema={flow.get('schema')} seq={flow.get('seq')} digest={str(expected)[:19]}…")
        return 0
    print("State problems:")
    for problem in problems:
        print(f"- {problem}")
    if opts.get("__repair"):
        if log_problems:
            print("Refused: the event log does not match flow.json, so re-stamping the digest "
                  "would erase the only evidence of what is missing.")
            print(f"Nothing restores a lost event. The last checkpoint is under {path.parent / 'snapshots'}; "
                  "if the loss is understood, record it:")
            print(f"{bin_cmd()} verify-state --ack-loss{session_hint(flow)} "
                  f"--note \"<what was lost and why>\"")
            return 1
        flow.pop("digest", None)
        save_flow(path, flow, action="verify.repair", detail={"problems": problems}, by=actor(opts))
        print(f"Repaired: re-stamped the digest at seq={flow.get('seq')} (this does not restore a lost log)")
        return 0
    if live:
        print("Fix: the event log cannot be rebuilt. Check "
              f"{path.parent / 'snapshots'} for the last checkpoint; if the loss is understood and "
              "cannot be undone, record it:")
        print(f"  {bin_cmd()} verify-state --ack-loss{session_hint(flow)} "
              f"--note \"<what was lost and why>\"")
    else:
        print(f"Fix: {bin_cmd()} verify-state --repair   (re-stamps the digest; the event log keeps this finding)")
    return 1


COMMANDS = {
    "init": cmd_init,
    "next": cmd_next,
    "transition": cmd_transition,
    "add-unit": cmd_add_unit,
    "claim": cmd_claim,
    "release": cmd_release,
    "reopen": cmd_reopen,
    "recover": cmd_recover,
    "set": cmd_set,
    "status": cmd_status,
    "checkpoint": cmd_checkpoint,
    "unit": cmd_unit,
    "scope": cmd_scope,
    "grant": cmd_grant,
    "await": cmd_await,
    "lease": cmd_lease,
    "verify-state": cmd_verify_state,
}


def main(argv):
    if not argv:
        print(__doc__ if __doc__ else "Usage: flow.sh <command> [options]")
        return 1
    cmd = argv[0]
    if cmd not in COMMANDS:
        fail(f"Unknown subcommand: {cmd}. Available: {', '.join(COMMANDS)}")
    return COMMANDS[cmd](argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
PY
