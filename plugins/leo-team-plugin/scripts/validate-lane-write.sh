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

# Two questions, two answers:
#   * product code — may this path be touched at all? Gated by the single global
#     claim: exactly one writer at a time. Which role is typing is not observable
#     from a hook, so the guard never pretends to know it.
#   * coordination — run artifacts under .team/ and .dev/ are shared working
#     memory. Gating them by role only produced dead ends (the PM could not
#     write its own plan while an executor held the claim), so they stay open.

COMMON_ALLOWS = [
    "**/findings.md",          # every role: own section only
    "**/progress.md",          # every role: append only
]

RUN_SHARED = [".dev/**", ".team/**"]

# Written by flow.sh and the hooks. A hand edit corrupts seq/digest or forges
# authority, so these are refused even inside the shared tree.
MACHINE_BASENAMES = {
    "flow.json",
    "events.jsonl",
    "authority.json",
    ".stop-budget.json",
    "WAITING.json",
}

DEFAULT_POLICY = {
    "version": 1,
    "branches": {
        "work": {"match": ["feat/*", "fix/*", "sancai/*", "chore/*", "docs/*", "test/*"],
                 "push": "auto", "merge": "auto", "force_push": "auto"},
        "integration": {"match": ["dev", "develop", "integration", "release/*"],
                        "push": "auto", "merge": "grant", "force_push": "grant"},
        "protected": {"match": ["main", "master", "prod/*", "production"],
                      "push": "grant", "merge": "grant", "force_push": "deny"},
        # Anything not named above fails closed on the destructive actions.
        "other": {"match": [], "push": "auto", "merge": "grant", "force_push": "grant"},
    },
    "grant": {"ttl_minutes": 15, "one_time": True},
    "limits": {"max_concurrent_teammates": 4, "stop_block_budget": 3, "await_max_seconds": 110},
}


def flow_bin():
    """The exact command line that runs the controller, for `next:` hints."""
    script_dir = os.environ.get("LEO_SCRIPT_DIR")
    if script_dir:
        return "bash " + str(Path(script_dir) / "flow.sh")
    return "bash flow.sh"


def machine_owned(rel):
    parts = rel.split("/")
    if len(parts) < 2 or parts[0] != ".team":
        return False
    if parts[-1] in MACHINE_BASENAMES:
        return True
    return "snapshots" in parts[1:-1]


def machine_next(rel):
    if rel.endswith("flow.json"):
        return f"{flow_bin()} verify-state"
    return f"{flow_bin()} verify-state"


def active_scope_grants(flow, unit):
    grants = []
    for grant in flow.get("scope_grants") or []:
        if grant.get("revoked"):
            continue
        if unit is not None and grant.get("unit") != unit:
            continue
        grants.extend(grant.get("files") or [])
    return grants


def write_scope(flow):
    """Patterns writable right now, plus the claim that grants the code lane."""
    claim = flow.get("claim") or {}
    patterns = list(RUN_SHARED) + list(COMMON_ALLOWS)
    patterns.extend(claim.get("files") or [])
    patterns.extend(active_scope_grants(flow, claim.get("unit")))
    return patterns, claim


def write_next(rel, flow):
    unit = (flow.get("claim") or {}).get("unit")
    if unit:
        return (f'{flow_bin()} scope request --unit {unit} --file "{rel}" --reason "<why>"')
    return f'{flow_bin()} claim --unit <U> --by <role> --files "<glob>"'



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
                f"run: {flow_bin()} verify-state")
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
    file_path = tool_input.get("file_path") or tool_input.get("notebook_path")
    if not file_path:
        allow()
    path, flow, _ = load()
    if flow is None:
        allow()
    rel = norm_rel(file_path, base)
    if machine_owned(rel):
        deny(f"{rel} is written by flow.sh, not by an agent; a hand edit corrupts "
             f"seq/digest or forges authority.",
             machine_next(rel))
    patterns, claim = write_scope(flow)
    if allowed_paths(rel, patterns):
        warning = state_warning(flow)
        if warning:
            allow_with(warning)
        allow()
    unit = claim.get("unit")
    deny(f"Write to {rel} is outside the active write scope "
         f"(claim: {unit or 'none'} → {', '.join(claim.get('files') or []) or 'no files'}).",
         write_next(rel, flow))


# ---------------------------------------------------------------- git policy

GIT_VALUE_OPTS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace",
                  "--exec-path", "--config-env", "--super-prefix"}
