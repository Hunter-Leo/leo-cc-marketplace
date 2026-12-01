---
name: sancai-loop
description: "Use when running the Agent-in-the-Loop (Sancai) flow: signing an Intent, creating Work Orders, dispatching an isolated executor, collecting harness-owned evidence, running G0/G3 gates, and handling the three escalation triggers. Triggers: Sancai, agent in the loop, intent contract, work order, harness evidence, Sancai run, three-layer loop."
---

# Sancai Harness

**Agent runs the loop. Human designs the loop. System decides when work is verified. Human decides when the outcome is accepted.**

## Three loops

```text
L3 Human    Intent: goal / non-goals / AC / risk policy / budget
                │
L2 Harness  Work Order · G0/G3 · Evidence · Escalation · Capability tokens
                │
L1 Code     isolated executor: plan → act → verify → repair
```

- **L3** owns intent. It does not read diffs; it sees summaries and risk.
- **L2** owns policy, dispatch, gates, and evidence. It never writes business code.
- **L1** owns code. It cannot write evidence, declare done, or run irreversible actions.

## Contracts

| Contract | Writer | Purpose |
|---|---|---|
| `intent.json` | Human | goal / AC / risk policy / budget / requirements snapshot / approval |
| `requirements.json` | Human | project-level accepted `REQ-*` with acceptance criteria |
| `backlog.json` | Harness (closeout) / Human (triage) | raw `TODO-*`, including staged discoveries published at H3 |
| `run.json` + work orders | Harness | state, claim, owned_files, reversible, `req` |
| `evidence/<wo>.json` | Harness | commands, exit codes, hashes, hidden checks |
| `verdicts/<wo>.json` | Verifier | independent pass/fail + findings |
| `L2-harness/integration/evidence.json` | Harness | run-level G0-R result bound to worktree/policy |
| `L2-harness/closeout/journal.json` | Harness | idempotent H3 project publication |

## Loop control

`intent.budget` has exactly three fields:

```text
max_attempts       run-wide claim -> G3 attempts (default 10)
max_human_rounds   human decisions (default 6)
deadline_seconds   wall clock from init (default 172800)
```

Per-WO attempts, verifier retries, and the no-progress Stop lease are derived
from `max_attempts`; do not add separate budget fields. When a limit is hit the
run becomes `paused`: writes are rejected, Stop is allowed, and only
`accept`, `abandon`, or a human-approved `sancai_decide.py budget-grant` can
continue. `budget-grant` appends to `run.control.grants`; it never edits the
signed intent.

## Run integration (G0-R)

Per-WO G0 proves each slice; G0-R proves the run still works as a whole. When
`intent.integration_policy.required` is true, the last verified Work Order moves
the run to `integrating` instead of `reviewing`.

```text
sancai_integration.py check --run <run>
  pass → transition --to reviewing
  fail → automatic return to executing → add-wo --integration --id WO-INT-…
```

Success requires exit 0 and an unchanged worktree, bound to HEAD, Work Order
state, policy hash, and intent revision. Failed attempts are archived and can be
retried; only fresh passing evidence opens H3. A legacy intent without the
policy keeps `executing → reviewing`. See `references/integration-gate.md`.

## Requirements span runs

A run's intent snapshots only the accepted requirements it covers:

```text
capture TODO ──► human promote ──► REQ (proposed) ──► human accept ──► accepted
                                                              │
                         select --run <run> --req REQ-… ──────┘
                                        │
                              intent.requirements[] + revision
                                        │
                             add-wo --req REQ-… (required)
```

- The agent may `capture`, `list`, `status`, `blueprint`, and `select`.
- Only the human may `promote`, `accept`, `defer`, or `reject`; the capability
  table denies these to the agent.
- A TODO never mutates an intent. Unrelated discoveries stay in the backlog.
- From `executing` until H3, the project ledger is frozen; captures stage in
  `L2-harness/project-updates.json`.
- An intent without `requirements` is legacy: Work Orders need no `--req`.
- H3 refuses acceptance until every selected REQ has a verified Work Order and
  the closeout transaction publishes staged TODOs and marks those REQs
  `verified`. A crash mid-closeout resumes with `sancai_closeout.py resume`.
