#!/usr/bin/env python3
"""Render the complete signed intent as a terminal diagram.

The brief is deterministic: every field comes from intent.json, run.json, and
the control block. It is printed when a run is signed so the human sees the
whole contract before execution starts, not just a hash.
"""
import json
import textwrap

import sancai_control as control  # type: ignore
import sancai_integration as integration  # type: ignore


WIDTH = 78


def _wrap(text, prefix="  "):
    lines = []
    for paragraph in str(text).splitlines() or [""]:
        wrapped = textwrap.wrap(
            paragraph, width=WIDTH, initial_indent=prefix, subsequent_indent=prefix
        )
        lines.extend(wrapped or [prefix])
    return lines


def _bullets(items, prefix="  "):
    values = [str(item) for item in items if str(item).strip()]
    if not values:
        return [prefix + "(none)"]
    out = []
    for value in values:
        out.extend(_wrap("- " + value, prefix=prefix))
    return out


def render(root, run, data, intent, snapshot=None):
    """Return the complete intent diagram as a string."""
    state = data.get("state", "?")
    alignment = (intent.get("alignment") or {}).get("status", "missing")
    revision = intent.get("revision", "-")
    header = f"╭─ Sancai intent · {run} "
    lines = [
        header + "─" * max(0, WIDTH - len(header)),
        f"│ state={state}  alignment={alignment}  revision={revision}",
        "│",
    ]

    lines.append("├─ GOAL")
    lines.extend(_wrap(intent.get("goal", "(missing)"), prefix="│   "))
    lines.append("│")

    lines.append("├─ NON-GOALS")
    lines.extend(_bullets(intent.get("non_goals") or [], prefix="│   "))
    lines.append("│")

    acceptance = intent.get("acceptance") or []
    lines.append(f"├─ ACCEPTANCE ({len(acceptance)})")
    if not acceptance:
        lines.append("│   (none)")
    for ac in acceptance:
        head = f"[{ac.get('id', '?')}] {ac.get('run', '')}"
        lines.extend(_wrap(head, prefix="│   "))
        lines.extend(_wrap(f"expect: {ac.get('expect', '')}", prefix="│     "))
        if ac.get("check"):
            lines.append(f"│     check={ac['check']}")
    lines.append("│")

    lines.append("├─ SCOPE")
    owned = intent.get("owned_files") or []
    lines.append("│   owned_files: " + (", ".join(owned) if owned else "(none)"))
    for key in ("test_policy", "change_policy"):
        if intent.get(key):
            lines.append(f"│   {key}: {json.dumps(intent[key], ensure_ascii=False, sort_keys=True)}")
    if intent.get("risk_policy_ref"):
        lines.append(f"│   risk_policy_ref: {intent['risk_policy_ref']}")
    lines.append("│")

    selected = intent.get("requirements") or []
    lines.append(f"├─ REQUIREMENTS ({len(selected)})")
    if selected:
        for req in selected:
            lines.append(f"│   {req}")
    else:
        lines.append("│   (none)")
    lines.append("│")

    work_orders = data.get("work_orders") or {}
    lines.append(f"├─ WORK ORDERS ({len(work_orders)})")
    if not work_orders:
        lines.append("│   (none yet; add before claiming)")
    for wid, wo in work_orders.items():
        reversible = "reversible" if wo.get("reversible", True) else "irreversible"
        kind = wo.get("kind", "work")
        req = wo.get("req") or "-"
        lines.append(
            f"│   {wid}  state={wo.get('state', '?')}  kind={kind}  req={req}  {reversible}"
        )
        files = wo.get("owned_files") or []
        lines.append("│     files: " + (", ".join(files) if files else "(none)"))
        if wo.get("blast_radius"):
            lines.append(f"│     blast_radius: {wo['blast_radius']}")
    lines.append("│")

    ctl = control.control_of(data)
    budget = control.effective_budget(intent, ctl)
    lines.append("├─ GUARDRAILS")
    lines.append(
        "│   budget: "
        f"attempts={ctl.get('attempts', 0)}/{budget.get('max_attempts', '?')} "
        f"human_rounds={ctl.get('human_rounds', 0)}/{budget.get('max_human_rounds', '?')} "
        f"deadline={budget.get('deadline_seconds', '?')}s"
    )
    policy = intent.get("integration_policy")
    if policy:
        lines.append(f"│   integration: {json.dumps(policy, ensure_ascii=False, sort_keys=True)}")
    else:
        lines.append("│   integration: not required")
    science = intent.get("science") or {}
    lines.append(
        "│   science: "
        + ("required " + ", ".join(science.get("agents") or []) if science.get("required") else "not required")
    )
    if intent.get("research_refs"):
        lines.append("│   research_refs: " + ", ".join(intent["research_refs"]))
    questions = intent.get("open_questions") or []
    if questions:
        lines.append("│   open_questions:")
        lines.extend(_bullets(questions, prefix="│     "))
    lines.append("│")

    approval = intent.get("approval") or {}
    lines.append("├─ SIGNATURE")
    lines.append(f"│   snapshot: {snapshot or approval.get('snapshot', '(unsigned)')}")
    if approval:
        lines.append(
            f"│   approved_at: {approval.get('approved_at', '?')} "
            f"session={approval.get('approved_in_session', '?')}"
        )
    lines.append("│")

    first = next(iter(work_orders), None)
    if state == "planning":
        nxt = "transition --to executing"
        if first:
            nxt += f", then claim {first}"
    else:
        nxt = f"state={state}"
    lines.append("╰─ NEXT: " + nxt)
    return "\n".join(lines)
