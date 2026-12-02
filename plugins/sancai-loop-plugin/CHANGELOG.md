# Changelog

All notable changes to the Sancai Loop plugin are documented here. The format
follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions
follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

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
