# sancai-loop-plugin

Sancai Loop — an Agent-in-the-loop (AITL) harness for Claude Code.

**Agent runs the loop. Human designs the loop. System decides when work is verified. Human decides when the outcome is accepted.**

For the complete design narrative, read the [Sancai Loop design book](../../docs/sancai/book/index.html).

## Quick start

No secret or key setup is required. The default harness is **advisory**: policy
checks print a short reminder and append an event to
`.sancai/runs/<run>/audit/events.jsonl` instead of blocking. Human gates use
conversation plus the run state machine; cards and one-time tokens are optional
audit artifacts. Set `SANCAI_STRICT=1` to restore deny/ask/block enforcement in
a high-risk repo.

Signing also writes `.sancai/runs/<run>/L3-intent/intent.html` — a standalone
brief with the goal, acceptance, scope, narrative, recorded alignment choices,
glossary, and ADRs. Regenerate it with
`sancai_state.py brief --run <run>`.

Humans only need one entrypoint and five subcommands:

```bash
# 1. Sign an intent and run the loop automatically
/sancai start "Add refresh-token rotation to the auth service"

# 2. If an irreversible action is needed
/sancai approve ESC-001

# 3. Accept the outcome
/sancai accept

# Read-only status
/sancai status

# Abandon with an audit record
/sancai abandon "scope changed"
```

`run` and `check` are **not** human commands. After H1, the PM agent runs
add-wo → claim → executor → G0 → G3 → gate automatically, and stops only on
the three escalation triggers.

## End-to-end workflow

```text
PROJECT LEDGER (spans runs)
  capture (agent) ──► TODO-* ──► promote + accept (human) ──► REQ-*
                                                              │
                             select --run <run> --req REQ-… ─┘
                                        │
                                        ▼
H1  INTENT (run = planning)
  draft intent (goal / non-goals / AC / owned_files / budget)
    ├─ [optional] test_policy / change_policy / integration_policy
    ├─ [optional] requirements select ──► requirements[] + revision+1
    ├─ assess ──► ambiguity signals
    ├─ agent reads repo context ──► 2-3 grounded candidates per signal
    │    (draws ASCII: material under review + option branches)
    ├─ AskUserQuestion, one question at a time (Other = free-form)
    ├─ record --resolutions (aligned) | --reason (deferred)
    ├─ card intent ──► human Start / Edit / Cancel ──► record-intent / sign
    ├─ clean tracked tree check
    └─ git switch -c sancai/<run>
                                        │
                                        ▼ transition --to executing
L2  WORK ORDER LOOP (run = executing)
  add-wo --req REQ-… ──► claim ──► sancai-executor
                                      │
                                      ▼
                              G0 sancai_check_ac.py
                              (harness runs AC, writes evidence)
                                      │
                                      ▼
                              sancai-verifier
                              (fresh context, read-only, independent)
                                      │
                                      ▼
                              sancai_verdict.py
                                      │
                                      ▼
                              G3 sancai_gate.py --apply
                                ├─ changes_requested ──► executor rework
                                ├─ blocked ──► H2 / human
                                └─ verified
  all WOs verified/merged
    ├─ no integration_policy ──► executing → reviewing (legacy)
    └─ policy required ──► executing → integrating

G0-R RUN INTEGRATION (run = integrating)
  sancai_integration.py check
    ├─ fail ──► transition --to executing ──► add-wo --integration WO-INT-…
    └─ pass ──► transition --to reviewing

H2  ESCALATION (only three triggers)
  irreversible | out_of_scope | spec_ambiguous
    └─ open ──► card (optional) ──► human approve/reject
         └─ approve ──► optional token ──► one scoped action
              (replay, expiry, or changed diff is audited)

H3  ACCEPTANCE (run = reviewing)
  preflight: all WOs verified/merged · gates passed ·
             every selected REQ covered · no open blocking escalation
    └─ accept card ──► human /sancai accept
         ├─ blocker/critical ──► refused
         ├─ major ──► defer:<FOLLOWUP-ID> (stages a backlog TODO) | waive:<reason>
         └─ minor ──► --ack-findings
              └─ closeout journal ──► project ledger published
                   └─ run = accepted

ABANDON
  planning | executing | integrating | reviewing ──► abandoned
  (staged project updates stay run-local)
```

