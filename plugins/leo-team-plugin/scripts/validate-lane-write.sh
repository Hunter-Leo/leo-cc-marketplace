#!/usr/bin/env bash
# validate-lane-write.sh — leo-team-plugin hook guard (reads hook JSON from stdin).
# Modes: (none)=PreToolUse Write/Edit  --bash=PreToolUse Bash  --subagent-stop
#        --stop  --precompact
# Allows silently when no .team/<run>/flow.json exists. Base dir override: LEO_TEAM_DIR
#
# Design (v0.4.0):
#   Liveness guards fail-open, safety guards fail-closed. Every deny carries a `next:`
#   line so the caller never has to guess how to unblock itself. Stop blockers are
#   classified: agent-actionable ones block (with a budget), human-actionable ones
#   release the turn and leave a WAITING.json record.
set -uo pipefail

# The python program below occupies stdin, so keep the hook payload on fd 9.
exec 9<&0
LEO_SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export LEO_SCRIPT_DIR
if [ -t 0 ]; then
  LEO_HOOK_HAS_INPUT=0
else
  LEO_HOOK_HAS_INPUT=1
fi
export LEO_HOOK_HAS_INPUT

python3 - "$@" <<'PY'
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = 2

# ---------------------------------------------------------------- write scope

COMMON_ALLOWS = [
    "**/findings.md",          # every role: own section only
    "**/progress.md",          # every role: append only
]

# Exclusive artifacts, scoped to the role that owns them.
ROLE_ARTIFACTS = {
    "spec-explorer": ["**/inspect.md"],
    "spec-architect": ["**/architecture-review.md"],
    "spec-reviewer": [],
    "spec-executor": [],
    "spec-science-researcher": ["**/research.md", "**/fixtures/**"],
    "spec-science-auditor": ["**/science-audit.md"],
}

# Run-level shared areas. These are coordination artifacts, never product code.
RUN_SHARED = {
    "pm": [".dev/**", ".team/**"],
    "spec-explorer": [],
    "spec-architect": [],
    "spec-executor": [],
    "spec-reviewer": [".team/*/verdicts/*.json"],
    "spec-science-researcher": [],
    "spec-science-auditor": [".team/*/verdicts/*.json"],
}

ROLE_NAMES = ["spec-explorer", "spec-architect", "spec-executor", "spec-reviewer",
              "spec-science-auditor", "spec-science-researcher"]

DEFAULT_POLICY = {
    "version": 1,
    "branches": {
        "work": {"match": ["feat/*", "fix/*", "sancai/*", "chore/*", "docs/*", "test/*"],
                 "push": "auto", "merge": "auto", "force_push": "grant"},
        "integration": {"match": ["dev", "develop", "integration", "release/*"],
                        "push": "auto", "merge": "grant", "force_push": "grant"},
        "protected": {"match": ["main", "master", "prod/*", "production"],
                      "push": "grant", "merge": "grant", "force_push": "deny"},
    },
    "grant": {"ttl_minutes": 15, "one_time": True},
    "limits": {"max_concurrent_teammates": 4, "stop_block_budget": 3, "await_max_seconds": 110},
}


def normalize_role(name):
    """Map a claim holder to a canonical role. Unknown holders are the orchestrator."""
    raw = (name or "").strip().lower()
    if not raw:
        return "pm"
    if ":" in raw:
        raw = raw.rsplit(":", 1)[1]
    if raw in ROLE_ARTIFACTS:
        return raw
    short = raw[5:] if raw.startswith("spec-") else raw
    for role in ROLE_NAMES:
        if role[5:] == short:
            return role
    return "pm"


def role_patterns(actor):
    """Paths a role may always write, independent of any claim."""
    patterns = list(COMMON_ALLOWS) + list(RUN_SHARED.get(actor, []))
    if actor == "pm":
        for globs in ROLE_ARTIFACTS.values():
            patterns.extend(globs)
    else:
        patterns.extend(ROLE_ARTIFACTS.get(actor, []))
    return patterns


