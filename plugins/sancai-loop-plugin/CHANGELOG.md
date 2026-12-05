# Changelog

All notable changes to the Sancai Loop plugin are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/).

## [0.13.0-rc.5] - 2026-12-05

### Changed

- Merge the `.sancai` tracking policy from `main`: `.sancai/` is development
  content and is now tracked in full — project ledger plus per-run intent,
  evidence, verdicts, and audit trail. The only exclusion is one-time
  capability tokens under `runs/<run>/L2-harness/tokens/`. Evidence hashes and
  the clean-tree check still exclude `.sancai/`, so a live run's writes cannot
  pollute G0, expected-change, or integration diffs.

## [0.13.0-rc.4] - 2026-12-05

### Added

- `references/visual-briefs.md`: the Decision Brief / Status Brief contract.
  No Visual Brief, no decision and no completion claim. It covers H1/H2/H3,
  status requests, HTML escalation, and anti-patterns.
- `scripts/sancai_facts.py`: read-only acceptance, requirement, Work Order,
  finding, gap, and non-goal facts shared by accept cards and status.
- Accept cards now print per-AC status/command/evidence, requirement coverage,
  Work Order gate/verdict/evidence, findings, gaps, and non-goals. The detail is
  stored as non-signed `display` data, so card hashes and accept payloads do not
  change.
- `sancai_escalate.py new` accepts `--action`, `--target`, `--diff-sha`,
  `--irreversible-effect`, and `--rollback`; the H2 card shows them, warns
  when they are missing, and the signed card payload includes them when present.
- Status cards and `sancai_view.py` status HTML include the same brief facts;
  the HTML renders acceptance/requirement/Work Order/finding tables and escapes
  finding text.

### Changed

- Human touchpoints now require a card plus the PM's Visual Brief, instead of
  treating cards as optional explanations.
- `status_object` adds an additive `brief` field; `sancai.status.v1` remains
  compatible.

## [0.13.0-rc.3] - 2026-12-05

### Changed

- The project ledger under `.sancai/project/` (`requirements.json`,
  `backlog.json`, `blueprint.md`) is development content and is now tracked and
  committed at H3. Only run-local state under `.sancai/runs/` stays gitignored.
  Planning-time ledger edits are committed before the run branch is created.
- Verifier token TTL now follows the Work Order test timeout
  (`max(600, test_policy.timeout_seconds + 300)`), with
  `SANCAI_VERIFIER_TOKEN_TTL` as a positive-integer override. Tokens record
  `expires_at`; older tokens keep the 600-second fallback.
- `SubagentStop` prefers the agent transcript over the parent session
  transcript and records `transcript_kind`. G3 hard-checks only agent
  transcripts, so a parent session that grows after the verifier stops no
  longer invalidates the verdict.

### Fixed

- Pytest summary wall-clock figures are normalized on every line, including
  `(0:07:57)` parenthetical durations, so rerunning the same suite no longer
  changes evidence, `evidence_sha`, or `collected_at`.
- A `claim` on a Work Order already in `for_review` preserves the frozen
  expected-change manifest; only rework claims reset and archive it.
- A verifier that stops without an active claim is blocked in strict mode and
  recorded as `verifier_stop_without_claim`; advisory mode reports it instead
  of silently allowing an unattestable verdict.
- Gate records `evidence_before_sha`, `evidence_after_sha`, and
  `evidence_changed_during_gate`, and explicitly blocks when the G0 rerun
  changes evidence.

## [0.13.0-rc.2] - 2026-12-02

### Fixed

- Advisory audit redaction now masks URL userinfo, values under secret-named
  metadata keys (`token`, `secret`, `password`, `api_key`, `authorization`),
  and native prompt text. A `mint --action` URL can no longer leak a token
  into stdout or `.sancai/runs/<run>/audit/events.jsonl`.
- A missing `L3-intent/intent.json` records `state.missing_intent` and
  continues instead of raising a traceback; strict mode still exits cleanly.
  `accept` loads the intent once, so the advisory is recorded once.
- `accept --force` now overrides accept policy advisories in strict mode and
  records `override=true`. The inert `--repair` flags and their changelog
  claim are removed.
- Verifier and budget advisories create the audit directory before writing,
  so events from a fresh run are no longer lost.

## [0.13.0-rc.1] - 2026-12-02

### Changed

- Default behavior is advisory: the hook no longer returns
  `permissionDecision: "deny"` or `"ask"`, and the Stop/SubagentStop guards no
  longer return `{"decision": "block"}`. Policy outcomes become a short
  `systemMessage` plus agent context, and never mutate run state.
- Every policy outcome is appended to
  `.sancai/runs/<run>/audit/events.jsonl` with a `policy_id`, `level`
  (`info` / `caution` / `strong`), `would_have_blocked`, and override flag.
  Credentials in commands, reasons, paths, and metadata are masked before
  they reach the audit log or a native prompt.