RM_ROOT_RE = re.compile(r"\brm\s+(?:-[^\s]+\s+)*?/(?=\s|$|[;&|*])")
CHMOD_ROOT_RE = re.compile(r"\bchmod\s+(?:-[^\s]+\s+)*?777\s+/(?=\s|$|[;&|*])")
PUSH_VALUE_OPTS = {"--repo", "--receive-pack", "--exec", "-o", "--push-option"}
OPAQUE_RE = re.compile(r"[$`{@%]|LEOSUBST")


def _clean_token(token):
    return token.strip("(){};\n\t ")


PREFIX_CMDS = {"sudo", "command", "env", "nohup", "time", "exec", "builtin",
               "stdbuf", "timeout", "nice", "setsid"}
PREFIX_VALUE_FLAGS = {"-u", "--user", "-g", "--group", "-p", "--prompt", "-C",
                      "--chdir", "-s", "--shell", "-c", "--command", "-n",
                      "--non-interactive", "-U", "--other-user"}


REDIR_OPS = (">>", "<<<", "<<", ">&", "<&", "<>", "&>", ">", "<")


def _redir_targets(token):
    """Tokens a redirection eats: 0 when the target is attached, 1 when it is not.

    `-1` marks "not a redirection". `2>/dev/null` and `<<EOF` carry their own
    target; a bare `>` or `<` takes the next word.
    """
    rest = re.sub(r"^\d*", "", token)
    for op in REDIR_OPS:
        if rest.startswith(op):
            return 0 if rest[len(op):] else 1
    return -1


def _skip_prefix(tokens):
    """Step over wrappers, control words, redirections and assignments.

    `sudo -u root git` is `git`, `2>/dev/null bash<<EOF` is `bash`, and
    `then bash<<EOF` is `bash`. Only the word the shell would actually run is
    left, so a leading redirection cannot hide the program behind it.
    """
    i = 0
    while i < len(tokens):
        token = _clean_token(tokens[i])
        if token in PREFIX_CMDS or token in CONTROL_WORDS:
            i += 1
            if token == "timeout" and i < len(tokens) and not tokens[i].startswith("-"):
                i += 1          # the duration positional
            continue
        eats = _redir_targets(token)
        if eats >= 0:
            i += 1 + eats
            continue
        if token.startswith("-"):
            i += 2 if token in PREFIX_VALUE_FLAGS else 1
            continue
        if re.match(r"^[A-Za-z_]\w*=", token):
            i += 1
            continue
        break
    return i


def _dequote(token):
    """`'bash'`, `"bash"` and `b"a"sh` all run bash."""
    out = []
    quote = None
    for ch in token:
        if quote:
            if ch == quote:
                quote = None
            else:
                out.append(ch)
        elif ch in "'\"":
            quote = ch
        else:
            out.append(ch)
    return "".join(out)


def _git_dir_worktree(value):
    candidate = Path(os.path.expanduser(value))
    return str(candidate.parent) if candidate.name == ".git" else value


def _branch_from_args(args):
    head = args[: args.index("--")] if "--" in args else args
    for token in head:
        if not token.startswith("-"):
            return token
    return None


def _alias_definitions(tokens, start, stop):
    """`-c alias.p=push` makes `git p` a push. Resolve what the line defines."""
    aliases = {}
    i = start
    while i < stop - 1:
        if tokens[i] == "-c" and tokens[i + 1].startswith("alias."):
            name, _, value = tokens[i + 1][len("alias."):].partition("=")
            if name and value:
                aliases[name] = value
            i += 2
            continue
        i += 1
    return aliases


# A shell block is read the way the shell reads it: heredoc bodies, comments,
# newlines, substitutions and control-flow keywords are resolved before a token
# is judged. Every path that cannot resolve a token *refuses*; a guard that
# fails open on a parse error guards nothing, which is exactly how a multi-line
# block slipped past v0.4.0.

CONTROL_WORDS = {"if", "then", "else", "elif", "fi", "for", "while", "until",
                 "do", "done", "case", "esac", "in", "select", "function",
                 "!", "{", "}", "time"}
SHELL_NAMES = {"bash", "sh", "zsh", "dash", "ksh", "ash"}
INTERPRETERS = SHELL_NAMES | {"eval", "source", "."}
CODE_RUNNERS = {"python", "python2", "python3", "perl", "ruby", "node"}
OPAQUE = "__LEO_OPAQUE__"
SUBST = "LEOSUBST"