def active_scope_grants(flow, unit):
    grants = []
    for grant in flow.get("scope_grants") or []:
        if grant.get("revoked"):
            continue
        if unit is not None and grant.get("unit") != unit:
            continue
        grants.extend(grant.get("files") or [])
    return grants


def allowed_patterns(flow, actor):
    claim = flow.get("claim") or {}
    patterns = role_patterns(actor)
    patterns.extend(claim.get("files") or [])
    patterns.extend(active_scope_grants(flow, claim.get("unit")))
    return patterns


def write_next(rel, flow):
    unit = (flow.get("claim") or {}).get("unit")
    if unit:
        return (f'flow.sh scope request --unit {unit} --file "{rel}" --reason "<why>"'
                f'  then ask the user to run: flow.sh scope grant --id <S-id>')
    return 'flow.sh add-unit --id <U> --owner <role> --files "<glob>"'


# ---------------------------------------------------------------- output

def out(payload):
    print(json.dumps(payload, ensure_ascii=False))
    sys.exit(0)


def allow():
    sys.exit(0)


def allow_with(message):
    out({"systemMessage": message})


def deny(system_message, next_step=None):
    # Official schema requires hookEventName + permissionDecisionReason;
    # without them Claude Code ignores the decision and the tool call proceeds.
    msg = system_message if not next_step else f"{system_message}\nnext: {next_step}"
    out({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": msg,
        },
        "systemMessage": msg,
    })


def block(reason):
    out({"decision": "block", "reason": reason})


# ---------------------------------------------------------------- state

def now_ts():
    return datetime.now().timestamp()


def now_iso():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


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


def load():
    base = base_dir()
    path = find_flow(base)
    if path is None:
        return None, None, base
    try:
        return path, json.loads(path.read_text(encoding="utf-8")), base
    except (OSError, json.JSONDecodeError):
        return None, None, base


def read_input():
    if os.environ.get("LEO_HOOK_HAS_INPUT") != "1":
        return {}
    try:
        with os.fdopen(9, "r", encoding="utf-8") as handle:
            raw = handle.read()
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def is_active_stop(data):
    return bool(data.get("stop_hook_active"))


def compute_digest(flow):
    payload = {k: v for k, v in flow.items() if k != "digest"}
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return "sha256:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()


def state_warning(flow):
    """Tamper detection. Advisory only — a stale digest must never stop the work."""
    expected = flow.get("digest")
    if not expected:
        return None
    actual = compute_digest(flow)
    if actual != expected:
        return ("flow.json was edited outside flow.sh (digest mismatch); "
                "run: flow.sh verify-state --repair")
    return None


def append_event(path, action, detail):
    """Append-only run log. flow.json is written by flow.sh only; this file is
    append-only from both flow.sh and the hook, which is safe for small lines."""
    try:
        with open(path.parent / "events.jsonl", "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"ts": now_iso(), "actor": "hook", "action": action,
                                 **detail}, ensure_ascii=False) + "\n")
    except OSError:
        pass


# ---------------------------------------------------------------- paths

def norm_rel(file_path, base):
    raw = str(file_path).replace("\\", "/")
    if not os.path.isabs(raw):
        while raw.startswith("./"):
            raw = raw[2:]
        return os.path.normpath(raw).replace("\\", "/")
    path = Path(os.path.normpath(raw)).resolve()
    roots = [Path.cwd().resolve(), base.parent.resolve()]
    for root in roots:
        try:
            return str(path.relative_to(root)).replace("\\", "/")
        except ValueError:
            continue
    return raw


_GLOB_CACHE = {}


def glob_regex(pattern):
    if pattern in _GLOB_CACHE:
        return _GLOB_CACHE[pattern]
    parts = []
    i = 0
    while i < len(pattern):
        ch = pattern[i]
        if ch == "*":
            if i + 1 < len(pattern) and pattern[i + 1] == "*":
                i += 2
                if i < len(pattern) and pattern[i] == "/":
                    i += 1
                    parts.append("(?:.*/)?")
                else:
                    parts.append(".*")
                continue
            parts.append("[^/]*")
        elif ch == "?":
            parts.append("[^/]")
        else:
            parts.append(re.escape(ch))
        i += 1
    compiled = re.compile("^" + "".join(parts) + "$")
    _GLOB_CACHE[pattern] = compiled
    return compiled