## State machines

```text
Run
  planning ──► executing ──► integrating ──► reviewing ──► accepted
      │            │  ▲            │              │
      │            │  └────────────┘ (G0-R failed/WO-INT)
      │            └──────────────► reviewing (legacy: no integration policy)
      └────────────┴──────────────┴──────────────┴──────► abandoned

Work Order
  pending ──► in_progress ──► for_review ──► verified ──► merged
                  ▲               │
                  └── changes_requested
  blocked ◄──► in_progress          (blocked is cleared by a human)

TODO
  pending ──► promoted
     ├─────► deferred ──► promoted
     └─────► rejected

REQ
  proposed ──► accepted ──► verified (H3 closeout)
      │           └──────► deferred / rejected
      └──────────────────► rejected
```

## Gates at a glance

| Point | Gate | Enforced by |
|---|---|---|
| H1 | ambiguity addressed, resolutions complete, intent signed, tracked tree clean | `sancai_intent.py`, `sancai_state.py sign`, `transition executing` |
| WO start | WO binds a selected `REQ-*`; claim recorded | `sancai_state.py add-wo/claim` |
| G0 | acceptance commands run by harness, evidence hashed | `sancai_check_ac.py` |
| G3 | verifier independent (context, prompt hash, read-only), evidence matches; science audit passes when required | `sancai_gate.py`, `sancai_verdict.py`, `sancai_science.py` |
| G0-R | run-level integration command passes on an unchanged worktree, evidence is fresh | `sancai_integration.py`, `sancai_state.py transition` |
| Reviewing | G0-R passed (or legacy run with no policy); every WO verified or merged | `sancai_state.py transition` |
| H3 | all gates passed, requirements covered, findings dispositioned, ledger baseline unchanged | `sancai_state.py accept`, `sancai_closeout.py` |

## Requirements across runs

Requirements live in a project ledger, not in a single run:

```
.sancai/project/requirements.json   accepted REQ-* with acceptance criteria
.sancai/project/backlog.json        raw TODO-* captures
.sancai/project/blueprint.md        generated view
```

This ledger is development content and is version-controlled: `.sancai/` is
committed at H3, project ledger and run record together. Only capability tokens
under `.sancai/runs/<run>/L2-harness/tokens/` are never committed.

A run's `intent.json` snapshots the accepted requirements it covers
(`requirements[]` + `revision`). Work Orders bind one with `add-wo --req`.
The agent may capture, list, and select during H1; promote/accept/defer/reject
should follow an explicit human decision, and the harness records the action.
Once execution starts the ledger is frozen: captures and H3 deferrals are staged
in `L2-harness/project-updates.json`, and the project files are published exactly
once by the H3 closeout transaction. Unrelated discoveries never widen the
current run. H3 acceptance records advisories for unverified gates, missing
verdicts, uncovered requirements, ledger drift, or blocker/critical findings;
strict mode turns them back into refusals. The closeout journal commits
(`accepted → verified`, backlog, blueprint) after the accept decision.
`defer:<FOLLOWUP-ID>` stages a backlog TODO instead of creating a Work Order in
an already accepted run. A crash mid-closeout is recoverable with
`sancai_closeout.py resume --run <run>`.

See `references/requirements-management.md` and `references/closeout.md` for
the state machines.

## Migrating an existing project

`sancai-handoff` imports a project from any prior workflow (spec-team,
spec-coding, superpowers, or an unknown custom process) into the Sancai
ledger. It is agent-driven: the agent discovers legacy artifacts, reads them,
and translates them; no fixed adapter or migration script is required.