def _strip_comment(line):
    """`#` starts a comment only at a word boundary, as in bash: `a#b` is data."""
    quote = None
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"':
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in "'\"":
            quote = ch
            i += 1
            continue
        if ch == "\\":
            i += 2
            continue
        if ch == "#" and (i == 0 or line[i - 1] in " \t;&|("):
            return line[:i]
        i += 1
    return line


def _heredoc_delims(line):
    """`<<EOF` declarations on this line, as (delimiter, strip-tabs, text-before).

    The text before the operator matters: `bash<<EOF` executes its body even
    though the token has no spaces, and `$((1<<2))` is arithmetic, not a
    heredoc. Inside `$(( ))` nothing is a redirection.
    """
    found = []
    quote = None
    arith = 0
    i = 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"':
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if line.startswith("$((", i):
            arith += 1
            i += 3
            continue
        if line.startswith("((", i):
            arith += 1          # `((1<<2))` is an arithmetic command too
            i += 2
            continue
        if arith:
            if line.startswith("))", i):
                arith -= 1
                i += 2
                continue
            i += 1
            continue
        if ch in "'\"":
            quote = ch
            i += 1
            continue
        if ch == "\\":
            i += 2
            continue
        if line.startswith("<<<", i):
            i += 3
            continue
        if line.startswith("<<", i):
            j = i + 2
            strip_tabs = False
            if j < len(line) and line[j] == "-":
                strip_tabs = True
                j += 1
            while j < len(line) and line[j] in " \t":
                j += 1
            delim = []
            inner_quote = None
            while j < len(line):
                ch2 = line[j]
                if inner_quote:
                    if ch2 == inner_quote:
                        inner_quote = None
                    else:
                        delim.append(ch2)
                elif ch2 in "'\"":
                    inner_quote = ch2
                elif ch2 in " \t;&|<>()":
                    break
                elif ch2 == "\\":
                    j += 1
                    if j < len(line):
                        delim.append(line[j])
                else:
                    delim.append(ch2)
                j += 1
            if delim:
                found.append(("".join(delim), strip_tabs, line[:i]))
            i = j
            continue
        i += 1
    return found


# A heredoc body is text unless the command reading it is known to treat it as
# text. The old rule was the other way round — "code only when I recognise the
# program" — and every unrecognised spelling (`2>/dev/null bash<<EOF`, `case x
# in x) bash<<EOF`, `timeout 5 bash<<EOF`, `flock f bash<<EOF`) ran the body
# unscanned. Unknown commands now count as programs; this list is the complete
# set of exceptions, so adding one is a deliberate decision.
#
# A member must be unable to execute its own stdin, or the list is the new hole:
# `sed 'e'`, `awk '{system($0)}'`, `vi`/`ex`/`ed` (`!cmd`), `less` (`!cmd`),
# `sqlite3` (`.shell`), `psql`/`mysql` (`\!`) and `docker`/`kubectl exec -i`
# were all removed for that reason. When unsure, leave it out: a command left
# off is scanned, and scanning a body only refuses text that already names a
# forbidden action.
DATA_CONSUMERS = {
    "cat", "tee", "grep", "egrep", "fgrep", "rg", "head", "tail", "sort",
    "uniq", "wc", "nl", "cut", "tr", "paste", "join", "comm", "column", "rev",
    "tac", "fold", "fmt", "expand", "unexpand", "strings", "xxd", "od",
    "hexdump", "base64", "jq", "diff", "file", "dd", "install",
    "logger", "gh", "hub", "glab",
}
DATA_GIT_SUBS = {"commit", "tag", "notes"}
GIT_VALUE_FLAGS = {"-c", "-C", "--git-dir", "--work-tree", "--namespace"}


def _data_consumer(head, words, k):
    """Does this command read its heredoc as text instead of running it?"""
    if head in DATA_CONSUMERS:
        return True
    if head != "git":
        return False
    i = k + 1
    while i < len(words):
        token = _dequote(words[i])
        if token in GIT_VALUE_FLAGS:
            i += 2
            continue
        if token.startswith("-"):
            i += 1
            continue
        return token in DATA_GIT_SUBS
    return False