def path_matches(rel, pattern):
    pattern = pattern.replace("\\", "/").lstrip("./")
    rel = rel.lstrip("./")
    return bool(glob_regex(pattern).match(rel))


def allowed_paths(rel, patterns):
    for pattern in patterns:
        if path_matches(rel, pattern):
            return True
    return False


# ---------------------------------------------------------------- write guard

def handle_write(data, base):
    tool_input = data.get("tool_input") or {}
    file_path = tool_input.get("file_path")
    if not file_path:
        allow()
    path, flow, _ = load()
    if flow is None:
        allow()
    claim = flow.get("claim")
    if not claim:
        allow()          # no active claim: nobody's lane can be violated
    rel = norm_rel(file_path, base)
    actor = normalize_role(claim.get("by"))
    patterns = allowed_patterns(flow, actor)
    if allowed_paths(rel, patterns):
        warning = state_warning(flow)
        if warning:
            allow_with(warning)
        allow()
    deny(f"Write to {rel} is outside the {actor} write scope "
         f"(claim: {claim.get('unit', '?')}).",
         write_next(rel, flow))


# ---------------------------------------------------------------- git policy

GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                  "--exec-path", "--config-env", "--super-prefix"}
RM_ROOT_RE = re.compile(r"\brm\s+(?:-[^\s]+\s+)*?/(?=\s|$|[;&|*])")
CHMOD_ROOT_RE = re.compile(r"\bchmod\s+(?:-[^\s]+\s+)*?777\s+/(?=\s|$|[;&|*])")
PUSH_VALUE_OPTS = {"--repo", "--receive-pack", "--exec"}


def git_invocations(command):
    """Yield (subcommand, args) from each shell segment (best-effort, not a sandbox)."""
    for segment in re.split(r"(?:\|\||&&|[;&|\n])", command):
        try:
            tokens = shlex.split(segment)
        except ValueError:
            continue
        i = 0
        while i < len(tokens):
            token = tokens[i]
            if token in ("sudo", "command", "env", "nohup", "time") or re.match(r"^[A-Za-z_]\w*=", token):
                i += 1
                continue
            break
        if i >= len(tokens) or os.path.basename(tokens[i]) != "git":
            continue
        j = i + 1
        while j < len(tokens) and tokens[j].startswith("-"):
            j += 2 if tokens[j] in GIT_VALUE_OPTS else 1
        if j < len(tokens):
            yield tokens[j], tokens[j + 1:]


def current_branch():
    for args in (["git", "symbolic-ref", "--short", "HEAD"],
                 ["git", "rev-parse", "--abbrev-ref", "HEAD"]):
        try:
            proc = subprocess.run(args, capture_output=True, text=True, timeout=3)
        except (OSError, subprocess.SubprocessError):
            continue
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    return ""


def deep_merge(dst, src):
    for key, value in src.items():
        if isinstance(value, dict) and isinstance(dst.get(key), dict):
            deep_merge(dst[key], value)
        else:
            dst[key] = value


