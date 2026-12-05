"""Read-only facts shared by accept cards and status briefs.

The functions here answer the questions a human asks before approving or
accepting a run: did every acceptance check pass, which evidence file backs it,
which requirement is covered, what did the verifier find, and what is still
missing. They only read files under .sancai/runs/<run>; they never write state.
"""

import hashlib
import json
import os

import sancai_paths as paths


SEVERITY_RANK = {"blocker": 0, "critical": 0, "major": 1, "minor": 2, "info": 3}
BLOCKING = {"blocker", "critical"}
OPEN_STATES = {"verified", "merged"}


def _load(path):
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _file_sha(path):
    try:
        with open(path, "rb") as f:
            return hashlib.sha256(f.read()).hexdigest()
    except OSError:
        return ""


def _rel(root, path):
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return path


def _work_orders(graph):
    return {
        node.get("id"): node
        for node in graph.get("nodes", [])
        if node.get("type") == "work_order" and node.get("id")
    }


def _gates(graph):
    return {
        node.get("wo"): node
        for node in graph.get("nodes", [])
        if node.get("type") == "gate" and node.get("wo")
    }


def _verdicts(graph):
    return {
        node.get("wo"): node
        for node in graph.get("nodes", [])
        if node.get("type") == "verdict" and node.get("wo")
    }


def _open_escalations(graph):
    return [
        node for node in graph.get("nodes", [])
        if node.get("type") == "escalation" and node.get("status") == "open"
    ]


def evidence_by_wo(root, run):
    """Map work_order -> evidence file facts, newest first per work order."""
    directory = paths.evidence_dir(root, run)
    found = {}
    if not os.path.isdir(directory):
        return found
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".json"):
            continue
        path = os.path.join(directory, name)
        data = _load(path)
        if data is None:
            continue
        wo = data.get("work_order") or (
            name[:-5] if name.startswith("WO-") else ""
        )
        if not wo:
            continue
        item = {
            "wo": wo,
            "path": _rel(root, path),
            "file_sha": _file_sha(path),
            "data": data,
        }
        current = found.get(wo)
        if current is None or (data.get("collected_at") or "") >= (
            current["data"].get("collected_at") or ""
        ):
            found[wo] = item
    return found


def _preferred_evidence(root, run, graph):
    """Verified work orders first, then newest evidence."""
    evidence = evidence_by_wo(root, run)
    states = _work_orders(graph)
    verified = []
    other = []
    for item in evidence.values():
        state = (states.get(item["wo"]) or {}).get("state")
        if state in OPEN_STATES:
            verified.append(item)
        else:
            other.append(item)
    other.sort(key=lambda item: item["data"].get("collected_at") or "", reverse=True)
    return verified + other


def acceptance_rows(root, run, graph):
    """One row per intent acceptance check, backed by the preferred evidence."""
    intent = graph.get("intent") or {}
    checks = intent.get("acceptance_checks") or []
    evidence = _preferred_evidence(root, run, graph)
    by_id = {}
    for item in evidence:
        for check in item["data"].get("checks") or []:
            if not isinstance(check, dict):
                continue
            check_id = check.get("id")
            if check_id and check_id not in by_id:
                by_id[check_id] = (item, check)

    rows = []
    for ac in checks:
        ac_id = ac.get("id")
        item, check = by_id.get(ac_id, (None, None))
        passed = check.get("passed") if check else None
        if passed is True:
            status = "passed"
        elif passed is False:
            status = "failed"
        elif item is not None:
            status = "unknown"
        else:
            status = "not_run"
        rows.append({
            "id": ac_id,
            "status": status,
            "command": (check or {}).get("command") or ac.get("run") or "",
            "expected": (check or {}).get("expected") or ac.get("expect") or "",
            "exit_code": (check or {}).get("exit_code"),
            "detail": (check or {}).get("detail") or "",
            "evidence": item["path"] if item else "",
            "evidence_sha": item["file_sha"] if item else "",
            "collected_at": (item["data"].get("collected_at") if item else "") or "",
            "wo": item["wo"] if item else "",
        })
    return rows


def requirement_rows(graph):
    """Map selected intent requirements to the work orders that claim them."""
    intent = graph.get("intent") or {}
    selected = intent.get("requirements") or []
    by_req = {}
    for wo_id, node in sorted(_work_orders(graph).items()):
        req = node.get("req")
        if req:
            by_req.setdefault(req, []).append({
                "id": wo_id,
                "state": node.get("state") or "unknown",
            })
    rows = []
    for req in selected:
        wos = by_req.get(req, [])
        if any(wo["state"] in OPEN_STATES for wo in wos):
            status = "covered"
        elif wos:
            status = "partial"
        else:
            status = "uncovered"
        rows.append({"id": req, "status": status, "wos": wos})
    return rows