def _heredoc_is_code(line):
    """Would the shell run this heredoc body as a script?

    Only the command the operator is attached to decides, so `git add . && cat
    > f <<EOF` is still data. Inside that command's pipeline any program means
    code (`cat <<EOF | bash`). Anything unresolved — a bare `$SHELL`, an empty
    command position, a command missing from the list above — is code.
    """
    for command in re.split(r"\|\||&&|[;&]", _strip_comment(line)):
        if "<<" not in command:
            continue
        for segment in command.split("|"):
            words = [w for w in re.split(r"[\s(){}]+", segment) if w]
            if not words:
                continue
            k = _skip_prefix(words)
            if k >= len(words):
                continue
            head = os.path.basename(_dequote(words[k].split("<<")[0]))
            if not head or head.startswith("$"):
                return True          # `<<EOF bash`, `$SHELL <<EOF`
            if head in INTERPRETERS or head in CODE_RUNNERS:
                return True
            if head == "xargs":
                rest = [os.path.basename(_dequote(w)) for w in words[k + 1:]]
                if any(w in INTERPRETERS or w in CODE_RUNNERS for w in rest):
                    return True
                continue
            if not _data_consumer(head, words, k):
                return True          # unknown command: its stdin may be script
    return False


EXEC_WORDS = SHELL_NAMES | INTERPRETERS | CODE_RUNNERS | {
    "eval", "source", ".", "exec", "env", "command", "xargs", "sudo", "nohup"}


def _heredoc_sinks(line):
    """Files this line writes the heredoc body into."""
    out = []
    for m in re.finditer(r">>?\|?\s*([^\s;&|)]+)", line):
        out.append(_dequote(m.group(1)))
    for segment in re.split(r"\|\||&&|[;&|]", line):
        words = [w for w in re.split(r"[\s(){}]+", segment) if w]
        if not words:
            continue
        head = os.path.basename(_dequote(words[0]))
        if head == "tee":
            out.extend(_dequote(w) for w in words[1:]
                       if not w.startswith("-") and not w.startswith("<"))
        elif head == "dd":
            out.extend(_dequote(w)[3:] for w in words[1:] if w.startswith("of="))
    return [p for p in out if p not in ("/dev/null", "/dev/stdout", "/dev/stderr")]


def _executed_bodies(text, written):
    """Bodies saved to a file and run by a later command in the same block.

    `cat <<EOF > /tmp/a.sh; bash /tmp/a.sh` is data to the reader and a script
    to the command after it, so the body has to be scanned either way. Only an
    explicit executor counts (`bash f`, `sh ./f`, `python f`), not `git add f`,
    so writing a document and committing it stays a data path.
    """
    if not written:
        return []
    segments = _segments(text)
    if segments is None:
        return []
    out = []
    for sink, body in written:
        names = {sink, os.path.basename(sink)}
        for segment in segments:
            i = _skip_prefix(segment)
            while i < len(segment) and (segment[i] in CONTROL_WORDS
                                        or _clean_token(segment[i]) in CONTROL_WORDS):
                i += 1
            if i >= len(segment):
                continue
            head = _clean_token(segment[i])
            words = [_clean_token(w) for w in segment[i + 1:]]
            if head in EXEC_WORDS and any(w in names or os.path.basename(w) in names
                                          for w in words):
                out.append(body)
                break
            if head in names or os.path.basename(head) in names:
                out.append(body)        # ./a.sh
                break
    return out


def _strip_heredocs(command):
    """Cut heredoc bodies out; keep the ones something would execute.

    Scanning bodies unconditionally (the v0.4.0 behaviour) meant an apostrophe
    in prose — `it's` — looked like an unterminated quote and disabled the whole
    guard; dropping them unconditionally would let `bash <<EOF` run a push.
    So a body is a command unless the command reading it is known to read text.
    """
    lines = command.split("\n")
    kept = []
    bodies = []
    written = []
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        kept.append(line)
        for delim, strip_tabs, prefix in _heredoc_delims(line):
            body = []
            closed = False
            while i < len(lines):
                candidate = lines[i]
                i += 1
                if (candidate.lstrip("\t") if strip_tabs else candidate) == delim:
                    closed = True
                    break
                body.append(candidate)
            if not closed:
                kept.append("LEOUNCLOSED")
            elif body and _heredoc_is_code(line):
                bodies.append("\n".join(body))
            elif body:
                for sink in _heredoc_sinks(line):
                    written.append((sink, "\n".join(body)))
    return "\n".join(kept), bodies, written