- H3 `--disposition defer:<FOLLOWUP-ID>` stages a backlog TODO; it does not create
  a Work Order in the accepted run.

## Commands

Humans only need one entrypoint and five subcommands:

```
/sancai start "<goal>"       H1: sign intent, then run the loop automatically
/sancai approve <ESC-ID>     H2: approve one irreversible action
/sancai accept               H3: accept the outcome
/sancai status               read-only
/sancai abandon "<reason>"   terminal: abandon with an audit record
```

`run` and `check` are **not** human commands. After H1, the PM agent
executes the loop automatically:

```text
init → intent assess → alignment record → intent card → interactive confirm
      → record-intent → requirements select → clean-tree check → git switch -c sancai/<run>
      → transition executing → add-wo --req → claim → spawn sancai-executor
      → sancai_change.py propose (only for a protected-path change)
      → sancai_check_ac.py (AC + tests + coverage + frozen EC manifest)
      → spawn sancai-verifier (fresh context-id) → sancai_verdict.py
      → sancai_gate.py --apply
      → [last WO] integrating → sancai_integration.py check
      → [pass] transition reviewing → H3 accept
      → [fail] automatic back to executing → WO-INT → loop
```

`requirements select` is optional; when present, every `add-wo` must bind one
of the selected `REQ-*` with `--req`.

H1 default: run `sancai_intent.py assess --json`; for each signal, read project
context, draft 2-3 grounded candidates with consequences, and ask one at a time
through the native question UI (Other = the human writes their own). Record the
choices with `record --resolutions` (every signal must be covered), then ask
`Start / Edit / Cancel` in the interactive UI and record the explicit choice with
`sancai_decide.py record-intent`. High-risk runs use the card +
`sancai_decide.py sign`; the hook turns both into the host permission prompt, so
the human clicks Allow. `sancai_human.py` is only the T4/terminal fallback.
H2/H3 use the card + `sancai_decide.py approve|reject|accept`; no command
copying.

Signing prints the complete intent map (goal, narrative, non-goals, acceptance,
scope, requirements, alignment choices, glossary/ADRs, Work Orders, budget,
integration/science policy, snapshot, next action) and writes
`<run>/L3-intent/intent.html`. Give the human the printed `file://` link; if the
harness has a browser view tool, open that URI with it. Keep the map visible
when moving to execution: it is the contract the run is held to, not a status
line. Draft `problem`, `context`, `approach`, `constraints`, `assumptions`,
`risks`, and `definition_of_done` in `intent.json`; the HTML cannot explain an
intent that was never written down.

Stop and ask the human only on: irreversible / out_of_scope / spec_ambiguous.

## Human touchpoints

Before every human decision, render the card; never narrate it yourself:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" current --run <run>
```

It opens with an ASCII flow map of the three layers, marks the current decision
with `▶ … ◀`, then shows the stage, current layer (L3/L2/L1), progress, trigger,
what happened, why the human is needed, impact, and numbered options. The flow
map comes from `graph.json`; do not reconstruct it from memory. Output the card
verbatim and parse the reply using the grammar in `/sancai`.

The card is the deterministic position report, not the whole explanation. Before
each human question, add your own ASCII diagram of the decision material, sized
to the question:

- H1 intent: goal, non-goals, acceptance criteria, owned scope, and the
  consequence of each choice.
- H2 escalation: the proposed operation, its target, the diff or affected
  surface, and the irreversible effect.
- H3 acceptance: what was implemented, which checks and evidence prove it,
  which expected changes and affected paths the run accepted, and which
  verdicts are still open.

There is no fixed format. The requirement is that the human can check the thing
in front of them without opening files; ground every line in the intent, the
card, or repository evidence, never in memory.

Human replies are explicit:

- H1 / H2 approve: `confirmed` / `approved` / `yes`.
- A bare `1`, `ok`, or `whatever` is **not** approval; for an irreversible action, ask for the word.
- H3 reject: record a concrete `--reason`; do not infer rejection from silence.
- H3 accept: `accepted` / `confirmed` / `yes`; a bare `ok` or `1` is not acceptance.

## Card binding contract (Phase 1)

Every actionable card is persisted by `sancai_card.py` and ends with:

```
Card  CARD-xxxxxxxxxxxx   Code  xxxxxxxx
Reply example: <verb> CARD-xxxxxxxxxxxx xxxxxxxx
```

The card is the human's decision object; the decision command must prove it saw
that exact card:

```text
sign    --card-id <CARD-ID> --card-code <CODE>
approve --card-id <CARD-ID> --card-code <CODE>
reject  --card-id <CARD-ID> --card-code <CODE>
accept  --card-id <CARD-ID> --card-code <CODE> --session-id <id>
        [--ack-findings] [--disposition defer:<FOLLOWUP-ID> | waive:<reason>]