- Cards, card codes, human-round dwell, verifier tokens, and native decision
  prompts are optional evidence. H1/H2/H3 decisions, requirement
  promote/accept/defer/reject, claim, transition, and accept may run directly;
  missing bindings record an advisory. `SANCAI_STRICT=1` restores the previous
  enforcement.
- H3 acceptance, gate checks, verifier independence, and finding blockers are
  advisories by default; `--ack-findings`, coverage, and disposition problems
  are reported instead of refused. Missing state files are reported and the
  command continues with an empty value where possible.
- H1 intent alignment, work-order `pending → verified` transitions, and claim
  state checks now record advisories by default; strict mode restores the
  previous exits.
- Unlisted tools and commands run with an `info` advisory; shell metacharacters,
  writes outside a claim, paused/integrating state, and harness-state writes
  record `caution` or `strong` advisories. Paused runs and expired budgets now
  warn and continue by default instead of exiting at `require_control`.
- Closeout accepts without a card: the journal records an empty card binding,
  emits `accept.no_card`, and resumes cleanly after a partial apply.
- Human-facing commands render terminal views (`sancai_view.py`) and HTML
  briefs; raw JSON is available only with `--json`.
- `sancai_state.py status` and `sancai_graph.py metrics` surface advisory
  counts; `status` shows info/caution/strong and would-have-blocked totals.
- `sancai_card.py verify` prints readable key/value lines instead of the raw
  card payload.
- Missing gate/verdict/evidence files now produce advisories and continue
  instead of raising a traceback in default mode; `view html --kind advisory`
  accepts `--limit` and reads both run-level and project-level advisories.
  Strict SubagentStop behavior is unchanged.

### Added

- `scripts/sancai_advisory.py`: advisory event constants, sanitization,
  append/count helpers, and `is_strict()`.
- `scripts/sancai_view.py`: Unicode terminal and self-contained HTML views for
  status, advisories, errors, requirements, intent, and cards.
- `tests/test_advisory.py` and the strict-mode autouse fixture in
  `tests/conftest.py`; the legacy suite now asserts `SANCAI_STRICT=1`.
- `evals/advisory/`: a standalone behavior scenario and 16-point rubric for
  "allow, remind, and audit" semantics.

## [0.12.0-rc.3] - 2026-12-02

### Added

- Add the `sancai-handoff` skill for migrating a project from any prior
  workflow (spec-team, spec-coding, superpowers, or unknown) into the Sancai
  ledger. It discovers legacy artifacts, imports requirements and backlog items
  with citations, archives sources as relative symlinks, regenerates the
  blueprint, and reports an advisory fusion check. Legacy "done" maps to
  `accepted`, never `verified`; sources are not moved or deleted by default.
- Add `evals/handoff/` scenario fixtures with a shared rubric for handoff
  behavior.

## [0.12.0-rc.2] - 2026-12-02

### Added

- Print the complete intent map when a run is signed, covering goal, non-goals,
  acceptance, scope, requirements, work orders, guardrails, signature, and the
  next human action.
- Write a standalone `L3-intent/intent.html` brief on sign and record-intent.
  It renders the intent narrative (`problem`, `context`, `approach`,
  `constraints`, `assumptions`, `risks`, `definition_of_done`), the recorded
  alignment choices, the CONTEXT.md glossary, and run ADRs. Regenerate it with
  `sancai_state.py brief --run <run>`.
- Add native `requirements-promote`, `requirements-accept`,
  `requirements-defer`, and `requirements-reject` decisions to
  `sancai_decide.py`, so requirement governance goes through the same host
  prompt as other human decisions.
- Guard human-decision commands even when no run is active.

### Changed

- Remove the HMAC signature and secret setup. Cards and one-time tokens are
  integrity-hashed ordinary files; the human gate is Claude Code's native
  permission prompt plus the run state machine.
- Agents no longer commit during a run. G3 clears the claim, and the human
  commits and merges after H3 acceptance.
- Document that the plugin is not a sandbox and that cards and tokens are not
  cryptographically unforgeable.

### Fixed

- Gate: refuse applying a stale or failed G0, bind evidence and provenance by
  hash, validate before writing, and do not downgrade a verified gate.
- State: reject signed-intent takeover, require every work order to be verified
  before `integrating`, restrict `add-wo` to planning/executing, revalidate H3
  evidence and verdict hashes, and reserve harness event names.
- Integration: treat a missing report as failure and return the run to
  `executing` when integration fails.
- Verdict: expire verifier tokens after 600 seconds and require a review target.
- Capability: close `sed -i` backup and `w/e/r` bypasses and cover `uv sync`.
- Acceptance: include untracked files in the diff hash.
- Closeout: use a PID-aware lock and bind resume to the effect hash.
- Graph: do not draw a fake transition for `intent_signed` and report blocked
  work orders.

## [0.12.0-rc.1] - 2026-11-28

### Added

- Run-level integration gate (G0-R) bound to the exact worktree and evidence.
- H3 closeout transaction with a journal, resume, and a single project-ledger
  publish point.
