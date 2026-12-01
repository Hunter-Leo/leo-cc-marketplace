#!/usr/bin/env python3
"""Render the complete signed intent as a terminal diagram.

The brief is deterministic: every field comes from intent.json, run.json, and
the control block. It is printed when a run is signed so the human sees the
whole contract before execution starts, not just a hash.
"""
import html
import json
import os
import pathlib
import textwrap

import sancai_control as control  # type: ignore
import sancai_integration as integration  # type: ignore
import sancai_paths as paths  # type: ignore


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


def _e(value):
    return html.escape("" if value is None else str(value), quote=True)


def _json_block(value):
    return _e(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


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
    alignment = (intent.get("alignment") or {}).get("status", "missing")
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
    <div class="sub">state={_e(state)} · alignment={_e(alignment)} · revision={_e(revision)}</div>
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
    <h2>Work Orders <span class="count">({len(work_orders)})</span></h2>
    <table><thead><tr><th>ID</th><th>State</th><th>Kind</th><th>Req</th><th>Files</th><th>Risk</th></tr></thead>
    <tbody>{wo_rows}</tbody></table>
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