```

Binding rules:

- The agent copies the pair from the rendered card verbatim. **It never invents,
  guesses, derives, or reuses a card code.** A hallucinated code fails.
- A card is single-use. A consumed card cannot be replayed; render a new card.
- The card payload is integrity-hashed (`sancai_cards.py`); editing `goal`,
  `evidence`, `wos`, gate results, or findings invalidates it. Cards are not
  signed — the human gate is the native permission prompt. The decision command
  also checks the live state still matches the card payload.
- Cards have a dwell tier: `T0`/`T1` immediate, `T2` (default) 3s, `T3` 10s,
  `T4` 60s. "too fresh" means wait; do not retry in a tight loop to bypass it.
- Accept cards hash the verdict findings. Findings require `--ack-findings`;
  major findings also require exactly one `defer:<FOLLOWUP-ID>` or `waive:<reason>`;
  blocker/critical findings can never be accepted.
- Verify a card at any time with
  `sancai_card.py verify --run <run> --card-id <CARD-ID> --json`.

## Scripts

```
sancai_state.py      run / WO state, claim, progress, accept, abandon
sancai_requirements.py project REQ/TODO ledger, selection, blueprint
sancai_check_ac.py   G0: run AC/tests/coverage, freeze ECs, write evidence
sancai_change.py     validate/freeze/classify expected changes (harness CLI)
sancai_tests.py      run test/coverage commands, parse structured reports
sancai_capability.py tool capability table, fail-closed check, capability tokens
sancai_gate.py       combine G0 + G3, write gate verdict
sancai_verdict.py    verifier writes a structured verdict via Bash
sancai_escalate.py   structured escalation, dedupe, queue, approval record
sancai_decide.py     native decision entrypoint: sign / approve / reject / accept / mint /
                     requirements-promote / requirements-accept / requirements-defer / requirements-reject
sancai_human.py      TTY-only T4/terminal fallback for sign / approve / reject / accept
sancai_hook.py       PreToolUse / PostToolUse / SubagentStop / Stop guards
sancai_graph.py      derive graph.json; fixed queries (position/next/attempts/metrics/timeline/show)
sancai_card.py       render cards; `status` renders a read-only progress card
sancai_cards.py      card payload hashing, verification, single-use, dwell, findings hash
```

Progress updates are mandatory:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" progress \
  --wo <WO-ID> --status doing --item "implement rotation"
```

## Invariants

```text
1. Authority belongs to the layer, not the role.
2. Completion is decided by harness-collected evidence, not by narration.
3. Irreversible actions only leave through a human-approved capability.
4. Unlisted tools are denied (fail closed).
5. The plugin is not a sandbox; pair it with OS-level isolation.
6. No eval, no autonomy.
7. The graph is a read model; it explains state, it never authorizes.
8. H1/H3 are contract gates, not cryptographic proof of a human; high-risk repos set `SANCAI_REQUIRE_TTY_SIGN=1` and use the native-prompt sign/mint path (T4 may use `sancai_human.py`).
9. Human decisions consume a rendered card: no card id + code, no decision. The model never invents a code.
10. `sancai_decide.py` is the only agent-allowed decision path; the hook forces `permissionDecision: "ask"`. Direct `sign/approve/reject/accept/write`, `sancai_requirements.py promote/accept/defer/reject`, and `sancai_human.py` are agent-denied. No secret is involved: the human gate is the native permission prompt plus the state machine.
11. The status line and timeline are generated by scripts; the model never invents progress.
12. A raw capture never mutates an intent. Only `select` writes `requirements[]`, only in planning, and only with human-accepted REQs.
```

## Three escalation triggers