def _split_newlines(command):
    """A newline ends a command; shlex would treat it as plain whitespace.

    Quotes are respected so a multi-line string argument stays one token. Run
    this after heredoc bodies and comments are gone, so prose cannot swallow
    the rest of the block.
    """
    out = []
    quote = None
    i = 0
    while i < len(command):
        ch = command[i]
        if quote:
            out.append(ch)
            if ch == "\\" and quote == '"' and i + 1 < len(command):
                out.append(command[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"'):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < len(command):
            out.append(ch)
            out.append(command[i + 1])
            i += 2
            continue
        out.append(";" if ch == "\n" else ch)
        i += 1
    return "".join(out)


def _extract_substitutions(text):
    """Pull `$(…)`, `` `…` ``, `<(…)` and `>(…)` out — bash runs all of them."""
    inners = []
    out = []
    broken = ""
    quote = None
    i = 0
    while i < len(text):
        ch = text[i]
        if quote:
            # bash still runs $( ) and backticks inside double quotes
            if not (quote == '"' and (text.startswith("$(", i) or ch == "`")):
                out.append(ch)
                if ch == "\\" and quote == '"' and i + 1 < len(text):
                    out.append(text[i + 1])
                    i += 2
                    continue
                if ch == quote:
                    quote = None
                i += 1
                continue
        elif ch in "'\"":
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "\\" and i + 1 < len(text):
            out.append(text[i:i + 2])
            i += 2
            continue
        if text.startswith("$((", i):
            depth = 2
            j = i + 2
            while j < len(text) and depth:
                if text.startswith("((", j):
                    depth += 1
                    j += 2
                    continue
                if text.startswith("))", j):
                    depth -= 1
                    j += 2
                    continue
                j += 1
            out.append(text[i:j])
            i = j
            continue
        if text.startswith("$(", i) or text.startswith("<(", i) or text.startswith(">(", i):
            depth = 1
            j = i + 2
            inner_quote = None
            while j < len(text):
                c = text[j]
                if inner_quote:
                    if c == "\\" and inner_quote == '"':
                        j += 2
                        continue
                    if c == inner_quote:
                        inner_quote = None
                    j += 1
                    continue
                if c in "'\"":
                    inner_quote = c
                    j += 1
                    continue
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth != 0:
                broken = "an unclosed $( ) or <( ) substitution"
                break
            inners.append(text[i + 2:j])
            out.append(SUBST)
            i = j + 1
            continue
        if ch == "`":
            j = i + 1
            while j < len(text) and text[j] != "`":
                j += 2 if text[j] == "\\" else 1
            if j >= len(text):
                broken = "an unclosed backtick substitution"
                break
            inners.append(text[i + 1:j])
            out.append(SUBST)
            i = j + 1
            continue
        out.append(ch)
        i += 1
    return "".join(out), inners, broken


def _segments(text):
    """Split a shell block into commands, after quotes are resolved.

    Returns None when the block cannot be tokenised; the caller refuses rather
    than treating "unreadable" as "nothing to check".
    """
    try:
        lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|")
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
    except ValueError:
        return None
    segments = []
    current = []
    for token in tokens:
        if token and set(token) <= set(";&|\n"):
            if current:
                segments.append(current)
            current = []
            continue
        current.append(token)
    if current:
        segments.append(current)
    return segments


def _wrapper_payload(head, rest):
    """The command a wrapper would run, or None when it runs none."""
    if head in SHELL_NAMES:
        for k, token in enumerate(rest):
            if token == "-c":
                return rest[k + 1] if k + 1 < len(rest) else OPAQUE
        return None                     # `bash < script`: heredoc bodies cover it
    if head in INTERPRETERS:
        return " ".join(rest) or None
    if head == "xargs":
        if any(t.startswith("-I") or t.startswith("--replace") for t in rest):
            return OPAQUE                # `-I` is textual: the target is unreadable
        return " ".join(t for t in rest if not t.startswith("-")) or None
    if head in CODE_RUNNERS:
        for k, token in enumerate(rest):
            if token in ("-c", "-e") and k + 1 < len(rest):
                return rest[k + 1]
        return None
    return None


def git_invocations(command, depth=0):
    """Yield (subcommand, args, cwd, branch_hint) per command in a block.

    The hint is a branch an earlier command in the same block switched to, so
    `git checkout main && git push` is judged against main and not against the
    branch the hook happens to be running on. Best-effort, not a sandbox: it
    follows what agents actually emit (`cd`/`pushd`, `-C`, `--git-dir`,
    `bash -c`, `eval`, `xargs`, `git -c alias.x=...`, heredocs fed to a shell,
    `$(…)` and `<(…)`), and anything it cannot read comes back as OPAQUE.
    """
    if depth > 4:
        yield OPAQUE, ["substitutions nested deeper than the guard follows"], None, None
        return
    text, bodies, written = _strip_heredocs(command)
    text = "\n".join(_strip_comment(line) for line in text.split("\n"))
    text = _split_newlines(text)
    text, inners, broken = _extract_substitutions(text)
    for inner in inners + bodies + _executed_bodies(text, written):
        yield from git_invocations(inner, depth + 1)
    if broken:
        yield OPAQUE, [broken], None, None
        return
    if "LEOUNCLOSED" in text:
        yield OPAQUE, ["a heredoc that is never closed"], None, None
        return
    segments = _segments(text)
    if segments is None:
        yield OPAQUE, ["unbalanced quotes in this command"], None, None
        return
    cwd = None
    branch_ctx = None
    for segment in segments:
        i = _skip_prefix(segment)
        while i < len(segment) and (segment[i] in CONTROL_WORDS
                                    or _clean_token(segment[i]) in CONTROL_WORDS
                                    or _clean_token(segment[i]) == ""):
            i += 1
        if i >= len(segment):
            continue
        head = _clean_token(segment[i])
        if head in ("cd", "pushd"):
            if i + 1 < len(segment):
                cwd = _clean_token(segment[i + 1])
            continue
        payload = _wrapper_payload(head, [_clean_token(t) for t in segment[i + 1:]])
        if payload == OPAQUE:
            yield OPAQUE, [f"{head} rewrites its arguments textually, so the target cannot be read"], None, None
            continue
        if payload is not None:
            yield from git_invocations(payload, depth + 1)
            continue
        # `{ git push ...; }`, `if ...; then git push; fi`, `! git push` and
        # `( git push )` all reach git one token in, so scan the segment rather
        # than only its head.
        i = 0
        while i < len(segment) and os.path.basename(_clean_token(segment[i])) != "git":
            if _clean_token(segment[i]) in ("cd", "pushd") and i + 1 < len(segment):
                cwd = _clean_token(segment[i + 1])
                i += 2
                continue
            i += 1
        if i >= len(segment):
            continue
        j = i + 1
        seg_cwd = cwd
        while j < len(segment) and segment[j].startswith("-"):
            token = segment[j]
            if token == "-C" and j + 1 < len(segment):
                seg_cwd = segment[j + 1]
                j += 2
                continue
            if token.startswith("--git-dir="):
                seg_cwd = _git_dir_worktree(token.split("=", 1)[1])
                j += 1
                continue
            if token == "--git-dir" and j + 1 < len(segment):
                seg_cwd = _git_dir_worktree(segment[j + 1])
                j += 2
                continue
            j += 2 if token in GIT_VALUE_OPTS else 1
        if j >= len(segment):
            continue
        sub = _clean_token(segment[j])
        args = [_clean_token(a) for a in segment[j + 1:]]
        aliases = _alias_definitions(segment, i + 1, j)
        if sub in aliases:
            value = aliases[sub]
            if value.startswith("!"):
                yield from git_invocations(value[1:], depth + 1)
                continue
            try:
                expanded = shlex.split(value) + args
            except ValueError:
                expanded = args
            if expanded:
                sub, args = _clean_token(expanded[0]), [_clean_token(a) for a in expanded[1:]]
        if sub in ("checkout", "switch"):
            target = _branch_from_args(args)
            if target:
                branch_ctx = target.replace("refs/heads/", "")
        yield sub, args, seg_cwd, branch_ctx


def current_branch(cwd=None, hint=None):
    if hint:
        return hint.split("/", 1)[1] if hint.startswith("origin/") else hint
    run_cwd = None
    if cwd:
        candidate = Path(os.path.expanduser(cwd))
        if candidate.is_dir():
            run_cwd = str(candidate)
    for args in (["git", "symbolic-ref", "--short", "HEAD"],
                 ["git", "rev-parse", "--abbrev-ref", "HEAD"]):
        try:
            proc = subprocess.run(args, capture_output=True, text=True, timeout=3, cwd=run_cwd)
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


def policy_load(script_dir, base=None):
    """Only the plugin's own policy.json is authoritative.

    A per-run override living in the repository would be writable by the very
    agent the policy constrains, which turns every grant requirement into a
    suggestion. Changing policy is a reviewed code change, not a file drop.
    """
    policy = json.loads(json.dumps(DEFAULT_POLICY))
    if script_dir:
        candidate = Path(script_dir) / "policy.json"
        if candidate.is_file():
            try:
                deep_merge(policy, json.loads(candidate.read_text(encoding="utf-8")))
            except (OSError, json.JSONDecodeError):
                pass
    return policy


def branch_tier(branch, policy):
    """Protected first, then integration, then work; anything else is 'other'.

    'other' exists so an unlisted shared branch (staging, uat, hotfix/x) is not
    silently treated as a scratch branch.
    """
    for tier in ("protected", "integration", "work"):
        spec = policy["branches"].get(tier) or {}
        for pattern in spec.get("match", []):
            if glob_regex(pattern).match(branch):
                return tier
    return "other"


BULK_PUSH_FLAGS = {"--all", "--mirror", "--branches"}


def parse_push(args):
    """Return (remote, refspec, force, bulk, delete)."""
    remote = None
    refspec = None
    force = False
    bulk = False
    delete = False
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-f", "--force", "--force-with-lease", "--force-if-includes"):
            force = True
        elif arg.startswith("--force-with-lease=") or arg.startswith("--force="):
            force = True
        elif arg in BULK_PUSH_FLAGS:
            bulk = True
        elif arg == "--delete":
            delete = True
        elif arg in PUSH_VALUE_OPTS:
            i += 2                    # -o ci.skip: the value is not a remote
            continue
        elif re.fullmatch(r"-[A-Za-z]+", arg):
            if "f" in arg[1:]:
                force = True          # -fu, -uf: git accepts combined short flags
            if "d" in arg[1:]:
                delete = True
        elif arg.startswith("-"):
            pass
        elif remote is None:
            remote = arg
        elif refspec is None:
            refspec = arg
        i += 1
    if refspec and refspec.startswith("+"):
        force = True
        refspec = refspec[1:]
    if refspec and refspec.startswith(":"):
        delete = True          # `git push origin :main` deletes the remote branch
    return remote, refspec, force, bulk, delete


def push_target(refspec, cwd=None, hint=None):
    if not refspec:
        return current_branch(cwd, hint)
    ref = refspec[1:] if refspec.startswith("+") else refspec
    if ":" in ref:
        ref = ref.split(":", 1)[1]
    ref = ref.replace("refs/heads/", "")
    if ref in ("", "HEAD"):
        return current_branch(cwd, hint)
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


def grant_hint(kind, branch, remote):
    hint = f"{flow_bin()} grant request --scope {kind} --branch {branch}"
    if remote:
        hint += f" --remote {remote}"
    return hint


def authorize(kind, branch, remote, flow, path, base, script_dir):
    """Return (reason, next_step) when the action is refused, else None."""
    policy = policy_load(script_dir, base)
    tier = branch_tier(branch, policy) if branch else "other"
    decision = (policy["branches"].get(tier) or {}).get(kind, "grant")
    if decision == "auto":
        append_event(path, f"git.{kind}.auto", {"branch": branch, "tier": tier, "remote": remote})
        return None
    if decision == "deny":
        return (f"git {kind} on {branch} ({tier} tier) is not permitted by policy, "
                f"and it cannot be granted either.",
                f"{flow_bin()} grant list")
    auth = load_authority(path)
    for grant in auth["grants"]:
        if grant_active(grant, kind, remote, branch):
            consume_grant(path, grant, {"branch": branch, "remote": remote, "kind": kind})
            return None
    return (f"git {kind} to {branch} ({tier} tier) needs a one-time grant; none is active.",
            grant_hint(kind, branch, remote))


def handle_git_policy(command, flow, path, base, script_dir):
    for sub, args, cwd, hint in git_invocations(command):
        if sub == OPAQUE:
            reason = args[0] if args else "unreadable"
            deny(f"The guard cannot read this command ({reason}), so it cannot tell whether "
                 f"it reaches a protected branch.",
                 "run it as one plain command, with the branch written literally")
        if sub == "push":
            opaque = next((a for a in args if OPAQUE_RE.search(a)), None)
            if opaque:
                deny(f"git push with a substituted or templated target ({opaque}) cannot be "
                     f"checked against the branch ladder, so it is refused rather than guessed.",
                     "write the branch literally: git push origin <branch>")
            remote, refspec, force, bulk, delete = parse_push(args)
            remote = remote or "origin"
            if bulk:
                deny("git push --all/--mirror/--branches pushes every branch at once, so no "
                     "single tier can be evaluated.",
                     f"push the branch you mean: git push origin {current_branch(cwd, hint) or '<branch>'}")
            branch = push_target(refspec, cwd, hint)
            kind = "force_push" if (force or delete) else "push"
            refusal = authorize(kind, branch, remote, flow, path, base, script_dir)
            if refusal:
                deny(refusal[0], refusal[1])
        elif sub == "merge":
            branch = current_branch(cwd, hint)
            if branch:
                refusal = authorize("merge", branch, "origin", flow, path, base, script_dir)
                if refusal:
                    deny(refusal[0], refusal[1])
        elif sub in ("apply", "am"):
            if not _patch_targets(command):
                deny(f"`git {sub}` takes its paths from a diff the guard cannot read, so it "
                     f"cannot tell whether they are inside the claim.",
                     "pass the diff inline in a heredoc so its +++ paths can be checked, "
                     "or edit the files with Write/Edit")
        elif sub in ("reset", "rebase") and "--hard" in args:
            branch = current_branch(cwd, hint)
            tier = branch_tier(branch, policy_load(script_dir, base)) if branch else "other"
            if tier != "work":
                deny(f"git {sub} --hard on {branch} ({tier} tier) would rewrite shared history.",
                     "work on the run branch, or ask the user first")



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
        if not after_ddash and (arg.startswith("<<") or arg.startswith("<")):
            continue                # `tee f <<EOF`: the operator is not a path
        out.append(arg)
    return out


PATCH_HEADER_RE = re.compile(r"^\+\+\+ (?:[ab]/)?(\S+)", re.M)


def _patch_targets(command):
    """Files a diff in this block would create or overwrite."""
    return [t for t in PATCH_HEADER_RE.findall(command) if t != "/dev/null"]


def bash_write_targets(command):
    """Best-effort extraction of files a Bash command writes to. NOT a sandbox."""
    targets = _patch_targets(command)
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


def _runs_patch(command):
    """True when the block applies a diff with plain `patch`."""
    text, _bodies, _written = _strip_heredocs(command)
    for segment in re.split(r"\|\||&&|[;&]", text):
        words = [w for w in re.split(r"[\s(){}]+", segment) if w]
        if not words:
            continue
        k = _skip_prefix(words)
        if k < len(words) and os.path.basename(_dequote(words[k])) == "patch":
            return True
    return False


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
    policy = policy_load(os.environ.get("LEO_SCRIPT_DIR"), base)
    for sub, _args, cwd, hint in git_invocations(command):
        if sub == "commit":
            branch = current_branch(cwd, hint)
            if branch and branch_tier(branch, policy) != "work":
                deny(f"Committing on {branch} ({branch_tier(branch, policy)} tier) is forbidden "
                     f"(rails R-8); work on the run branch instead.",
                     f'git switch -c feat/{flow.get("run", "<run>")}')
    if _runs_patch(command) and not _patch_targets(command):
        deny("`patch` takes its paths from a diff the guard cannot read, so it cannot tell "
             "whether they are inside the claim.",
             "pass the diff inline in a heredoc so its +++ paths can be checked, "
             "or edit the files with Write/Edit")
    patterns, claim = write_scope(flow)
    for target in bash_write_targets(command):
        rel = norm_rel(target, base)
        if machine_owned(rel):
            deny(f"Bash write to {rel}: this file is written by flow.sh, not by an agent.",
                 machine_next(rel))
        if not allowed_paths(rel, patterns):
            deny(f"Bash write to {rel} is outside the active write scope "
                 f"(claim: {claim.get('unit') or 'none'}).",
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
    pending = [g for g in (load_authority(path).get("grants") or [])
               if g.get("status") == "pending"]
    if pending:
        grant = pending[0]
        items.append((BLOCK_HUMAN,
                      f"grant {grant.get('id')} ({grant.get('scope')} {grant.get('branch')}) "
                      f"is waiting for the user's approval: {flow_bin()} grant approve --id "
                      f"{grant.get('id')} --evidence \"<the user's words>\""))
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
        "next": f"answer the user's decision, then resume with: {flow_bin()} status",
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

    policy = policy_load(os.environ.get("LEO_SCRIPT_DIR"))
    try:
        limit = int(policy["limits"]["stop_block_budget"])
    except (KeyError, TypeError, ValueError):
        limit = DEFAULT_POLICY["limits"]["stop_block_budget"]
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
              f'{flow_bin()} checkpoint --note "..." before compacting context')
    latest = max(s.stat().st_mtime for s in snaps)
    age_min = (now_ts() - latest) / 60
    if age_min > 30:
        block(f"mission={flow.get('mission')} and the latest checkpoint is {int(age_min)} minutes old; "
              f'run {flow_bin()} checkpoint --note "..." before compacting context')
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
        # An unknown mode means the hook was wired wrong; say so instead of
        # silently allowing everything.
        deny(f"validate-lane-write.sh: unknown mode {mode!r}. "
             f"Known: (none) --bash --subagent-stop --stop --precompact")


if __name__ == "__main__":
    main(sys.argv[1:])
PY