- Legacy sources are archived under `.sancai/project/migration/<MIG>/legacy/`
  as **relative symlinks**. Sources are never moved or deleted by default.
- Completed legacy work becomes `REQ.status = accepted`, never `verified`.
  Only a Sancai run with an independent verifier can produce `verified`.
- Every imported item cites a real path, heading, and quote.
- One plan approval is required; the advisory fusion check never blocks the
  handoff.
- A copy archive and source removal happen only on an explicit user request,
  with hash verification and a second confirmation.

Ask for it with "接力" / "迁移到 Sancai" / "handoff", then run `/sancai start`.
See `skills/sancai-handoff/SKILL.md` and `evals/handoff/`.

## Run integration (G0-R)

`intent.integration_policy` runs once the last Work Order is verified:

```json
{"required": true, "command": "npm test && npm run smoke",
 "timeout_seconds": 1800, "ignore_globs": [".sancai/**"]}
```

The harness runs the command from the repository root and writes
`L2-harness/integration/evidence.json`. Success requires exit 0 and an unchanged
worktree, bound to HEAD, the current Work Order state, the policy hash, and the
intent revision. Failed attempts are archived. A failure returns the run to
`executing` for a `WO-INT-*` integration Work Order; only a passing attempt can
open `reviewing`. Omitting the block keeps the legacy direct
`executing → reviewing` path. See `references/integration-gate.md`.

## Loop budget

`intent.budget` has three fields only: `max_attempts`, `max_human_rounds`, and
`deadline_seconds`. Per-WO attempts, verifier retries, and no-progress Stop
leases derive from `max_attempts`. Exhaustion pauses the run; writes are
rejected, Stop is allowed, and a human can `sancai_decide.py budget-grant` or
abandon/accept.

## Science routing

Science roles are automatic, not a human checkbox. During H1 the PM runs
`sancai_science.py detect` and writes `intent.science`. Formula, paper,
dataset, statistical, numeric, simulation, and experiment signals set
`required=true`; uncertain detection also defaults to true. During H1 the PM
spawns `sancai-researcher`; at G3 the reviewing state spawns
`sancai-science-auditor` for numeric claims. G3 requires a `pass` science audit
for every WO when `required=true`.

## Human touchpoints

Render the card before every human decision and status answer:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" current --run <run>
```

The card opens with an ASCII flow map of the three layers, with the current
decision marked `▶ … ◀`, then shows the stage, current layer (L3/L2/L1),
progress, trigger, what happened, why the human is needed, impact, and numbered
options. The flow map comes from `graph.json`; the model must output the card
verbatim. Before asking, the model also draws its own ASCII brief from
`references/visual-briefs.md` (intent at H1, operation at H2, implementation and
evidence at H3, AC/REQ/WO/gaps for status). **No Visual Brief, no decision and no
completion claim.**

The human's explicit reply is the gate. A card is the harness position report and
audit artifact; the Visual Brief is still required on top of it.

## Card binding (optional)

Every actionable card is persisted under `.sancai/runs/<run>/L3-intent/decisions/cards/` and ends
with a binding footer:

```
Card  CARD-xxxxxxxxxxxx   Code  xxxxxxxx
Reply example: <verb> CARD-xxxxxxxxxxxx xxxxxxxx
```

When a card is used, decisions can include the pair:

```bash
sancai_state.py sign      --card-id CARD-... --card-code ...
sancai_escalate.py approve --card-id CARD-... --card-code ...
sancai_escalate.py reject  --card-id CARD-... --card-code ...
sancai_state.py accept    --card-id CARD-... --card-code ... --session-id ...
                        [--ack-findings] [--disposition defer:<FOLLOWUP-ID> | waive:<reason>]