```text
① irreversible   delete / force-push / pay / deploy / change permission
② out_of_scope   outside owned_files / budget / permissions
③ spec_ambiguous conflicting or missing acceptance criteria
```

Everything else (style, naming, normal test failures, reversible refactors) is the executor's job.

## Layout

```
.sancai/
├── project/
│   ├── requirements.json
│   ├── backlog.json
│   └── blueprint.md
└── runs/<run>/
├── L3-intent/
│   ├── intent.json
│   └── decisions/{cards,escalations}/
├── L2-harness/
│   ├── run.json
│   ├── progress.md
│   ├── gates/<wo>.json
│   ├── evidence/<wo>.json
│   ├── verdicts/<wo>.json
│   └── tokens/
├── L1-code/{attempts,scratch}/
└── audit/{events.jsonl,graph.json}
```

## Subagents (MVP)

```text
H1  PM ──► sancai-explorer        read-only facts (conditional)
    PM ──► sancai-design-critic   options / intent review (conditional)
    PM ──► sancai-researcher      external evidence (conditional)

L2  PM ──► sancai-executor        writes code
    PM ──► sancai-verifier        reads evidence, judges
    PM ──► sancai-science-auditor scientific validity (conditional)
```

H1 roles are spawned only when the routing matrix applies; the human does not
choose them. The PM must know the full flow. Subagents read
`references/agent-onboarding.md`, their upstream artifacts, and role-specific
references; they do not need the full SKILL. The future `intent-critic` role is
the `intent-review` mode of `sancai-design-critic`.

### Session policy

```text
PM                              main session
explorer/design-critic/researcher  reuse within one H1 task; fresh for a new task/run
executor                        reuse within one WO; fresh across WOs
verifier/science-auditor        fresh one-shot Task/Agent per verification/audit
```

Teammate mode may preserve useful H1 context; it is not a default. L2 roles
(executor, verifier, science-auditor) run as `Task`/`Agent` sessions. Verifier
attestation comes from `SubagentStop`'s agent transcript path, so the verifier
must be a fresh one-shot `Task`/`Agent`, never a teammate. A session that has
seen the executor's work, an earlier verdict, or an earlier audit must not
verify or audit.

## Required reading

1. `${CLAUDE_PLUGIN_ROOT}/references/pm-role.md`
2. `${CLAUDE_PLUGIN_ROOT}/references/intent-alignment.md`
3. `${CLAUDE_PLUGIN_ROOT}/references/requirements-management.md`
3. `${CLAUDE_PLUGIN_ROOT}/references/design-principles.md`
3. `${CLAUDE_PLUGIN_ROOT}/references/coding-standards.md`
4. `${CLAUDE_PLUGIN_ROOT}/references/comment-standard.md`
5. `${CLAUDE_PLUGIN_ROOT}/references/data-model-standard.md`
6. `${CLAUDE_PLUGIN_ROOT}/references/documentation-standard.md`
7. `${CLAUDE_PLUGIN_ROOT}/references/verification-standard.md`
8. `${CLAUDE_PLUGIN_ROOT}/references/expected-change.md`
9. `${CLAUDE_PLUGIN_ROOT}/references/execution-discipline.md`
9. `${CLAUDE_PLUGIN_ROOT}/references/git-workflow.md`
10. `${CLAUDE_PLUGIN_ROOT}/references/progress-updates.md`
11. `${CLAUDE_PLUGIN_ROOT}/references/capability-table.md`
12. `${CLAUDE_PLUGIN_ROOT}/references/method-playbooks.md`

## Classic mode

The existing N0–N6 `spec-team` flow remains available as the classic mode.
Sancai is the target mode; classic mode is the fallback for teams not ready to switch.

## MVP limitations (be explicit)

```text
- Single repo, single writer, serial. No multi-repo / A2A yet.
- The default Bash allowlist is conservative. Extend .sancai/capability-table.json
  per project; unlisted commands are denied (fail closed).
- Acceptance checks run in the repo root. Isolated per-Work-Order worktrees
  are a Phase 2 item.
- The Stop guard only applies when run.json has a recorded session id;
  otherwise it allows exit to avoid trapping the user.
- The plugin is not a sandbox. Use OS-level isolation for untrusted work.
- No trust ledger / SQLite / daemon / shadow review queue in MVP.
```
