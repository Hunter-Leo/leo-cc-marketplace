#!/usr/bin/env python3
"""Render the signed intent as a terminal map and a standalone HTML brief.

The brief is deterministic: every field comes from intent.json, run.json, the
control block, CONTEXT.md, and the run's ADRs. It is printed when a run is
signed so the human sees the whole contract before execution starts, not just
a hash. The HTML version adds the intent narrative and the recorded alignment
choices so the human can judge *why* the run exists.
"""
import html
import json
import os
import pathlib
import textwrap

import sancai_control as control  # type: ignore
import sancai_paths as paths  # type: ignore


WIDTH = 78

# Optional narrative fields. They are not required by validate_intent, but a
# goal plus acceptance commands alone rarely explains *why* the run exists.
NARRATIVE_FIELDS = (
    ("problem", "Problem"),
    ("context", "Context"),
    ("approach", "Approach"),
    ("constraints", "Constraints"),
    ("assumptions", "Assumptions"),
    ("risks", "Risks"),
    ("definition_of_done", "Definition of done"),
)


def _values(value):
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value if str(item).strip()]
    return [str(value)] if str(value).strip() else []


def _read(path, limit=200_000):
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def _glossary_rows(root, run):
    """Parse CONTEXT.md's first markdown table into (term, definition, status)."""
    text = _read(os.path.join(paths.l3_dir(root, run), "CONTEXT.md"))
    rows = []
    for line in text.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        if len(cells) < 3:
            continue
        if cells[0].lower() == "term" or set(cells[0]) <= {"-", ":", " "}:
            continue
        rows.append((cells[0], cells[1], cells[2]))
    return rows


def _adrs(root, run):
    """Return ADR markdown documents with their heading and status line."""
    directory = os.path.join(paths.decisions_dir(root, run), "adr")
    try:
        names = sorted(name for name in os.listdir(directory) if name.endswith(".md"))
    except OSError:
        return []
    docs = []
    for name in names:
        text = _read(os.path.join(directory, name))
        if not text:
            continue
        heading = next((line.lstrip("# ").strip() for line in text.splitlines() if line.startswith("#")), name)
        status = ""
        lines = text.splitlines()
        for index, line in enumerate(lines):
            if line.strip().lower() == "## status":
                for follow in lines[index + 1:]:
                    if follow.strip():
                        status = follow.strip()
                        break
                break
        docs.append({"name": name, "heading": heading, "status": status or "unknown", "text": text})
    return docs


def _alignment_resolutions(alignment):
    rows = []
    for item in alignment.get("resolutions") or []:
        if not isinstance(item, dict):
            continue
        rows.append((
            str(item.get("code") or "?"),
            str(item.get("choice") or ""),
            str(item.get("source") or "?"),
        ))
    return rows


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
    alignment_label = (intent.get("alignment") or {}).get("status", "missing")
    revision = intent.get("revision", "-")
    header = f"╭─ Sancai intent · {run} "
    lines = [
        header + "─" * max(0, WIDTH - len(header)),
        f"│ state={state}  alignment={alignment_label}  revision={revision}",
        "│",
    ]

    lines.append("├─ GOAL")
    lines.extend(_wrap(intent.get("goal", "(missing)"), prefix="│   "))
    lines.append("│")

    lines.append("├─ NON-GOALS")
    lines.extend(_bullets(intent.get("non_goals") or [], prefix="│   "))
    lines.append("│")

    lines.append("├─ INTENT")
    narrative = [(label, _values(intent.get(key))) for key, label in NARRATIVE_FIELDS if intent.get(key)]
    if not narrative:
        lines.append("│   (no narrative fields; add problem/context/approach to explain why)")
    for label, values in narrative:
        lines.append(f"│   {label}:")
        lines.extend(_bullets(values, prefix="│     "))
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
    alignment = intent.get("alignment") or {}
    lines.append("├─ ALIGNMENT")
    lines.append(
        f"│   status: {alignment.get('status', 'missing')}"
        f"  recorded={alignment.get('recorded_at', '-')}"
    )
    resolutions = _alignment_resolutions(alignment)
    if resolutions:
        for code, choice, source in resolutions:
            lines.extend(_wrap(f"[{code}] {choice}  ({source})", prefix="│   "))
    else:
        lines.append("│   resolutions: (none recorded)")
    if alignment.get("reason"):
        lines.extend(_wrap(f"deferred reason: {alignment['reason']}", prefix="│   "))
    lines.append("│")

    glossary = _glossary_rows(root, run)
    adrs = _adrs(root, run)
    if glossary or adrs:
        lines.append("├─ CONTEXT")
        if glossary:
            open_terms = sum(1 for _, _, status in glossary if status.lower() in ("open", "tbd"))
            lines.append(f"│   glossary: {len(glossary)} terms, {open_terms} open (L3-intent/CONTEXT.md)")
        if adrs:
            lines.append(f"│   decisions: {len(adrs)} ADR(s)")
            for doc in adrs:
                lines.append(f"│     {doc['heading']}  [{doc['status']}]")
        lines.append("│")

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


