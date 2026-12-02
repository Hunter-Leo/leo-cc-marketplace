#!/usr/bin/env python3
"""Advisory event recording for the Sancai harness.

The default harness is advisory: policy checks still run, but they record a
reviewable event instead of blocking the agent. ``SANCAI_STRICT=1`` restores
the old enforcement behavior; callers decide how to apply that switch.
"""
from __future__ import annotations

import datetime
import json
import os
import re

import sancai_paths as paths  # type: ignore

INFO = "info"
CAUTION = "caution"
STRONG = "strong"
ERROR = "error"

LEVELS = (INFO, CAUTION, STRONG, ERROR)
STRICT_VALUES = {"1", "true", "yes", "on"}

_SECRET_PATTERNS = (
    re.compile(r"(?i)(token|secret|password|passwd|api[_-]?key)=([^&\s]+)"),
    re.compile(r"(?i)(authorization:\s*bearer\s+)(\S+)"),
    re.compile(r"(?i)(https?://[^?\s]+)\?([^\s]+)"),
)
_URL_USERINFO = re.compile(
    r"(?i)(\b[a-z][a-z0-9+.-]*://)([^/\s@]+)@"
)


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def is_strict():
    return os.environ.get("SANCAI_STRICT", "").strip().lower() in STRICT_VALUES


def sanitize(text, limit=200):
    """Keep a short command summary and mask likely credentials."""
    if text is None:
        return None
    value = " ".join(str(text).split())
    for pattern in _SECRET_PATTERNS:
        value = pattern.sub(lambda m: m.group(1) + "=<redacted>", value)
    value = _URL_USERINFO.sub(lambda m: m.group(1) + "<redacted>@", value)
    if len(value) > limit:
        value = value[: limit - 3] + "..."
    return value


_SECRET_KEY = re.compile(
    r"(?i)(token|secret|password|passwd|api[-_]?key|authorization)"
)


def _sanitize_value(value, limit=300):
    if isinstance(value, str):
        return sanitize(value, limit)
    if isinstance(value, dict):
        return {
            key: (
                "<redacted>"
                if _SECRET_KEY.search(str(key))
                else _sanitize_value(item, limit)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_sanitize_value(item, limit) for item in value]
    return value


def _event_path(root, run):
    if run:
        return paths.events_path(root, run)
    return os.path.join(paths.sancai_dir(root), "audit", "events.jsonl")


def emit(
    root,
    run,
    level,
    policy_id,
    reason,
    *,
    session_id=None,
    actor="harness",
    tool=None,
    path=None,
    command=None,
    would_have_blocked=False,
    override=False,
    strict=None,
    meta=None,
    **extra,
):
    """Append one advisory event. Returns False on any write failure."""
    if level not in LEVELS:
        level = INFO
    detail = dict(meta or {})
    detail.update(extra)
    if strict is None:
        strict = is_strict()
    record = {
        "ts": now(),
        "event": "advisory",
        "run": run,
        "session_id": session_id,
        "actor": actor,
        "level": level,
        "policy_id": policy_id,
        "tool": tool,
        "path": sanitize(path, 300),
        "command": sanitize(command),
        "reason": sanitize(reason, 500) or "",
        "would_have_blocked": bool(would_have_blocked),
        "override": bool(override),
        "meta": _sanitize_value(detail),
    }
    if strict:
        record["strict"] = True
    target = _event_path(root, run)
    try:
        os.makedirs(os.path.dirname(target), mode=0o700, exist_ok=True)
        with open(target, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return True
    except OSError:
        return False


def events(root, run=None):
    target = _event_path(root, run)
    try:
        with open(target, encoding="utf-8") as handle:
            rows = []
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                try:
                    item = json.loads(line)
                except json.JSONDecodeError:
                    continue
                if item.get("event") == "advisory":
                    rows.append(item)
            return rows
    except OSError:
        return []


def counts(root, run=None):
    rows = events(root, run)
    result = {
        "total": len(rows),
        "info": 0,
        "caution": 0,
        "strong": 0,
        "error": 0,
        "would_have_blocked": 0,
        "overrides": 0,
    }
    for row in rows:
        level = row.get("level")
        if level in result:
            result[level] += 1
        if row.get("would_have_blocked"):
            result["would_have_blocked"] += 1
        if row.get("override"):
            result["overrides"] += 1
    return result


def format_message(level, policy_id, reason):
    label = {
        INFO: "notice",
        CAUTION: "caution",
        STRONG: "strong warning",
        ERROR: "data error",
    }.get(level, "advisory")
    return f"Sancai {label}: {reason}"