def policy_load(script_dir, base):
    policy = json.loads(json.dumps(DEFAULT_POLICY))
    candidates = []
    if script_dir:
        candidates.append(Path(script_dir) / "policy.json")
    candidates.append(base / "policy.json")
    for candidate in candidates:
        if candidate.is_file():
            try:
                deep_merge(policy, json.loads(candidate.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                pass
    return policy


def branch_tier(branch, policy):
    for tier in ("protected", "integration", "work"):
        spec = policy["branches"].get(tier) or {}
        for pattern in spec.get("match", []):
            if glob_regex(pattern).match(branch):
                return tier
    return "work"


def parse_push(args):
    remote = None
    refspec = None
    force = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-f", "--force", "--force-with-lease", "--force-if-includes", "--delete"):
            force = True
            if arg == "--delete":
                force = True
        elif arg.startswith("--force-with-lease=") or arg.startswith("--force="):
            force = True
        elif arg in PUSH_VALUE_OPTS:
            i += 2
            continue
        elif arg.startswith("-"):
            pass
        elif remote is None:
            remote = arg
        elif refspec is None:
            refspec = arg
        i += 1
    if refspec and refspec.startswith("+"):
        force = True
    return remote, refspec, force


def push_target(refspec):
    if not refspec:
        return current_branch()
    ref = refspec[1:] if refspec.startswith("+") else refspec
    if ":" in ref:
        ref = ref.split(":", 1)[1]
    ref = ref.replace("refs/heads/", "")
    if ref in ("", "HEAD"):
        return current_branch()
    return ref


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


def parse_ts(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def grant_active(grant, scope, remote, branch):
    if grant.get("status") != "active":
        return False
    if grant.get("scope") != scope:
        return False
    if grant.get("remote") and grant.get("remote") != remote:
        return False
    if grant.get("branch") != branch:
        return False
    if grant.get("one_time") and grant.get("used_at"):
        return False
    expires = parse_ts(grant.get("expires_at"))
    if expires and expires < now_ts():
        return False
    return True


def consume_grant(path, grant, detail):
    grant["used_at"] = now_iso()
    auth = load_authority(path)
    for index, item in enumerate(auth["grants"]):
        if item.get("id") == grant.get("id"):
            auth["grants"][index] = grant
            break
    else:
        return
    save_authority(path, auth)
    append_event(path, "grant.consumed", {"id": grant.get("id"), **detail})


def authorize(kind, branch, remote, flow, path, base, script_dir):
    """Return (reason, next_step) when the action is refused, else None."""
    policy = policy_load(script_dir, base)
    tier = branch_tier(branch, policy) if branch else "work"
    decision = (policy["branches"].get(tier) or {}).get(kind, "grant")
    if decision == "auto":
        append_event(path, f"git.{kind}.auto", {"branch": branch, "tier": tier, "remote": remote})
        return None
    if decision == "deny":
        return (f"git {kind} on {branch} ({tier} tier) is not permitted by policy.",
                None)
    auth = load_authority(path)
    for grant in auth["grants"]:
        if grant_active(grant, kind, remote, branch):
            consume_grant(path, grant, {"branch": branch, "remote": remote, "kind": kind})
            return None
    return (f"git {kind} to {branch} ({tier} tier) needs a one-time grant; none is active.",
            f"flow.sh grant request --scope {kind} --branch {branch} --remote {remote}")


def handle_git_policy(command, flow, path, base, script_dir):
    for sub, args in git_invocations(command):
        if sub == "push":
            remote, refspec, force = parse_push(args)
            remote = remote or "origin"
            branch = push_target(refspec)
            refusal = authorize("force_push" if force else "push", branch, remote,
                                flow, path, base, script_dir)
            if refusal:
                deny(refusal[0], refusal[1])
        elif sub == "merge":
            branch = current_branch()
            if branch:
                refusal = authorize("merge", branch, "", flow, path, base, script_dir)
                if refusal:
                    deny(refusal[0], refusal[1])


# ---------------------------------------------------------------- bash guard

SAFE_TARGETS = {"/dev/null", "/dev/stdout", "/dev/stderr"}
SAFE_PREFIXES = ("/tmp/", "/var/tmp/", "/private/tmp/", "/private/var/tmp/")
SAFE_EXACT = {"/tmp", "/var/tmp", "/private/tmp", "/private/var/tmp"}
WRITE_CMDS = {"tee", "cp", "mv", "install", "ln", "truncate", "rm", "unlink", "shred"}
INPLACE_CMDS = {"sed", "perl", "ruby", "gsed"}
SHELL_SPLIT = re.compile(r"(?:\|\||&&|[;&|\n])")


def _safe_target(target):
    """Targets that cannot be statically resolved or are clearly harmless are not blocked (best-effort, not a sandbox)."""
    t = target.strip("'\"")
    if not t:
        return True
    if t in SAFE_TARGETS or t in SAFE_EXACT:
        return True
    if t.startswith(SAFE_PREFIXES):
        return True
    if t.startswith("$") or t.startswith("/dev/fd/"):
        return True          # variable expansion, process substitution: cannot decide statically
    if t.isdigit():
        return True          # comparison expressions like [ 1 > 0 ] / ((1>0))
    return False


def _tokens(segment):
    try:
        return shlex.split(segment)
    except ValueError:
        return []


def _args_after_cmd(tokens):
    """Skip sudo/env/variable assignments and leading options; return (cmd_name, args)."""
    i = 0
    while i < len(tokens) and (tokens[i] in ("sudo", "command", "env", "nohup", "time")
                               or re.match(r"^[A-Za-z_]\w*=", tokens[i])):
        i += 1
    if i >= len(tokens):
        return "", []
    name = os.path.basename(tokens[i])
    return name, tokens[i + 1:]


def _non_option(args):
    out, after_ddash = [], False
    for arg in args:
        if arg == "--":
            after_ddash = True
            continue
        if not after_ddash and arg.startswith("-"):
            continue
        out.append(arg)
    return out


def bash_write_targets(command):
    """Best-effort extraction of files a Bash command writes to. NOT a sandbox."""
    targets = []
    # Redirects are matched on the whole command; splitting on | would break `>|`
    for m in re.finditer(r">>?\|?\s*([^\s;&|)]+)", command):
        targets.append(m.group(1))
    for segment in SHELL_SPLIT.split(command):
        name, args = _args_after_cmd(_tokens(segment))
        if not name:
            continue
        if name in ("tee",):
            targets.extend(_non_option(args))
        elif name in ("cp", "mv", "install", "ln"):
            vals = _non_option(args)
            if len(vals) >= 2:
                targets.append(vals[-1])
        elif name == "dd":
            targets.extend(a[3:] for a in args if a.startswith("of="))
        elif name in ("truncate", "unlink", "shred", "rm"):
            targets.extend(_non_option(args))
        elif name in INPLACE_CMDS and any(a.startswith("-i") or a.startswith("-pi")
                                          or a.startswith("-ip") or a.startswith("--in-place")
                                          for a in args):
            vals = _non_option(args)
            if vals:
                targets.append(vals[-1])
        elif name == "git" and args:
            vals = _non_option(args)
            if vals and vals[0] == "restore":
                if "--" in args:
                    targets.extend(_non_option(args[args.index("--") + 1:]))
                else:
                    targets.extend(vals[1:])
            elif vals and vals[0] in ("checkout",) and "--" in args:
                targets.extend(_non_option(args[args.index("--") + 1:]))
    return [t for t in targets if not _safe_target(t)]


def handle_bash(data, base):
    command = (data.get("tool_input") or {}).get("command") or ""
    if not command:
        allow()
    path, flow, _ = load()
    if flow is None:
        allow()
    if RM_ROOT_RE.search(command):
        deny("Dangerous command blocked: recursive delete of the root directory")
    if CHMOD_ROOT_RE.search(command):
        deny("Dangerous command blocked: chmod 777 on the root directory")
    handle_git_policy(command, flow, path, base, os.environ.get("LEO_SCRIPT_DIR"))
    for sub in (name for name, _ in git_invocations(command)):
        if sub == "commit" and current_branch() in ("main", "master"):
            deny(f"Committing on {current_branch()} is forbidden (rails R-8); "
                 f"work on the run branch instead.",
                 f'git switch -c feat/{flow.get("run", "<run>")}')
    claim = flow.get("claim")
    if claim:
        actor = normalize_role(claim.get("by"))
        patterns = allowed_patterns(flow, actor)
        for target in bash_write_targets(command):
            rel = norm_rel(target, base)
            if not allowed_paths(rel, patterns):
                deny(f"Bash write to {rel} is outside the {actor} write scope "
                     f"(claim: {claim.get('unit', '?')}).",
                     f'Use Write/Edit instead, or: {write_next(rel, flow)}')
    allow()


# ---------------------------------------------------------------- subagent stop

def handle_subagent_stop(data, base):
    if is_active_stop(data):
        allow()
    path, flow, _ = load()
    if flow is None:
        allow()
    claim = flow.get("claim")
    if not claim:
        allow()
    since = parse_ts(claim.get("ts")) or 0
    verdicts_dir = path.parent / "verdicts"
    if verdicts_dir.is_dir():
        for candidate in verdicts_dir.glob("*.json"):
            try:
                if candidate.stat().st_mtime + 1 < since:
                    continue
                payload = json.loads(candidate.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            if isinstance(payload, dict) and payload.get("verdict"):
                allow()
    block("Handoff is missing a verdict; follow the handoff contract in rails.md R-10")


# ---------------------------------------------------------------- stop policy

BLOCK_AGENT = "agent"     # the agent can fix it now -> block (budgeted)
BLOCK_HUMAN = "human"     # only the user can decide -> release + WAITING.json
BLOCK_NONE = "none"


def next_suggestion(flow):
    mission = flow.get("mission", "planning")
    units = flow.get("units", [])
    claim = flow.get("claim")
    if mission == "blocked" or any(u.get("lane") == "blocked" for u in units):
        return "Human decision required"
    if mission == "planning":
        return "N1 Phase A: write init.md"
    if mission == "gate":
        return "N2 hard gate: waiting for user confirmed"
    for unit in units:
        if unit.get("lane") == "changes_requested" and unit.get("failures", 0) >= 3:
            return "Human decision required"
    for unit in units:
        if unit.get("lane") == "for_review":
            return f"Review {unit.get('id')}"
    for unit in units:
        if unit.get("lane") == "approved":
            return f"Merge {unit.get('id')} into the integration branch"
    for unit in units:
        if unit.get("lane") == "merged":
            return f"Verify {unit.get('id')}"
    if claim:
        return f"Executing: {claim.get('unit')} (claim held)"
    for unit in units:
        if unit.get("lane") == "pending":
            return f"claim and execute {unit.get('id')}"
    if units and all(u.get("lane") == "verified" for u in units):
        return "Enter N6 integration verification"
    return "N5 Round Review"


def find_audit(path, flow):
    """Only accept this run's artifact directory, consistent with check-team-complete.sh."""
    run = flow.get("run") or path.parent.name
    candidates = [
        Path.cwd() / ".dev" / run / "generated" / "science-audit.md",
        Path.cwd() / ".dev" / run / "science-audit.md",
        path.parent / "science-audit.md",
    ]
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def classify_blockers(path, flow):
    """Classify every remaining obstacle by who can clear it.

    Only agent-actionable items may block the Stop hook. Anything that needs a
    human (gate approval, authorization, adjudication) releases the turn.
    """
    mission = flow.get("mission", "planning")
    units = flow.get("units", [])
    if mission == "verified":
        return []
    if mission in ("gate", "blocked"):
        return [(BLOCK_HUMAN, f"mission is {mission}; {next_suggestion(flow)}")]

    items = []
    if mission in ("planning", "executing", "reviewing"):
        stuck = [u for u in units if u.get("lane") == "blocked"]
        if stuck:
            items.append((BLOCK_HUMAN, f"{stuck[0].get('id')} is blocked"))
        gate = flow.get("science_gate") or {}
        # The audit artifact can only be judged once review has started; demanding it
        # during planning is what made every early Stop fail.
        if mission == "reviewing" and gate.get("auditor") and find_audit(path, flow) is None:
            items.append((BLOCK_AGENT, "science_gate.auditor=true but science-audit.md does not exist"))
        else:
            items.append((BLOCK_AGENT, next_suggestion(flow)))

    for unit in units:
        if unit.get("lane") == "changes_requested" and unit.get("failures", 0) >= 3:
            items.append((BLOCK_HUMAN,
                          f"{unit.get('id')} failed {unit.get('failures')} times; user adjudication required"))
    return items


def stop_budget_file(path):
    return path.parent / ".stop-budget.json"


def bump_stop_budget(path, signature, limit):
    """Return True when this signature has exhausted its block budget."""
    target = stop_budget_file(path)
    try:
        budget = json.loads(target.read_text(encoding="utf-8"))
        if not isinstance(budget, dict):
            budget = {}
    except (OSError, json.JSONDecodeError):
        budget = {}
    entry = budget.get(signature) or {"count": 0}
    entry["count"] = int(entry.get("count", 0)) + 1
    entry["last_ts"] = now_iso()
    budget[signature] = entry
    try:
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(budget, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass
    return entry["count"] > limit


def write_waiting(path, reasons):
    payload = {
        "waiting_on": "user",
        "reasons": reasons,
        "since": now_iso(),
        "next": "answer the user's decision, then resume with: flow.sh status",
    }
    try:
        target = path.parent / "WAITING.json"
        tmp = target.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, target)
    except OSError:
        pass


def clear_waiting(path):
    try:
        (path.parent / "WAITING.json").unlink()
    except OSError:
        pass


def run_completion_check():
    script_dir = os.environ.get("LEO_SCRIPT_DIR")
    if not script_dir:
        return None
    try:
        proc = subprocess.run(["bash", os.path.join(script_dir, "check-team-complete.sh")],
                              capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return "Cannot run check-team-complete.sh; completion status unverified"
    report = (proc.stdout or "").strip()
    if "NOT COMPLETE" in report:
        return "Completion check failed:\n" + report
    if "OK" not in report.split():
        return "Completion check returned no clear conclusion:\n" + report
    return None


def handle_stop(data, base):
    if is_active_stop(data):
        allow()
    path, flow, _ = load()
    if flow is None:
        allow()

    items = classify_blockers(path, flow)
    if not items and flow.get("mission") == "verified":
        failure = run_completion_check()
        if failure:
            items.append((BLOCK_AGENT, failure))

    human = []
    agent = []
    for kind, reason in items:
        (human if kind == BLOCK_HUMAN else agent).append(reason)

    if human:
        # Liveness: never hold the turn open for a decision only a person can make.
        write_waiting(path, human + agent)
        allow()
    clear_waiting(path)

    if not agent:
        allow()

    script_dir = os.environ.get("LEO_SCRIPT_DIR")
    limit = DEFAULT_POLICY["limits"]["stop_block_budget"]
    if script_dir:
        try:
            policy = json.loads((Path(script_dir) / "policy.json").read_text(encoding="utf-8"))
            limit = int(((policy.get("limits") or {}).get("stop_block_budget", limit)))
        except (OSError, json.JSONDecodeError, ValueError, TypeError):
            pass
    signature = hashlib.sha1("; ".join(agent).encode("utf-8")).hexdigest()[:12]
    if bump_stop_budget(path, signature, limit):
        allow_with(f"Stop-block budget exhausted ({limit}); releasing the turn.\n"
                   f"Still open: {'; '.join(agent)}")
    block("; ".join(agent))


def handle_precompact(data, base):
    path, flow, _ = load()
    if flow is None:
        allow()
    if (path.parent / "WAITING.json").is_file():
        allow()      # a human decision is pending; a snapshot will not help
    if flow.get("mission") not in ("executing", "reviewing"):
        allow()
    snap_dir = path.parent / "snapshots"
    snaps = list(snap_dir.glob("*.json")) if snap_dir.is_dir() else []
    if not snaps:
        block(f"mission={flow.get('mission')} and snapshots/ is empty; run "
              f'flow.sh checkpoint --note "..." before compacting context')
    latest = max(s.stat().st_mtime for s in snaps)
    age_min = (now_ts() - latest) / 60
    if age_min > 30:
        block(f"mission={flow.get('mission')} and the latest checkpoint is {int(age_min)} minutes old; "
              f'run flow.sh checkpoint --note "..." before compacting context')
    allow()


def main(argv):
    mode = argv[0] if argv else ""
    data = read_input()
    base = base_dir()
    if mode == "":
        handle_write(data, base)
    elif mode == "--bash":
        handle_bash(data, base)
    elif mode == "--subagent-stop":
        handle_subagent_stop(data, base)
    elif mode == "--stop":
        handle_stop(data, base)
    elif mode == "--precompact":
        handle_precompact(data, base)
    else:
        allow()


if __name__ == "__main__":
    main(sys.argv[1:])
PY