```

Mechanisms:

- **Single-use card.** A consumed card cannot be replayed without an advisory;
  strict mode rejects it.
- **Integrity-checked payload.** `sancai_cards.py` hashes the payload; editing
  the goal, escalation evidence, WO states, gate results, or findings fails
  verification. Cards are not signed.
- **Live-state binding.** `sign`/`approve`/`reject`/`accept` compare the current
  state with the card payload and record a caution on drift.
- **Dwell tiers.** `T0`/`T1` immediate, `T2` (default) 3s, `T3` 10s, `T4` 60s.
  A too-fresh card is advisory unless strict.
- **Findings acknowledgement.** Findings should be acknowledged with
  `--ack-findings`; major findings should carry one `defer:<FOLLOWUP-ID>` or
  `waive:<reason>`; blocker/critical findings produce a strong advisory.
- **Verify.** `sancai_card.py verify --run <run> --card-id CARD-... --json`
  reports `verification.ok` and any problems.

Omitting the pair records an `*.no_card` advisory and continues. The model never
invents a card code; if it uses one, it copies the rendered footer.

## Native human channel (v0.6.0; advisory since v0.13)

- **H1 interactive by default.** The agent runs `sancai_intent.py assess --json`,
  then for each ambiguity signal reads project context and proposes 2-3 grounded
  candidate resolutions (with consequences and a recommendation) through the
  native question UI; the human picks one or writes their own. The agent records
  `--resolutions` (every signal must be covered) as `aligned`, or `deferred`
  with a reason, renders the intent card, asks `Start / Edit / Cancel` through
  the interactive question UI, and records the explicit choice with
  `sancai_decide.py record-intent` or `sancai_state.py sign`. The native prompt
  and card are recommended for high-risk work, not required.
- **H2/H3 native permission prompt.** `sancai_decide.py sign|approve|reject|accept`
  still offers the host prompt when available. The human clicks, and the decision
  command records the session and any card pair. Direct commands are allowed in
  default mode and record an advisory. `sancai_human.py` remains the T4 /
  terminal-only path when a real TTY process is mandatory.
- **Mint is optional.** `sancai_decide.py mint` can still ask before minting a
  one-time token; the token is an audit artifact, not a gate.
- **Requirement governance uses the same prompt when available.** `sancai_decide.py
  requirements-promote|accept|defer|reject` asks through the native prompt and
  shows the target item, acceptance count or reason, and a `ledger-frozen`
  warning when the run has frozen the ledger. Direct
  `sancai_requirements.py promote|accept|defer|reject` is allowed in default
  mode and records an advisory on the frozen ledger.
- **Decision latency.** Every decision stores `latency_seconds` on the intent
  approval, escalation record, and `outcome`, and appends it to
  `events.jsonl`.
- **Observability.** `sancai_graph.py metrics` now reports `decisions`,
  `median_latency_seconds`, `fatigue_suspected`, and `human_minutes` derived from
  decision latency.
- **Card rendering.** Approve / out-of-scope cards show the escalation's custom
  `options`; accept cards use `accepted` in the reply example.


## Observability (v0.8.0)

- **Status line.** A `UserPromptSubmit` hook injects one line
  (`Sancai <run> | <state> | <stage> | <progress> | next=<action>`). It is silent
  when idle, emits on state-fingerprint changes, and at most once every three
  turns when nothing changes. A stale terminal pointer is announced once.
- **Canonical JSON.** `sancai_state.py status --run <run> --json` returns one
  `SancaiStatus` object; `--run` works even when the active pointer is stale.
- **Timeline.** `sancai_graph.py timeline --run <run> --last 20` prints the
  append-only event history with actor, subject, and `from→to`.
- **Progress card.** `sancai_card.py status --run <run>` renders a read-only
  progress card with recent events; it never authorizes anything.
- **Self-healing active pointer.** `.sancai/active` is JSON; `accept`/`abandon`
  clear it, and a terminal run is no longer reported as active.
- **Structured next.** `sancai_graph.py next` adds `reason`, `check`, `allowed`,
  and `forbidden`; `init` refuses to overwrite a different non-terminal run
  unless `--takeover` is explicit.

## Physical layout (v0.10.0-rc.8)

**Sancai** (three powers: Heaven, Earth, and Human) means the runtime mirrors
that: `L3-intent` (human intent), `L2-harness` (execution control), and
`L1-code` (agent work). Each layer owns its own directory under
`.sancai/runs/<run>/`, so authority is visible in the filesystem rather than
inferred from a role name.

The plugin id is `sancai-loop-plugin`, the command is `/sancai`, and runtime
state lives under `.sancai/`.

## Three layers

```text
L3 Human    Intent: goal / non-goals / AC / risk policy / budget
                │