def work_order_rows(root, run, graph):
    evidence = evidence_by_wo(root, run)
    gates = _gates(graph)
    verdicts = _verdicts(graph)
    rows = []
    for wo_id, node in sorted(_work_orders(graph).items()):
        item = evidence.get(wo_id)
        gate = gates.get(wo_id) or {}
        verdict = verdicts.get(wo_id) or {}
        rows.append({
            "id": wo_id,
            "state": node.get("state") or "unknown",
            "req": node.get("req") or "",
            "gate": gate.get("result") or "",
            "verdict": verdict.get("verdict") or "",
            "findings": verdict.get("findings", 0),
            "evidence": item["path"] if item else "",
            "evidence_sha": item["file_sha"] if item else "",
        })
    return rows


def findings(root, run):
    """All verifier findings, in verdict order, with the work order attached."""
    directory = paths.verdicts_dir(root, run)
    result = []
    if not os.path.isdir(directory):
        return result
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".json"):
            continue
        verdict = _load(os.path.join(directory, name))
        if verdict is None:
            continue
        wo = verdict.get("work_order") or (
            name[:-5] if name.startswith("WO-") else ""
        )
        for item in verdict.get("findings") or []:
            if not isinstance(item, dict):
                item = {"summary": str(item)}
            row = dict(item)
            row["wo"] = wo
            row["severity"] = str(row.get("severity") or "unknown").lower()
            row["summary"] = (
                row.get("summary")
                or row.get("evidence")
                or row.get("fix")
                or "(no summary)"
            )
            result.append(row)
    result.sort(key=lambda f: (SEVERITY_RANK.get(f.get("severity"), 9), f.get("wo") or ""))
    return result


def gaps(acceptance, requirements, work_orders, findings_list, escalations=()):
    result = []
    for row in acceptance:
        if row["status"] != "passed":
            result.append(f"{row['id']} {row['status']}")
    for req in requirements:
        if req["status"] != "covered":
            result.append(f"{req['id']} {req['status']}")
    for wo in work_orders:
        if wo["state"] not in OPEN_STATES:
            result.append(f"{wo['id']} is {wo['state']}")
        if not wo["gate"]:
            result.append(f"{wo['id']} has no gate result")
        elif wo["gate"] != "verified":
            result.append(f"{wo['id']} gate is {wo['gate']}")
        if not wo["verdict"]:
            result.append(f"{wo['id']} has no verifier verdict")
        elif wo["verdict"] != "pass":
            result.append(f"{wo['id']} verdict is {wo['verdict']}")
        if not wo["evidence"]:
            result.append(f"{wo['id']} has no G0 evidence")
    for esc in escalations:
        result.append(f"{esc.get('id') or 'escalation'} is {esc.get('status') or 'open'}")
    for item in findings_list:
        if item.get("severity") in BLOCKING:
            result.append(
                f"{item.get('severity')} finding in {item.get('wo') or '?'}: "
                f"{item.get('summary')}"
            )
    return result


def non_goals(graph):
    return list((graph.get("intent") or {}).get("non_goals") or [])


def accept_facts(root, run, graph):
    acceptance = acceptance_rows(root, run, graph)
    requirements = requirement_rows(graph)
    work_orders = work_order_rows(root, run, graph)
    findings_list = findings(root, run)
    return {
        "acceptance": acceptance,
        "requirements": requirements,
        "work_orders": work_orders,
        "findings": findings_list[:10],
        "findings_total": len(findings_list),
        "non_goals": non_goals(graph),
        "gaps": gaps(
            acceptance, requirements, work_orders, findings_list,
            _open_escalations(graph),
        ),
    }


def status_brief(root, run, graph):
    acceptance = acceptance_rows(root, run, graph)
    requirements = requirement_rows(graph)
    work_orders = work_order_rows(root, run, graph)
    findings_list = findings(root, run)
    return {
        "acceptance": acceptance,
        "requirements": requirements,
        "work_orders": work_orders,
        "findings": findings_list[:5],
        "findings_total": len(findings_list),
        "non_goals": non_goals(graph),
        "gaps": gaps(
            acceptance, requirements, work_orders, findings_list,
            _open_escalations(graph),
        ),
        "captured": list(graph.get("captured_todos") or []),
    }
