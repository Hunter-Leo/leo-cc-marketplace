#!/usr/bin/env python3
"""Human-facing terminal and HTML views for Sancai.

Default command output is a readable view, not raw JSON. ``--json`` remains the
machine channel. HTML output is self-contained: inline CSS only, no CDN links.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import unicodedata

import sancai_paths as paths  # type: ignore

ICONS = {"info": "●", "caution": "▲", "strong": "▲", "error": "✕", "ok": "●", "todo": "○"}
FLOW = "L3 Human ──▶ L2 Harness ──▶ L1 Code"


def _char_width(char):
    return 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1


def _width(text):
    return sum(_char_width(char) for char in str(text))


def find_root(cwd=None):
    cur = os.path.abspath(cwd or os.getcwd())
    while True:
        if os.path.exists(os.path.join(cur, ".git")) or os.path.isdir(os.path.join(cur, ".sancai")):
            return cur
        parent = os.path.dirname(cur)
        if parent == cur:
            return os.getcwd()
        cur = parent


def _clip(text, width):
    text = " ".join(str(text).split())
    if _width(text) <= width:
        return text
    limit = max(0, width - 3)
    kept = []
    used = 0
    for char in text:
        step = _char_width(char)
        if used + step > limit:
            break
        kept.append(char)
        used += step
    return "".join(kept) + "..."


def _pad(text, width):
    return text + " " * max(0, width - _width(text))


def status_icon(value):
    return ICONS.get(str(value).lower(), "•")


def flow():
    return FLOW


def box(title, lines, width=88):
    width = max(40, min(width, 120))
    inner = width - 4
    if width < 72:
        head = f"{title}\n" + "-" * min(width, _width(title))
        return "\n".join([head] + [_clip(line, inner) if line else "" for line in lines])
    title = _clip(title, width - 5)
    top = "┌─ " + title + " " + "─" * max(0, width - _width(title) - 5) + "┐"
    body = ["│ " + _pad(_clip(line, inner), inner) + " │" for line in lines]
    bottom = "└" + "─" * (width - 2) + "┘"
    return "\n".join([top] + body + [bottom])


def section(title, lines):
    out = [title]
    out.extend("  " + str(line) for line in lines)
    return out


def table(rows, headers=()):
    rows = [list(map(str, row)) for row in rows]
    if headers:
        rows = [list(headers)] + rows
    if not rows:
        return ["(none)"]
    widths = [0] * max(len(r) for r in rows)
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], _width(cell))
    return ["  ".join(_pad(cell, widths[i]) for i, cell in enumerate(row)).rstrip() for row in rows]


def _brief_lines(brief):
    lines = []
    acceptance = brief.get("acceptance") or []
    if acceptance:
        lines.append(
            "Acceptance: "
            + ", ".join(
                f"{row.get('id')} {row.get('status')}" for row in acceptance
            )
        )
    requirements = brief.get("requirements") or []
    if requirements:
        lines.append(
            "Requirements: "
            + ", ".join(
                f"{row.get('id')} {row.get('status')}" for row in requirements
            )
        )
    work_orders = brief.get("work_orders") or []
    if work_orders:
        bits = []
        for row in work_orders:
            detail = f"{row.get('id')} {row.get('state')}"
            if row.get("gate"):
                detail += f" gate={row['gate']}"
            if row.get("verdict"):
                detail += f" verdict={row['verdict']}"
            if row.get("evidence"):
                detail += f" evidence={row['evidence']}"
            bits.append(detail)
        lines.append("Work Orders: " + "; ".join(bits))
    findings = brief.get("findings") or []
    if findings:
        lines.append(
            f"Findings: {brief.get('findings_total', len(findings))} "
            + "(" + ", ".join(
                f"{item.get('severity')} {item.get('wo') or '?'}"
                for item in findings
            ) + ")"
        )
    gaps = brief.get("gaps") or []
    if gaps:
        lines.append("Open: " + "; ".join(gaps))
    non_goals = brief.get("non_goals") or []
    if non_goals:
        lines.append("Non-goals: " + "; ".join(non_goals))
    captured = brief.get("captured") or []
    if captured:
        lines.append(
            "Captured: " + ", ".join(
                f"{item.get('id')} ({item.get('relation')})" for item in captured
            )
        )
    return lines


def _status_lines(data, include_brief=True):
    lines = [
        f"Run: {data.get('run') or '-'}    State: {data.get('state') or '-'}",
        f"Stage: {data.get('stage') or '-'}    Progress: {data.get('progress') or '-'}",
        flow(),
    ]
    claim = data.get("claim") or {}
    if claim:
        lines.append(f"Claim: {claim.get('wo') or '-'}  agent={claim.get('agent') or '-'}")
    nxt = data.get("next") or {}
    if nxt:
        lines.append(f"Next: {nxt.get('action') or '-'}  {nxt.get('detail') or ''}".rstrip())
    if data.get("open_escalations"):
        lines.append("Open escalations: " + ", ".join(map(str, data["open_escalations"])))
    brief = data.get("brief") or {}
    if include_brief and brief:
        lines.extend(_brief_lines(brief))
    adv = data.get("advisories") or {}
    if adv:
        lines.append(
            "Advisories: {total} (info {info} / caution {caution} / strong {strong}; "
            "would have blocked {would_have_blocked})".format(
                total=adv.get("total", 0),
                info=adv.get("info", 0),
                caution=adv.get("caution", 0),
                strong=adv.get("strong", 0),
                would_have_blocked=adv.get("would_have_blocked", 0),
            )
        )
    return lines


def _html_table(headers, rows):
    out = ["<table><tr>"]
    out.extend(f"<th>{html.escape(str(h))}</th>" for h in headers)
    out.append("</tr>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{html.escape(str(cell))}</td>" for cell in row)
        out.append("</tr>")
    out.append("</table>")
    return "".join(out)


def _brief_html(brief):
    parts = []
    acceptance = brief.get("acceptance") or []
    if acceptance:
        parts.append("<h2>Acceptance checks</h2>")
        parts.append(_html_table(
            ("ID", "Status", "Command", "Evidence"),
            [
                (
                    row.get("id") or "-",
                    row.get("status") or "-",
                    row.get("command") or "-",
                    row.get("evidence") or "-",
                )
                for row in acceptance
            ],
        ))
    requirements = brief.get("requirements") or []
    if requirements:
        parts.append("<h2>Requirements</h2>")
        parts.append(_html_table(
            ("REQ", "Status", "Work Orders"),
            [
                (
                    row.get("id") or "-",
                    row.get("status") or "-",
                    ", ".join(
                        f"{wo.get('id')} ({wo.get('state')})"
                        for wo in row.get("wos") or []
                    ) or "-",
                )
                for row in requirements
            ],
        ))
    work_orders = brief.get("work_orders") or []
    if work_orders:
        parts.append("<h2>Work Orders</h2>")
        parts.append(_html_table(
            ("WO", "State", "Gate", "Verdict", "Evidence"),
            [
                (
                    row.get("id") or "-",
                    row.get("state") or "-",
                    row.get("gate") or "-",
                    row.get("verdict") or "-",
                    row.get("evidence") or "-",
                )
                for row in work_orders
            ],
        ))
    findings = brief.get("findings") or []
    if findings:
        parts.append("<h2>Findings</h2>")
        parts.append(_html_table(
            ("Severity", "WO", "Summary"),
            [
                (
                    item.get("severity") or "unknown",
                    item.get("wo") or "-",
                    item.get("summary") or "(no summary)",
                )
                for item in findings
            ],
        ))
        total = brief.get("findings_total", len(findings))
        if total > len(findings):
            parts.append(f"<p>… {total - len(findings)} more</p>")
    gaps = brief.get("gaps") or []
    if gaps:
        parts.append("<h2>Still open</h2><ul>")
        parts.extend(f"<li>{html.escape(str(item))}</li>" for item in gaps)
        parts.append("</ul>")
    non_goals = brief.get("non_goals") or []
    if non_goals:
        parts.append("<h2>Non-goals</h2><ul>")
        parts.extend(f"<li>{html.escape(str(item))}</li>" for item in non_goals)
        parts.append("</ul>")
    captured = brief.get("captured") or []
    if captured:
        parts.append("<h2>Captured out of scope</h2><ul>")
        parts.extend(
            f"<li>{html.escape(str(item.get('id')))} "
            f"({html.escape(str(item.get('relation') or '-'))})</li>"
            for item in captured
        )
        parts.append("</ul>")
    return "".join(parts)


def _advisory_lines(rows):
    if not rows:
        return ["No advisories recorded for this run."]
    lines = []
    for row in rows:
        icon = status_icon(row.get("level"))
        reason = row.get("reason") or ""
        policy = row.get("policy_id") or ""
        lines.append(f"{icon} {row.get('level') or 'info':8} {policy}  {reason}")
        if row.get("command"):
            lines.append(f"  command: {row['command']}")
        elif row.get("path"):
            lines.append(f"  path: {row['path']}")
        if row.get("would_have_blocked"):
            lines.append("  old policy would have blocked this; it was allowed and recorded.")
    return lines


def _error_lines(data):
    problem = data.get("problem") or data.get("message") or "Unknown problem"
    why = data.get("why") or "The harness could not safely interpret the current state."
    nxt = data.get("next") or "Inspect the paths above, then retry with --force."
    lines = []
    lines.extend(section("What happened", [problem]))
    lines.append("")
    lines.extend(section("Why it matters", [why]))
    lines.append("")
    lines.extend(section("Next", [nxt]))
    if data.get("details"):
        lines.append("")
        lines.extend(section("Details", list(data["details"])))
    return lines


def _requirement_rows(data):
    rows = []
    requirements = data.get("requirements") or {}
    if isinstance(requirements, dict):
        requirements = list(requirements.values())
    for item in requirements:
        rows.append([
            item.get("id", "-"),
            item.get("status", "-"),
            item.get("priority", "-"),
            item.get("title", "-"),
        ])
    backlog = data.get("backlog") or {}
    if isinstance(backlog, dict):
        backlog = list(backlog.values())
    for item in backlog:
        rows.append([
            item.get("id", "-"),
            item.get("status", "-"),
            item.get("priority", "-"),
            item.get("title", "-"),
        ])
    return rows


def render_terminal(kind, data, width=88):
    kind = kind or "status"
    if kind == "intent":
        try:
            import sancai_brief  # type: ignore
            payload = data.get("data") if isinstance(data, dict) else None
            return sancai_brief.render(
                data.get("root"),
                data.get("run"),
                payload or data or {},
                data.get("intent") or {},
            )
        except Exception:
            data = dict(data or {})
    if kind == "card":
        try:
            import sancai_card  # type: ignore
            return sancai_card.render(data)
        except Exception:
            pass
    if kind == "status":
        return box("Sancai · status", _status_lines(data or {}), width)
    if kind == "advisory":
        rows = data.get("events", data) if isinstance(data, dict) else data
        return box("Sancai · advisories", _advisory_lines(rows or []), width)
    if kind == "error":
        return box("Sancai · needs attention", _error_lines(data or {}), width)
    if kind == "requirements":
        rows = _requirement_rows(data or {})
        lines = ["REQ / TODO ledger", ""] + table(rows, ("ID", "STATUS", "PRIORITY", "TITLE"))
        return box("Sancai · requirements", lines, width)
    lines = [f"{key}: {value}" for key, value in sorted((data or {}).items())]
    return box(f"Sancai · {kind}", lines or ["(no data)"], width)


def render_html(kind, data):
    kind = kind or "status"
    if kind == "intent":
        try:
            import sancai_brief  # type: ignore
            payload = data.get("data") if isinstance(data, dict) else None
            return sancai_brief.render_html(
                data.get("root"),
                data.get("run"),
                payload or data or {},
                data.get("intent") or {},
            )
        except Exception:
            pass
    title = f"Sancai · {kind}"
    if kind == "card":
        try:
            import sancai_card  # type: ignore
            body = "<pre>" + html.escape(sancai_card.render(data or {})) + "</pre>"
        except Exception:
            body = "<h2>Card</h2><p>Card view unavailable.</p>"
    elif kind == "status":
        brief = (data or {}).get("brief") or {}
        body = "<h2>Status</h2><ul>" + "".join(
            f"<li>{html.escape(line)}</li>"
            for line in _status_lines(data or {}, include_brief=False)
        ) + "</ul>" + _brief_html(brief)
    elif kind == "advisory":
        rows = data.get("events", data) if isinstance(data, dict) else data
        body = "<h2>Advisories</h2><ul>" + "".join(
            f"<li><span class='lv {html.escape(str(row.get('level')))}'>"
            f"{html.escape(str(row.get('level')))}</span> "
            f"{html.escape(str(row.get('policy_id') or ''))}: "
            f"{html.escape(str(row.get('reason') or ''))}</li>"
            for row in (rows or [])
        ) + "</ul>"
    elif kind == "error":
        body = "<h2>Needs attention</h2>" + "".join(
            f"<p>{html.escape(str(value))}</p>" for value in _error_lines(data or {}) if value
        )
    elif kind == "requirements":
        rows = _requirement_rows(data or {})
        body = "<h2>REQ / TODO ledger</h2><table><tr><th>ID</th><th>Status</th><th>Priority</th><th>Title</th></tr>"
        body += "".join("<tr>" + "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row) + "</tr>" for row in rows)
        body += "</table>"
    else:
        body = "<h2>" + html.escape(kind) + "</h2><dl>" + "".join(
            f"<dt>{html.escape(str(k))}</dt><dd>{html.escape(str(v))}</dd>"
            for k, v in sorted((data or {}).items())
        ) + "</dl>"
    return (
        "<!doctype html><html><head><meta charset='utf-8'>"
        f"<title>{html.escape(title)}</title>"
        "<style>"
        "body{font:15px/1.55 -apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;"
        "max-width:920px;margin:32px auto;padding:0 20px;color:#1d232a;background:#fbfcfd}"
        "h1{font-size:22px;margin:0 0 18px}h2{font-size:17px;margin:24px 0 8px}"
        "ul{padding-left:20px}li{margin:6px 0}table{border-collapse:collapse;width:100%}"
        "th,td{border-bottom:1px solid #dde3e9;padding:7px 8px;text-align:left;vertical-align:top}"
        "th{background:#f0f4f8}.lv{font-weight:600}.info{color:#246b45}"
        "pre{background:#f4f7fa;border:1px solid #dde3e9;padding:12px;overflow:auto}"
        ".caution{color:#8a5a00}.strong{color:#a12a2a}.error{color:#8b1d1d}"
        "</style></head><body><h1>" + html.escape(title) + "</h1>" + body + "</body></html>"
    )


def write_html(kind, data, path):
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(render_html(kind, data))
    return path


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            return json.load(handle)
    except (OSError, json.JSONDecodeError):
        return {}


def _load(kind, root, run):
    if kind == "status":
        from sancai_graph import status_object  # type: ignore
        return status_object(root, run) or {}
    if kind == "advisory":
        import sancai_advisory  # type: ignore
        rows = sancai_advisory.events(root, run)
        if run:
            rows += sancai_advisory.events(root, None)
            rows.sort(key=lambda row: str(row.get("ts") or ""))
        return {"events": rows}
    if kind == "requirements":
        return {
            "requirements": _read_json(paths.requirements_path(root)).get("requirements", {}),
            "backlog": _read_json(paths.backlog_path(root)).get("items", {}),
        }
    if kind == "intent":
        return {
            "root": root,
            "run": run,
            "data": _read_json(paths.run_path(root, run)),
            "intent": _read_json(paths.intent_path(root, run)),
        }
    if kind == "card":
        directory = paths.cards_dir(root, run)
        try:
            files = sorted(
                (os.path.join(directory, name) for name in os.listdir(directory)
                 if name.endswith(".json")),
                key=os.path.getmtime,
                reverse=True,
            )
        except OSError:
            return {}
        return _read_json(files[0]) if files else {}
    return {}


def _active_run(root):
    path = paths.active_path(root)
    try:
        raw = open(path, encoding="utf-8").read().strip()
    except OSError:
        return None
    if not raw:
        return None
    try:
        data = json.loads(raw)
        if isinstance(data, dict) and data.get("run"):
            return data["run"]
    except json.JSONDecodeError:
        pass
    return raw


def main():
    parser = argparse.ArgumentParser(description="Sancai human views")
    sub = parser.add_subparsers(dest="cmd", required=True)

    show = sub.add_parser("show", help="print a terminal view")
    show.add_argument("--kind", required=True)
    show.add_argument("--run")
    show.add_argument("--limit", type=int, default=20)
    show.add_argument("--width", type=int, default=88)
    show.add_argument("--json", action="store_true", help="machine output")

    page = sub.add_parser("html", help="write a self-contained HTML view")
    page.add_argument("--kind", required=True)
    page.add_argument("--run")
    page.add_argument("--out", required=True)
    page.add_argument("--limit", type=int, default=20)
    page.add_argument("--width", type=int, default=88)

    args = parser.parse_args()
    root = find_root()
    run = args.run or _active_run(root)
    data = _load(args.kind, root, run)
    if args.kind == "advisory":
        data = {"events": (data.get("events") or [])[-max(1, args.limit):]}
    if args.cmd == "html":
        path = write_html(args.kind, data, args.out)
        print(f"file://{path}")
        return
    if args.json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    print(render_terminal(args.kind, data, args.width))


if __name__ == "__main__":
    main()