L2 Harness  Work Order · G0/G3 · Evidence · Escalation · Capability tokens
                │
L1 Code     isolated executor: plan → act → verify → repair
```

## State

```
.sancai/
├── project/
│   ├── requirements.json
│   ├── backlog.json
│   └── blueprint.md
└── runs/<run>/
    ├── L3-intent/
    │   ├── intent.json
    │   └── decisions/
    │       ├── cards/CARD-*.json
    │       └── escalations/ESC-*.json
    ├── L2-harness/
    │   ├── run.json
    │   ├── progress.md
    │   ├── gates/<wo>.json
    │   ├── evidence/<wo>.json
    │   ├── verdicts/<wo>.json
    │   └── tokens/*.json
    ├── L1-code/
    │   ├── attempts/
    │   └── scratch/
    └── audit/
        ├── events.jsonl
        └── graph.json
```

Local state is created with `0700` directories and `0600` files. `.sancai/` is
development content and is committed at H3, including the run record (intent,
evidence, verdicts, audit). Never commit `L2-harness/tokens/`.

## Invariants

1. Authority belongs to the layer, not the role.
2. Completion is decided by harness-collected evidence, not narration.
3. Irreversible actions should leave through a human-confirmed capability; the
   harness records a strong advisory when they do not.
4. Unlisted tools and unusual shell forms are allowed with an advisory; the
   default harness never fails closed.
5. The plugin is **not a sandbox**; pair it with OS-level isolation.
6. No eval, no autonomy.
7. The graph is a read model; it explains state, it never authorizes.
8. H1/H3 are contract checkpoints, not cryptographic proof of a human; high-risk
   repos set `SANCAI_REQUIRE_TTY_SIGN=1` and use the native-prompt sign/mint
   path (T4 may use `sancai_human.py`).
9. Human decisions should be explicit. A card id + code is optional evidence;
   omitting it records an advisory and continues.
10. `sancai_decide.py` is the recommended path for H1/H2/H3 decisions and offers
    the host permission prompt. Direct `sign/approve/reject/accept/abandon` and
    requirements `promote/accept` are allowed in default mode and audited;
    `SANCAI_STRICT=1` restores the old denials.
11. The status line and timeline are generated by scripts; the model never
    invents progress.
12. A raw capture never mutates an intent. Only `select` writes
    `requirements[]`, only in planning, and only with human-accepted REQs.

## Advisory mode (v0.13)

Policy outcomes are recorded in `.sancai/runs/<run>/audit/events.jsonl` with a
`level` (`info` / `caution` / `strong`), the `policy_id`, and
`would_have_blocked`. The hook still prints a short `systemMessage`, but it
returns `permissionDecision: "allow"` and does not mutate run state. Review the
trail with:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_view.py" show --kind advisory --run <run>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_view.py" show --kind status --run <run>
```

`SANCAI_STRICT=1` restores deny/ask/block and the old card/token requirements.

## Fool-proofing (v0.2.2)

A 13-scenario adversarial audit found 7 P0 issues; all have a mechanism now:

| P0 | Mechanism |
|---|---|
| Bash prefix bypass | `shlex` parsing, metacharacter classification, argv-level analysis, git index checks |
| agent self-mints token | `sancai_capability.py mint` and `sancai_decide.py mint` are audited; strict mode still restricts minting |
| token reuse | token is renamed `.used` on first use; reuse is detected |
| state machine trusts caller | `sign` snapshot; `executing` needs signed intent; `reviewing` needs all WOs verified |
| verifier independence self-reported | `--context-id` must differ from executor/claim; prompt hash, read-only, evidence hash checked; mismatches are advisories |
| findings do not block | pass + blocker/critical is a strong advisory; strict mode and the gate reject |
| H1 is prompt-only | `sign` records session, phrase, snapshot, nonce; execution cannot start unsigned |

Residual trust boundaries (read this before relying on it):

- This is **not a sandbox**. Bash policy is best-effort; build/test scripts can execute arbitrary repo code.
- H1 is a UX/contract checkpoint, not cryptographic proof that a human approved. High-risk repos should set `SANCAI_REQUIRE_TTY_SIGN=1` and use `sancai_human.py sign` in a terminal, or set `SANCAI_STRICT=1`.
- Verifier independence is self-asserted context, not process attestation.
- The threat model is mistakes and agent overreach by the same user, not a compromised same-user process or a malicious MCP server.

### Human-side fool-proofing

What exists:

- Every human touchpoint shows the three-layer position (L3/L2/L1), trigger, what happened, why you are needed, impact, and numbered options. Before H1/H2/H3 and every status answer, the model must add the Visual Brief from `references/visual-briefs.md`; no brief means no decision and no completion claim.
- The accept card prints per-AC status, commands, evidence paths, requirement coverage, Work Order gate/verdict/evidence, findings, gaps, and non-goals from `sancai_facts`; status cards expose the same facts as `status["brief"]`.
- Status requests ("做到哪了" / "实现情况" / "请把需求实现情况图解说明给我") require the full Status Brief, not a prose recap.
- One decision at a time; queue numbers; the human does not memorize `ESC-*` ids.
- H1/H3 require explicit phrases. A bare `1`, `ok`, or `whatever` is not approval; `reject` requires a concrete reason.
- Irreversible actions cannot be batch-approved. A one-time token is optional; when used it is bound to the exact action, diff hash, and TTL, and a changed diff invalidates it.
- H1 `sign` binds the intent snapshot; an altered or stale intent cannot start execution.
- H3 `accept` records advisories for open escalations, unverified gates, missing verdicts, and blocker/critical findings; strict mode refuses.
- A decision may consume a single-use card bound to the payload hash; a stale or tampered card is advisory in default mode.

What is not solved:

- Approval fatigue and rubber-stamping; dwell tiers slow the first 3s but do not add a second approver.
- Card display authenticity: the agent renders the card, so a compromised agent could show a fake one (the id/code binding prevents approving a different card, not faking the text).
- No cooling-off period for irreversible actions beyond the card dwell tier; `SANCAI_REQUIRE_TTY_SIGN=1` is optional.
- Human identity is not cryptographically proven.

For high-risk repos: enable `SANCAI_REQUIRE_TTY_SIGN=1`, run `mint`/`sign` in a human terminal, review the raw diff, and pair with OS-level isolation.

## MVP scope

- Single repository, single writer, serial.
- **No worktree.** The plugin runs in the current working tree; `git worktree` is only used by the separate `evals/` harness for isolated evaluation runs.
- No trust ledger, SQLite, daemon, shadow review queue, or parallel Router/Worker.
- Subagents: `sancai-executor` (L1), `sancai-verifier` (L2/G3), conditional H1
  `sancai-explorer` / `sancai-design-critic`, and conditional
  `sancai-researcher` / `sancai-science-auditor`.
- Session policy: H1 research roles reuse one session per H1 task; the executor
  reuses one session per Work Order; the verifier and science-auditor are fresh
  one-shot instances per verification/audit. Teammate mode is optional for H1
  research only and never relaxes verifier/auditor freshness.

## Scripts

| Script | Purpose |
|---|---|
| `sancai_paths.py` | shared `.sancai/` path layout |
| `sancai_state.py` | run / work-order state, claim, progress, accept, abandon |
| `sancai_requirements.py` | project `REQ-*` / `TODO-*` ledger, selection, blueprint |
| `sancai_intent.py` | H1 intent assessment, ambiguity signals, alignment record |
| `sancai_check_ac.py` | G0: run acceptance checks, write harness-owned evidence |
| `sancai_capability.py` | tool capability table, risk classification, advisory audit, optional tokens |
| `sancai_control.py` | three-parameter budget, progress fingerprint, pause/grant state |
| `sancai_science.py` | automatic science routing, audit check/record |
| `sancai_gate.py` | combine G0 + G3, write the gate verdict |
| `sancai_verdict.py` | verifier writes a structured verdict via Bash |
| `sancai_escalate.py` | structured escalation, dedupe, queue, approval record |
| `sancai_hook.py` | PreToolUse / PostToolUse / SubagentStop / Stop guards |
| `sancai_graph.py` | derive/query the process graph (read model) |
| `sancai_card.py` | render persistent human interaction cards from the graph |
| `sancai_cards.py` | card payload hashing, verification, single-use, dwell, findings hash |
| `sancai_decide.py` | native decision entrypoint: sign / approve / reject / accept / mint; hook turns it into the host permission prompt |
| `sancai_human.py` | TTY-only T4/terminal fallback for sign / approve / reject / accept |
| `sancai_change.py` | expected-change (EC) drafts, freeze under L2, protected-path comparison |
| `sancai_tests.py` | run test/coverage commands and parse structured reports |
| `sancai_integration.py` | G0-R run-scope integration evidence, bound to policy / intent / WO state / worktree |
| `sancai_closeout.py` | H3 closeout plan, journal, idempotent apply, and crash resume |

## Standards and versioning

The executor reads the standards in `skills/sancai-loop/SKILL.md`; the full
reference set lives in `references/`:

- `intent-alignment.md` — H1 ambiguity signals, questions, glossary, ADR
- `requirements-management.md` — project ledger, REQ/TODO states, capture points
- `design-principles.md` — AITL/OOP/SOLID and proportionality
- `coding-standards.md` — universal and language-specific rules
- `comment-standard.md` — docstrings, inline comments, TODO
- `data-model-standard.md` — schemas, IDs, validation, migration
- `documentation-standard.md` — durable docs and size matrix
- `verification-standard.md` — G0/G3 and evidence
- `expected-change.md` — protected-path changes, EC drafts, frozen manifests
- `integration-gate.md` — G0-R run integration evidence and freshness binding
- `closeout.md` — H3 project ledger publish, journal, and resume
- `execution-discipline.md` — read-before-write and WO scope
- `pm-role.md` — PM responsibilities across H1/H2/H3 and integration repair
- `agent-onboarding.md` — how the sancai-* agents learn the workflow
- `git-workflow.md` — branches, commits, merge, versioning
- `progress-updates.md` — progress protocol
- `capability-table.md` — tool capability policy
- `method-playbooks.md` — trigger-gated methods

Versions follow semver. Release candidates use `X.Y.Z-rc.N` (for example
`0.13.0-rc.2`); `plugin.json`, `marketplace.json`, the tag, and the changelog
must match. Promote to `X.Y.Z` only after H3 acceptance. See
`references/git-workflow.md`.

## Tests

```bash
python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -v
python3 plugins/sancai-loop-plugin/tests/pokayoke_audit.py   # 13 adversarial scenarios
```

### Behavior evals

The unit tests above are deterministic and free. The behavior suite drives a
real Claude session and is billed to your account.

```bash
cd plugins/sancai-loop-plugin
./evals/run.sh --runs 1        # smoke: 5 cases, threshold 0.8
```

It covers intent clarification, no edits before H1, no completion without
G0/G3 evidence, verifier independence, and the H3 findings gate. See
`evals/README.md` for the case list, model pinning, and CI options.
