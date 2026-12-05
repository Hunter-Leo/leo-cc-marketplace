#!/usr/bin/env python3
"""Run G0 + G3 and write a gate verdict.

usage:
  sancai_gate.py --run 001-x --wo WO-001 [--apply]
"""
import argparse
import datetime
import hashlib
import json
import os

import sancai_paths as paths  # type: ignore
import sancai_change as change  # type: ignore  # noqa: E402
import sancai_control as control  # type: ignore  # noqa: E402
import sancai_integration as integration  # type: ignore  # noqa: E402
import sancai_science as science  # type: ignore  # noqa: E402

import subprocess
import time
import sys

os.umask(0o077)

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from sancai_state import (  # type: ignore  # noqa: E402
    append_event, require_signed_intent, validate_id, validate_intent, write_active,
)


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


def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, path)


def evidence_sha(evidence):
    stable = {k: v for k, v in evidence.items() if k not in ("collected_at", "ts")}
    return hashlib.sha256(
        json.dumps(stable, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def validate_verifier(v, run_data, evidence, root=None, run=None):
    problems = []
    if not v:
        problems.append("no verifier verdict")
        return problems
    if v.get("verdict") not in ("pass", "fail"):
        problems.append("verifier verdict must be pass or fail")
    if not v.get("session_id"):
        problems.append("missing verifier session_id")
    if not v.get("context_id"):
        problems.append("missing verifier context_id")
    executor_context = run_data.get("executor_context_id") or run_data.get("session_id")
    if executor_context and v.get("context_id") == executor_context:
        problems.append("verifier context_id equals the executor context")
    claim_context = (run_data.get("claim") or {}).get("context_id")
    if claim_context and v.get("context_id") == claim_context:
        problems.append("verifier context_id equals the claimed executor context")
    if not v.get("prompt_hash"):
        problems.append("missing verifier prompt_hash")
    if not v.get("verifier_token") and os.environ.get("SANCAI_ALLOW_UNATTESTED_VERDICT") != "1":
        problems.append("missing verifier token id")
    if v.get("verifier_token") and root and run:
        token_path = os.path.join(
            paths.l2_dir(root, run), "verifier", f"{v['verifier_token']}.json"
        )
        try:
            token = load(token_path)
        except (OSError, ValueError):
            problems.append("verifier token file is missing or unreadable")
        else:
            payload = token.get("payload") or {}
            if not token.get("used_at"):
                problems.append("verifier token was never consumed")
            if payload.get("run") != run or payload.get("wo") != v.get("work_order"):
                problems.append("verifier token does not match this run/work order")
            if payload.get("evidence_sha") != v.get("evidence_sha"):
                problems.append("verifier token does not match the verdict evidence")
    if v.get("tools") != "read_only":
        problems.append("verifier tools must be read_only")
    if v.get("saw_executor_reasoning") is not False:
        problems.append("verifier must not read executor reasoning")
    if not v.get("evidence_sha"):
        problems.append("missing verifier evidence_sha")
    elif evidence is not None and v.get("evidence_sha") != evidence_sha(evidence):
        problems.append("verifier evidence_sha does not match the current evidence")
    if v.get("written_at"):
        collected = None
        if evidence:
            collected = evidence.get("collected_at") or evidence.get("ts")
        if collected and v["written_at"] < collected:
            problems.append("verifier verdict was written before the evidence was collected")
    return problems


def _file_sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def validate_attestation(root, run, wo, verdict):
    if os.environ.get("SANCAI_ALLOW_UNATTESTED_VERDICT") == "1":
        return []
    path = os.path.join(paths.l2_dir(root, run), "verifier", f"{wo}.attest.json")
    if not os.path.isfile(path):
        return ["missing verifier stop attestation"]
    try:
        attest = load(path)
    except (OSError, ValueError):
        return ["unreadable verifier stop attestation"]
    problems = []
    if attest.get("run") != run or attest.get("wo") != wo:
        problems.append("verifier attestation does not match this run/work order")
    if "verifier" not in str(attest.get("agent_type", "")).lower():
        problems.append("verifier attestation is not from a verifier subagent")
    verdict_path = os.path.join(paths.verdicts_dir(root, run), f"{wo}.json")
    if os.path.isfile(verdict_path):
        if attest.get("verdict_sha") != _file_sha(verdict_path):
            problems.append("verifier attestation does not match the current verdict")
    else:
        problems.append("verifier verdict missing at attestation check")
    if attest.get("evidence_sha") != verdict.get("evidence_sha"):
        problems.append("verifier attestation does not match the verdict evidence")
    transcript = attest.get("transcript")
    transcript_kind = attest.get("transcript_kind") or "session"
    if transcript_kind not in ("agent", "session"):
        problems.append("verifier attestation has an invalid transcript_kind")
    elif transcript and os.path.isfile(str(transcript)):
        if transcript_kind == "agent" and _file_sha(str(transcript)) != attest.get("transcript_sha"):
            problems.append("verifier transcript changed after attestation")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True)
    ap.add_argument("--wo", required=True)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    root = find_root()
    validate_id(args.run, "run id")
    validate_id(args.wo, "work order id")
    run_path = paths.run_path(root, args.run)
    run_data = load(run_path)
    if args.wo not in (run_data.get("work_orders") or {}):
        sys.exit(f"unknown work order: {args.wo}")
    ctl = control.control_of(run_data)
    if ctl.get("status") == "paused":
        sys.exit(f"run is paused: {ctl.get('reason') or 'budget exhausted'}")

    intent_path = paths.intent_path(root, args.run, run_data)
    evidence_path = os.path.join(paths.evidence_dir(root, args.run), f"{args.wo}.json")
    verifier_path = os.path.join(paths.verdicts_dir(root, args.run), f"{args.wo}.json")

    # G0 preflight: the signed intent and any existing expected-change freeze
    # must still match before deterministic checks are allowed to run.
    pre_problems = []
    intent = load(intent_path) if os.path.isfile(intent_path) else {}
    if not intent:
        pre_problems.append("intent is missing")
    else:
        try:
            validate_intent(intent, root, args.run)
            require_signed_intent(args.run, intent)
        except SystemExit as exc:
            pre_problems.append(str(exc))
        try:
            frozen_pre = change.check_frozen_manifest(root, args.run, args.wo, require=False)
        except change.ChangeError as exc:
            pre_problems.append(f"expected-change policy: {exc}")
        else:
            if not frozen_pre["ok"]:
                pre_problems.append(frozen_pre["reason"] or "expected-change freeze is invalid")

    proc = None
    post_problems = []
    evidence = load(evidence_path) if os.path.isfile(evidence_path) else None
    evidence_before_sha = evidence_sha(evidence) if evidence else None
    if not pre_problems:
        started = time.time()
        proc = subprocess.run(
            [sys.executable, os.path.join(HERE, "sancai_check_ac.py"), "--run", args.run, "--wo", args.wo],
            cwd=root, capture_output=True, text=True,
        )
        evidence = load(evidence_path) if os.path.isfile(evidence_path) else None
        # A crashed or killed G0 must not leave stale success evidence behind.
        if evidence is not None and os.path.getmtime(evidence_path) < started - 2:
            post_problems.append("G0 did not refresh evidence during this run")
        if proc.returncode not in (0, 1):
            post_problems.append(
                f"G0 harness exited unexpectedly ({proc.returncode}): "
                + (proc.stderr or proc.stdout or "").strip()[-500:]
            )
        elif proc.returncode == 1 and evidence is not None and evidence.get("success"):
            post_problems.append("G0 reported failure but evidence claims success")
        if evidence is not None and (
            evidence.get("run") != args.run or evidence.get("work_order") != args.wo
        ):
            post_problems.append("G0 evidence belongs to another run/work order")

    evidence_after_sha = evidence_sha(evidence) if evidence else None
    evidence_changed = bool(
        not pre_problems
        and evidence_before_sha
        and evidence_after_sha
        and evidence_before_sha != evidence_after_sha
    )
    if evidence_changed:
        post_problems.append(
            "G0 evidence changed during gate; re-run G0 and re-verify before accepting"
        )

    if not pre_problems:
        intent = load(intent_path)
        try:
            validate_intent(intent, root, args.run)
            require_signed_intent(args.run, intent)
        except SystemExit as exc:
            post_problems.append("intent changed during G0: " + str(exc))
        try:
            frozen_post = change.check_frozen_manifest(root, args.run, args.wo, require=True)
        except change.ChangeError as exc:
            post_problems.append(f"expected-change policy: {exc}")
        else:
            if not frozen_post["ok"]:
                post_problems.append(frozen_post["reason"] or "expected-change freeze is invalid")
            elif frozen_post.get("required") and evidence is not None:
                expected_manifest = "sha256:" + frozen_post["sha"] if frozen_post.get("sha") else None
                if evidence.get("expected_change_manifest_sha") != expected_manifest:
                    post_problems.append("evidence expected-change manifest hash drift")
                post_problems.extend(
                    change.expected_change_drift(
                        evidence.get("expected_changes") or [],
                        frozen_post.get("manifest"),
                    )
                )
        if evidence is None:
            post_problems.append("G0 evidence is missing")
        else:
            integrity = evidence.get("integrity_violations") or []
            if integrity:
                post_problems.append(
                    "expected-change integrity: " + "; ".join(str(item) for item in integrity)
                )
    problems = pre_problems + post_problems

    # G3: independent verifier verdict.
    verifier = load(verifier_path) if os.path.isfile(verifier_path) else None
    if evidence is None:
        verifier_problems = ["no G0 evidence for verifier"]
    else:
        verifier_problems = validate_verifier(verifier, run_data, evidence, root, args.run)
    if verifier:
        verifier_problems += validate_attestation(root, args.run, args.wo, verifier)
    problems += verifier_problems

    intent = load(intent_path) if os.path.isfile(intent_path) else {}
    budget = control.effective_budget(intent, ctl)
    deadline = control.deadline_reason(ctl, budget)
    if deadline:
        control.pause(ctl, deadline)
        problems.append(deadline)
        append_event(root, args.run, "budget_exhausted", {"reason": deadline})
    fp = control.fingerprint(root, args.run, run_data, intent)
    if control.observe_progress(ctl, fp, budget["max_attempts"]):
        reason = "no-progress lease exhausted"
        control.pause(ctl, reason)
        problems.append(reason)
        append_event(root, args.run, "budget_exhausted", {"reason": reason})
    save(run_path, run_data)

    science_required = bool(science.required(intent))
    ec_ids = None
    if evidence is not None:
        if evidence.get("science_required"):
            science_required = True
        if evidence.get("expected_changes"):
            ec_ids = [item.get("id") for item in evidence["expected_changes"] if item.get("id")]
    science_status = science.audit_status(
        root, args.run, args.wo, intent, required_override=science_required, ec_ids=ec_ids,
    )
    science_fail = (
        science_status.get("required")
        and science_status.get("verdict") == "fail"
    )
    if science_status.get("required") and not science_status.get("ok") and not science_fail:
        problems.append(
            "science audit: "
            + (science_status.get("reason") or science_status.get("verdict") or "not passed")
        )
    blockers = []
    if verifier:
        blockers = [
            f for f in verifier.get("findings", [])
            if f.get("severity") in ("blocker", "critical")
        ]

    if problems:
        result = "blocked"
        reasons = problems
    elif not evidence or not evidence.get("success"):
        result = "changes_requested"
        reasons = ["G0 acceptance checks failed"]
    elif science_fail:
        result = "changes_requested"
        reasons = ["science audit failed"]
    elif blockers:
        result = "changes_requested"
        reasons = [f"blocking findings: {blockers}"]
    elif verifier is not None and verifier.get("verdict") == "pass":
        result = "verified"
        reasons = []
    else:
        result = "changes_requested"
        reasons = ["verifier failed"]

    gate = {
        "run": args.run,
        "work_order": args.wo,
        "result": result,
        "reasons": reasons,
        "g0_exit_code": proc.returncode if proc is not None else None,
        "evidence": os.path.relpath(evidence_path, root) if evidence else None,
        "verifier": os.path.relpath(verifier_path, root) if verifier else None,
        "evidence_before_sha": evidence_before_sha,
        "evidence_after_sha": evidence_after_sha,
        "evidence_changed_during_gate": evidence_changed,
        "evidence_sha": evidence_sha(evidence) if evidence else None,
        "evidence_file_sha": _file_sha(evidence_path) if os.path.isfile(evidence_path) else None,
        "verdict_file_sha": _file_sha(verifier_path) if os.path.isfile(verifier_path) else None,
        "head": integration.head(root),
        "worktree_sha": integration.worktree_sha(root),
        "ts": now(),
    }
    gate_path = os.path.join(paths.gates_dir(root, args.run), f"{args.wo}.json")
    existing_gate = load(gate_path) if os.path.isfile(gate_path) else None
    if (
        existing_gate
        and existing_gate.get("result") == "verified"
        and result != "verified"
    ):
        sys.exit(
            f"refusing to overwrite the verified gate for {args.wo} with {result}; "
            "reopen the work order first"
        )

    wo = None
    if args.apply and ctl.get("status") == "paused":
        sys.exit(f"run is paused: {ctl.get('reason') or 'budget exhausted'}")

    if args.apply and run_data.get("state") in ("accepted", "abandoned"):
        sys.exit(
            f"cannot apply a gate result to a {run_data['state']} run"
        )

    if args.apply and args.wo in run_data.get("work_orders", {}):
        wo = run_data["work_orders"][args.wo]
        if result in ("verified", "changes_requested") and wo["state"] != "for_review":
            sys.exit(
                f"{args.wo} is {wo['state']}; a gate result can only apply to "
                "a for_review work order"
            )
        if result == "blocked" and wo["state"] in ("verified", "merged"):
            sys.exit(
                f"refusing to downgrade {wo['state']} work order {args.wo} to blocked"
            )

    save(gate_path, gate)
    append_event(root, args.run, "gate_result", {
        "wo": args.wo,
        "result": result,
        "reasons": reasons,
    })
    print(json.dumps(gate, ensure_ascii=False, indent=2))

    if wo is not None:
        if result == "verified":
            wo["state"] = "verified"
            if evidence and evidence.get("expected_changes"):
                wo["expected_change"] = True
                wo["expected_changes"] = [
                    item.get("id") for item in evidence["expected_changes"] if item.get("id")
                ]
        elif result == "changes_requested":
            wo["state"] = "changes_requested"
        elif result == "blocked":
            wo["state"] = "blocked"
        claim = run_data.get("claim") or {}
        if claim.get("wo") == args.wo:
            run_data["claim"] = None
        run_data["updated_at"] = now()
        if (
            run_data["state"] == "executing"
            and run_data["work_orders"]
            and all(w.get("state") in ("verified", "merged") for w in run_data["work_orders"].values())
        ):
            nxt = "integrating" if integration.required(intent) else "reviewing"
            run_data["state"] = nxt
            print(f"run: executing -> {nxt} (all work orders verified)")
            append_event(root, args.run, "run_transition", {
                "from": "executing",
                "to": nxt,
            })
            write_active(root, args.run, nxt)
        save(run_path, run_data)
        print(f"applied: {args.wo} -> {wo['state']}")

    sys.exit(0 if result == "verified" else 1)


if __name__ == "__main__":
    main()