def _e(value):
    return html.escape("" if value is None else str(value), quote=True)


def _json_block(value):
    return _e(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def _prose(value):
    text = "\n".join(_values(value))
    blocks = [block.strip() for block in text.split("\n\n") if block.strip()]
    return "".join(
        "<p>%s</p>" % _e(block).replace("\n", "<br>") for block in blocks
    ) or '<p class="muted">(empty)</p>'


def _value_html(value):
    if isinstance(value, (list, tuple)):
        items = "".join(
            "<li>%s</li>" % _e(str(item)).replace("\n", "<br>")
            for item in value
            if str(item).strip()
        )
        return f"<ul>{items}</ul>" if items else '<p class="muted">(empty)</p>'
    return _prose(value)


def _bar(used, maximum):
    try:
        pct = max(0.0, min(100.0, (float(used) / float(maximum)) * 100.0))
    except (TypeError, ValueError, ZeroDivisionError):
        return ""
    return (
        '<div class="bar"><span style="width:%.1f%%"></span></div>' % pct
    )


def render_html(root, run, data, intent, snapshot=None):
    """Return a standalone HTML visualization of the signed intent."""
    state = data.get("state", "?")
    approval = intent.get("approval") or {}
    snapshot = snapshot or approval.get("snapshot") or "(unsigned)"
    alignment_label = (intent.get("alignment") or {}).get("status", "missing")
    revision = intent.get("revision", "-")
    ctl = control.control_of(data)
    budget = control.effective_budget(intent, ctl)
    work_orders = data.get("work_orders") or {}
    acceptance = intent.get("acceptance") or []
    selected = intent.get("requirements") or []
    owned = intent.get("owned_files") or []
    non_goals = intent.get("non_goals") or []
    questions = intent.get("open_questions") or []
    science = intent.get("science") or {}
    alignment = intent.get("alignment") or {}
    resolutions = _alignment_resolutions(alignment)
    glossary = _glossary_rows(root, run)
    adrs = _adrs(root, run)

    steps = ["planning", "executing", "integrating", "reviewing", "accepted"]
    flow = []
    for step in steps:
        classes = "step"
        if step == state:
            classes += " current"
        elif steps.index(step) < steps.index(state) if state in steps else False:
            classes += " done"
        flow.append(f'<div class="{classes}">{_e(step)}</div>')
    if state == "abandoned":
        flow.append('<div class="step abandoned">abandoned</div>')

    narrative_html = "".join(
        '<div class="field"><h3>%s</h3>%s</div>' % (_e(label), _value_html(intent.get(key)))
        for key, label in NARRATIVE_FIELDS
        if intent.get(key)
    ) or (
        '<p class="muted">No narrative fields. Add <code>problem</code>, '
        '<code>context</code>, <code>approach</code>, <code>constraints</code>, '
        '<code>assumptions</code>, <code>risks</code>, or '
        '<code>definition_of_done</code> to intent.json so the human can judge '
        'why this run exists, not only what command must pass.</p>'
    )

    alignment_status = str(alignment.get("status") or "missing")
    badge_class = alignment_status if alignment_status in ("aligned", "deferred", "needs_alignment") else "missing"
    recorded = alignment.get("recorded_at") or "-"
    session = alignment.get("session_id") or "-"
    res_by_code = {code: (choice, source) for code, choice, source in resolutions}
    alignment_rows = []
    seen = set()
    signals = alignment.get("signals") or []
    alignment_questions = alignment.get("questions") or []
    for index, code in enumerate(signals):
        code = str(code)
        seen.add(code)
        choice, source = res_by_code.get(code, ("(no resolution recorded)", "-"))
        question = alignment_questions[index] if index < len(alignment_questions) else ""
        alignment_rows.append(
            "<tr><td><code>%s</code></td><td>%s</td><td>%s</td><td><span class=\"chip\">%s</span></td></tr>"
            % (_e(code), _e(question), _e(choice), _e(source))
        )
    for code, (choice, source) in res_by_code.items():
        if code in seen:
            continue
        alignment_rows.append(
            "<tr><td><code>%s</code></td><td class=\"muted\">-</td><td>%s</td><td><span class=\"chip\">%s</span></td></tr>"
            % (_e(code), _e(choice), _e(source))
        )
    alignment_table = (
        "<table><thead><tr><th>Signal</th><th>Question asked</th><th>Human choice</th><th>Source</th></tr></thead>"
        "<tbody>%s</tbody></table>" % "".join(alignment_rows)
        if alignment_rows
        else '<p class="muted">No recorded resolutions.</p>'
    )
    alignment_meta = (
        f'<div class="meta"><span class="badge {badge_class}">{_e(alignment_status)}</span>'
        f'<span class="muted">recorded {_e(recorded)} · session {_e(session)}</span></div>'
    )
    alignment_extra = ""
    if alignment.get("answers"):
        alignment_extra += f"<h3>answers</h3><pre>{_e(alignment['answers'])}</pre>"
    if alignment.get("reason"):
        alignment_extra += f"<h3>deferred reason</h3><p>{_e(alignment['reason'])}</p>"

    glossary_html = "".join(
        "<tr><td><code>%s</code></td><td>%s</td><td><span class=\"chip\">%s</span></td></tr>"
        % (_e(term), _e(definition), _e(status))
        for term, definition, status in glossary
    )
    glossary_table = (
        "<table><thead><tr><th>Term</th><th>Definition</th><th>Status</th></tr></thead>"
        "<tbody>%s</tbody></table>" % glossary_html
        if glossary_html
        else '<p class="muted">No <code>L3-intent/CONTEXT.md</code> glossary yet. '
             'Create one with <code>sancai_intent.py glossary --write</code>.</p>'
    )

    adr_html = "".join(
        '<details><summary>%s <span class="chip">%s</span></summary><pre>%s</pre></details>'
        % (_e(doc["heading"]), _e(doc["status"]), _e(doc["text"]))
        for doc in adrs
    ) or '<p class="muted">No ADRs under <code>L3-intent/decisions/adr/</code>.</p>'

    ac_rows = "".join(
        "<tr><td><code>%s</code></td><td><code>%s</code></td><td>%s</td><td>%s</td></tr>"
        % (
            _e(ac.get("id", "?")),
            _e(ac.get("run", "")),
            _e(ac.get("expect", "")),
            _e(ac.get("check") or ("manual" if ac.get("type") == "manual" else "-")),
        )
        for ac in acceptance
    ) or '<tr><td colspan="4" class="muted">No acceptance criteria.</td></tr>'

    wo_rows = "".join(
        "<tr><td><code>%s</code></td><td>%s</td><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>"
        % (
            _e(wid),
            _e(wo.get("state", "?")),
            _e(wo.get("kind", "work")),
            _e(wo.get("req") or "-"),
            _e(", ".join(wo.get("owned_files") or []) or "-"),
            _e("reversible" if wo.get("reversible", True) else "irreversible"),
        )
        for wid, wo in work_orders.items()
    ) or '<tr><td colspan="6" class="muted">No Work Orders yet.</td></tr>'

    def chips(values, empty="none"):
        values = [str(v) for v in values if str(v).strip()]
        if not values:
            return f'<span class="muted">{_e(empty)}</span>'
        return "".join(f'<span class="chip">{_e(v)}</span>' for v in values)

    policy_rows = []
    for key in ("test_policy", "change_policy", "integration_policy"):
        if intent.get(key):
            policy_rows.append(
                f"<h3>{_e(key)}</h3><pre>{_json_block(intent[key])}</pre>"
            )

    approval_rows = [
        ("snapshot", snapshot),
        ("approved_at", approval.get("approved_at") or "-"),
        ("session", approval.get("approved_in_session") or "-"),
        ("message", approval.get("user_message") or "-"),
        ("card", approval.get("card_id") or "-"),
        ("nonce", approval.get("nonce") or "-"),
    ]

    first_wo = next(iter(work_orders), None)
    if state == "planning":
        nxt = "transition --to executing"
        if first_wo:
            nxt += f", then claim {first_wo}"
    else:
        nxt = f"state={state}"

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Sancai intent · {_e(run)}</title>
<style>
:root {{ --bg:#0b1020; --panel:#141c33; --panel2:#1b2544; --ink:#e8edff;
  --muted:#96a4cc; --line:#2b3a66; --accent:#6ea8ff; --ok:#43d9a3;
  --warn:#ffcf5c; --bad:#ff7b8a; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; padding:32px; background:
  radial-gradient(1100px 500px at 15% -10%, #23305c 0%, transparent 60%),
  radial-gradient(900px 450px at 100% 0%, #1d3b4d 0%, transparent 55%), var(--bg);
  color:var(--ink); font:15px/1.55 ui-sans-serif, -apple-system, "Segoe UI", sans-serif; }}
.wrap {{ max-width:1120px; margin:0 auto; }}
header {{ display:flex; flex-wrap:wrap; gap:16px; align-items:flex-end;
  justify-content:space-between; margin-bottom:22px; }}
h1 {{ margin:0; font-size:26px; letter-spacing:-.02em; }}
h1 span {{ color:var(--accent); }}
.sub {{ color:var(--muted); font-size:13px; }}
.flow {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; margin:18px 0 26px; }}
.step {{ padding:8px 13px; border:1px solid var(--line); border-radius:999px;
  background:rgba(20,28,51,.75); color:var(--muted); font-size:13px; }}
.step.done {{ color:var(--ok); border-color:#275a4a; }}
.step.current {{ color:#0b1020; background:var(--accent); border-color:var(--accent);
  font-weight:700; box-shadow:0 0 0 4px rgba(110,168,255,.16); }}
.step.abandoned {{ color:var(--bad); border-color:#63303c; }}
.arrow {{ color:var(--line); }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(330px, 1fr)); gap:16px; }}
.card {{ background:linear-gradient(180deg, rgba(27,37,68,.92), rgba(20,28,51,.92));
  border:1px solid var(--line); border-radius:16px; padding:18px 20px;
  box-shadow:0 10px 30px rgba(0,0,0,.18); }}
.card.wide {{ grid-column:1 / -1; }}
h2 {{ margin:0 0 12px; font-size:14px; letter-spacing:.09em; text-transform:uppercase;
  color:var(--accent); }}
h2 .count {{ color:var(--muted); font-weight:400; letter-spacing:0; text-transform:none; }}
h3 {{ margin:14px 0 6px; font-size:12px; letter-spacing:.06em; color:var(--muted);
  text-transform:uppercase; }}
p {{ margin:0 0 10px; }}
.muted {{ color:var(--muted); }}
.chip {{ display:inline-block; margin:0 6px 6px 0; padding:3px 9px; border-radius:999px;
  background:rgba(110,168,255,.12); border:1px solid rgba(110,168,255,.28);
  font:12px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; }}
code, pre {{ font-family:ui-monospace, SFMono-Regular, Menlo, monospace; }}
code {{ color:#cfe0ff; }}
pre {{ margin:6px 0 0; padding:12px; background:#0d1428; border:1px solid var(--line);
  border-radius:10px; overflow:auto; font-size:12.5px; color:#cbd8ff; }}
table {{ width:100%; border-collapse:collapse; font-size:13.5px; }}
th {{ text-align:left; color:var(--muted); font-weight:500; font-size:11.5px;
  letter-spacing:.06em; text-transform:uppercase; padding:0 10px 8px 0; }}
td {{ padding:9px 10px 9px 0; border-top:1px solid rgba(43,58,102,.7); vertical-align:top; }}
.bar {{ height:7px; border-radius:999px; background:#0d1428; border:1px solid var(--line);
  overflow:hidden; margin:5px 0 12px; }}
.bar span {{ display:block; height:100%; background:linear-gradient(90deg, var(--accent), var(--ok)); }}
.kv {{ display:grid; grid-template-columns:120px 1fr; gap:6px 14px; font-size:13px; }}
.kv dt {{ color:var(--muted); }}
.kv dd {{ margin:0; word-break:break-all; }}
.sub code {{ word-break:break-all; }}
.field {{ margin:0 0 14px; }}
.field:last-child {{ margin-bottom:0; }}
ul {{ margin:0 0 10px 18px; padding:0; }}
li {{ margin:3px 0; }}
.meta {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center; margin-bottom:12px; }}
.badge {{ display:inline-block; padding:4px 12px; border-radius:999px; font-weight:700;
  font-size:12px; letter-spacing:.04em; border:1px solid var(--line); }}
.badge.aligned {{ color:var(--ok); border-color:#275a4a; background:rgba(67,217,163,.10); }}
.badge.deferred {{ color:var(--warn); border-color:#5d4a1f; background:rgba(255,207,92,.10); }}
.badge.needs_alignment {{ color:var(--bad); border-color:#63303c; background:rgba(255,123,138,.10); }}
.badge.missing {{ color:var(--muted); }}
.next {{ margin-top:18px; padding:14px 18px; border-radius:14px;
  background:linear-gradient(90deg, rgba(110,168,255,.18), rgba(67,217,163,.12));
  border:1px solid rgba(110,168,255,.4); }}
.next strong {{ color:var(--accent); }}
details {{ margin-top:14px; }}
summary {{ cursor:pointer; color:var(--muted); font-size:12.5px; }}
footer {{ color:var(--muted); font-size:12px; margin-top:22px; }}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div>
    <h1>Sancai intent · <span>{_e(run)}</span></h1>
    <div class="sub">state={_e(state)} · alignment={_e(alignment_label)} · revision={_e(revision)}</div>
  </div>
  <div class="sub">snapshot<br><code>{_e(snapshot)}</code></div>
</header>

<div class="flow">
  {f'<span class="arrow">→</span>'.join(flow)}
</div>

<div class="grid">
  <section class="card wide">
    <h2>Goal</h2>
    <p>{_e(intent.get("goal") or "(missing)")}</p>
    <h3>Non-goals</h3>
    <p>{chips(non_goals)}</p>
  </section>

  <section class="card wide">
    <h2>Intent narrative</h2>
    {narrative_html}
  </section>

  <section class="card wide">
    <h2>Acceptance <span class="count">({len(acceptance)})</span></h2>
    <table><thead><tr><th>ID</th><th>Command</th><th>Expected</th><th>Check</th></tr></thead>
    <tbody>{ac_rows}</tbody></table>
  </section>

  <section class="card">
    <h2>Scope</h2>
    <h3>owned_files</h3>
    <p>{chips(owned)}</p>
    <h3>risk_policy_ref</h3>
    <p><code>{_e(intent.get("risk_policy_ref") or "-")}</code></p>
  </section>

  <section class="card">
    <h2>Requirements <span class="count">({len(selected)})</span></h2>
    <p>{chips(selected)}</p>
    <h3>research_refs</h3>
    <p>{chips(intent.get("research_refs") or [])}</p>
  </section>

  <section class="card wide">
    <h2>Alignment</h2>
    {alignment_meta}
    {alignment_extra}
    {alignment_table}
  </section>

  <section class="card wide">
    <h2>Work Orders <span class="count">({len(work_orders)})</span></h2>
    <table><thead><tr><th>ID</th><th>State</th><th>Kind</th><th>Req</th><th>Files</th><th>Risk</th></tr></thead>
    <tbody>{wo_rows}</tbody></table>
  </section>

  <section class="card wide">
    <h2>Glossary &amp; decisions</h2>
    <h3>terms</h3>
    {glossary_table}
    <h3>ADRs</h3>
    {adr_html}
  </section>

  <section class="card wide">
    <h2>Guardrails</h2>
    <h3>budget</h3>
    <div class="kv">
      <dt>attempts</dt><dd>{_e(ctl.get("attempts", 0))} / {_e(budget.get("max_attempts", "?"))}{_bar(ctl.get("attempts", 0), budget.get("max_attempts"))}</dd>
      <dt>human rounds</dt><dd>{_e(ctl.get("human_rounds", 0))} / {_e(budget.get("max_human_rounds", "?"))}{_bar(ctl.get("human_rounds", 0), budget.get("max_human_rounds"))}</dd>
      <dt>deadline</dt><dd>{_e(budget.get("deadline_seconds", "?"))}s from init</dd>
      <dt>science</dt><dd>{_e("required: " + ", ".join(science.get("agents") or []) if science.get("required") else "not required")}</dd>
      <dt>integration</dt><dd>{_e("required" if intent.get("integration_policy") else "not required")}</dd>
    </div>
    {''.join(policy_rows)}
    <h3>open questions</h3>
    <p>{chips(questions, "none")}</p>
  </section>

  <section class="card wide">
    <h2>Signature</h2>
    <div class="kv">
      {''.join(f'<dt>{_e(k)}</dt><dd><code>{_e(v)}</code></dd>' for k, v in approval_rows)}
    </div>
    <details><summary>Raw intent JSON</summary><pre>{_json_block(intent)}</pre></details>
  </section>
</div>

<div class="next">NEXT: <strong>{_e(nxt)}</strong></div>
<footer>Generated deterministically by sancai_brief.py · {_e(pathlib.Path(paths.l3_dir(root, run)).resolve())}</footer>
</div>
</body>
</html>
"""


def html_uri(path):
    """Return a clickable file:// URI for a generated brief."""
    return pathlib.Path(path).resolve().as_uri()


def write_html(root, run, data, intent, snapshot=None):
    """Write the intent visualization under L3-intent and return its path."""
    directory = paths.l3_dir(root, run)
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, "intent.html")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(render_html(root, run, data, intent, snapshot))
        f.write("\n")
    os.replace(tmp, path)
    return path
