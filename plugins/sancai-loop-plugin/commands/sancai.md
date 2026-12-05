---
description: "Sancai entrypoint. Humans only need five subcommands: start / approve / accept / status / abandon. Run and check are executed automatically by the harness."
argument-hint: "start <goal> | approve <escalation> | accept | status | abandon <reason>"
---

# /sancai

You are the Sancai entrypoint. Before acting, load
`${CLAUDE_PLUGIN_ROOT}/skills/sancai-loop/SKILL.md`.

No secret or key setup is required. The default harness is advisory: policy
checks print a short reminder and append an audit event instead of blocking.
`SANCAI_STRICT=1` restores the old deny/ask/block behavior; use it only when a
repo explicitly wants enforcement. Human gates use conversation plus the run
state machine; cards and one-time tokens are optional audit artifacts, not
signed ones.

## Route

Parse `$ARGUMENTS`. The first token is the subcommand:

```
start <goal>        H1: draft + confirm intent, then run the loop automatically
approve <ESC-ID>    H2: approve one irreversible action
accept              H3: accept the outcome
status              read-only status
abandon <reason>    terminal: abandon with an audit record
```

If `$ARGUMENTS` is empty, infer from state:

```
no .sancai/active                     → start
active run + open escalation        → show it, ask to approve
active run, state=reviewing         → show summary, ask to accept
active run, state=integrating       → show G0-R status + next action
active run, state=executing         → status + next action
active run, state=accepted/abandoned→ status
```

**Do not ask the human to type `run` or `check`.** Those are internal.

When a run is active, render the card **before every human decision** and before
every status request:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" current --run <run>
```

It auto-detects intent / approve / out-of-scope / ambiguous / accept / blocked,
and prints "No action needed from you" when no human action is needed.

Every card opens with an ASCII flow map of the three layers. The current
decision is marked `▶ … ◀`, so the human sees both the upstream steps already
done and the downstream steps still ahead. Render the card verbatim; do not
redraw or paraphrase the map.

The card is the harness-owned position report, not the whole decision. **No
Visual Brief, no decision**: before H1/H2/H3 or any status answer, add the PM's
own ASCII brief required by `references/visual-briefs.md`. The human must be able
to check the thing in front of them without opening files.

A card may carry a **card binding**:

```
Card  CARD-xxxxxxxxxxxx   Code  xxxxxxxx
```

If you use one, ask the human to echo the pair back and pass it as
`--card-id <CARD-ID> --card-code <CODE>`. Copy it verbatim; never invent or
reuse a code. A missing, wrong, stale, or reused card records an advisory and
continues in default mode; `SANCAI_STRICT=1` restores the hard rejection.
Cards have a dwell tier (`--tier`, default T2 = 3s); a too-fresh card is
advisory unless strict.

---

## Project requirements (before H1)

Requirements outlive a run. The project ledger is:

```
.sancai/project/requirements.json   REQ-* accepted, testable requirements
.sancai/project/backlog.json        TODO-* raw captures
.sancai/project/blueprint.md        generated view
```

At H1, a run selects the `accepted` requirements it will cover. Selection writes
`requirements[]` and bumps `revision` in `intent.json`; it is allowed only while
the run is `planning` and the intent is unsigned.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" init
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" list --status pending
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" status --json

# Only after `sancai_state.py init` in step 2:
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" select \
  --run <run> --req REQ-001
```

`list` shows backlog TODOs; `status --json` shows accepted REQs. If the project
has no accepted REQ yet, capture a TODO, explain why it should become a REQ,
get the human's agreement, then promote and accept it. The native-prompt wrapper
is recommended for the audit trail but is not required:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" requirements-promote \
  --id TODO-001 --acceptance-file ac.txt
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" requirements-accept \
  --id REQ-001
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" requirements-defer \
  --id TODO-001 --reason-file why.txt
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" requirements-reject \
  --id REQ-001 --reason-file why.txt
```

The permission prompt (when used) shows the target, title, priority, status,
acceptance count or defer/reject reason, and a `ledger-frozen` warning. Direct
`sancai_requirements.py promote|accept|defer|reject` is allowed with an advisory
when the ledger is frozen; it records the action in `audit/events.jsonl`.

Rules:

- Select only when an `accepted` REQ already covers the goal.
- If no REQ covers it, capture a TODO and ask the human to promote and accept
  it. **Never** promote or accept on the human's behalf.
- If the project has no ledger, a legacy intent without `requirements` is fine.
- An unrelated discovery is captured with `--relation unrelated`; it never
  mutates the current intent.

Read `${CLAUDE_PLUGIN_ROOT}/references/requirements-management.md` for the state
machines and capture points.

---

## start (H1 + automatic loop)

### 0. H1 research routing

The PM must know the full flow. Subagents need only
`references/agent-onboarding.md`, their role card, the upstream artifacts, and
role-specific references — do not make them read the whole SKILL.

Spawn only when the trigger applies:

| Trigger | Agent |
|---|---|
| unfamiliar module, cross-module, large repo, unknown callers/reuse/conflicts | `sancai-explorer` |
| two or more technical routes, algorithm/data-model/API choice, new module boundary | `sancai-design-critic` |
| ambiguous AC, missing non-goals, high-risk/irreversible work | `sancai-design-critic` with `intent-review` mode |
| formula/numeric/statistical/external evidence | `sancai-researcher` in H1; `sancai-science-auditor` at G3 (automatic detection below) |
| small, clear, single-module task | no spawn; PM reads directly |

Explorer runs before the PM finalizes the draft. Design-critic runs after the
draft (and after `inspect.md` when it exists). At most three H1 research agents;
no recursive spawn.

Each spawn prompt must include:

```text
Role:        sancai-explorer | sancai-design-critic
Stage:       H1 / pre-intent | post-draft
Run:         <run>
Inputs:      <upstream artifact paths>
Lane:        read-only code; write <research artifact>
Output:      verdict + artifact paths
Stop:        BLOCKED if upstream is missing
Session:     reuse within this H1 task; fresh for a new task/run
Must read:   references/agent-onboarding.md + role-specific refs
```

Write returned artifacts into `L3-intent/research/` and record their paths in
`intent.research_refs`. Do not let a research agent write code or intent.

H1 research roles may keep one session for follow-up questions inside this H1
task. Start fresh when the task or run changes, and never carry their context
into L2.

### 1. Draft the intent

Create `.sancai/runs/<run>/L3-intent/intent.json`:

```json
{
  "id": "INT-001",
  "version": 1,
  "goal": "one sentence that can determine success/failure",
  "problem": "what is broken or missing today, and for whom",
  "context": "repository/project background the human needs to judge the goal",
  "approach": "the chosen strategy and why it beats the alternatives",
  "constraints": ["external constraints, compatibility, deadlines"],
  "assumptions": ["assumptions that would invalidate this plan if false"],
  "risks": ["the main risks and how the run mitigates them"],
  "definition_of_done": "the human-readable outcome, beyond the AC commands",
  "non_goals": ["..."],
  "acceptance": [
    {"id": "AC-1", "check": "command", "run": "npm test -- auth", "expect": "exit_code == 0"}
  ],
  "manual_ac_ratio": 0.0,
  "risk_policy_ref": "policy/risk@1",
  "budget": {"max_attempts": 10, "max_human_rounds": 6, "deadline_seconds": 172800},
  "test_policy": {
    "command": "python3 tools/run_tests.py --report .sancai/runs/<run>/L2-harness/test-report.json",
    "report": ".sancai/runs/<run>/L2-harness/test-report.json",
    "timeout_seconds": 1800,
    "coverage": {
      "command": "python3 tools/run_coverage.py --report .sancai/runs/<run>/L2-harness/coverage.json",
      "report": ".sancai/runs/<run>/L2-harness/coverage.json",
      "core_globs": ["src/core/**"],
      "minimum_core_percent": 80,
      "enforce": true
    }
  },
  "change_policy": {
    "expected_change_allowed": true,
    "protected_globs": ["tests/golden/**", "corpus/**"],
    "max_changed_files": 20,
    "science_audit_above": 0,
    "require_rollback_plan": true
  },
  "integration_policy": {
    "required": true,
    "command": "npm test && npm run smoke",
    "timeout_seconds": 1800,
    "ignore_globs": [".sancai/**"]
  }
}
```

The narrative fields (`problem`, `context`, `approach`, `constraints`,
`assumptions`, `risks`, `definition_of_done`) are optional in the schema but
expected for non-trivial runs. They are what lets the human judge *why* the run
exists; `goal` plus acceptance commands alone does not. The signed HTML brief
renders them together with the recorded alignment choices, `CONTEXT.md`
glossary, and ADRs. Do not write marketing prose — state the concrete problem,
the evidence, and the tradeoff.

Do not hand-write `requirements` here unless the project ledger already contains
those accepted REQs. A new project has no `REQ-001`; `init` rejects unknown
requirements. Initialize the run first, then use
`sancai_requirements.py select` in step 2 to snapshot accepted requirements.

Both `test_policy` and `change_policy` are optional, but a run that touches
golden files, corpora, or stored expected outputs must declare
`change_policy.protected_globs`. `integration_policy` is optional; when
required, a passing G0-R run is mandatory before H3. Reports must live under
`.sancai/runs/<run>/L2-harness/`. See
`${CLAUDE_PLUGIN_ROOT}/references/expected-change.md` and
`${CLAUDE_PLUGIN_ROOT}/references/integration-gate.md` for the full schemas.

`budget` has only three fields: `max_attempts`, `max_human_rounds`, and
`deadline_seconds`. When a limit is exhausted the run becomes `paused`; only
`accept`, `abandon`, and a human-approved `sancai_decide.py budget-grant` remain
available. Per-WO/verifier/no-progress limits are derived from `max_attempts`.

### 1.1 Science routing (automatic)

Do not ask the human whether to use science agents. Run the detector after the
intent draft:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_science.py" detect \
  --intent .sancai/runs/<run>/L3-intent/intent.json --json
```

Write the result into `intent.science` with `required`, `signals`, `reasons`,
`agents`, and `confidence`. If `required=true`, spawn `sancai-researcher` before
asking the human about the intent; if numeric/statistical claims exist, also
spawn `sancai-science-auditor`. Uncertain detection defaults to `required=true`.
The human still signs the final intent and may reject the science decision, but
is not asked to choose the role.

Validate:

- every AC has an executable `run` and a concrete `expect`
- manual AC is forbidden by default; exceptions need a written reason and total ≤ 20%
- reject vague criteria

### 1.2 Design and intent review

After the draft, if it has multiple viable routes, an algorithm/data-model
choice, a new module boundary, or ambiguous AC, spawn `sancai-design-critic`
using the spawn packet above. For ambiguous AC/high-risk work, ask for
`intent-review` mode. Add the returned paths to `intent.research_refs`; the PM
still decides what goes into the intent. Do not ask the human whether to use
these agents.

### 2. Initialize (state=planning)

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" init \
  --run <run> --intent .sancai/runs/<run>/L3-intent/intent.json --session-id "${CLAUDE_CODE_SESSION_ID:-}"
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" activate --run <run>
```

Select the accepted requirements this run covers (optional but all-or-nothing:
once `requirements` is present, every Work Order must bind one):

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" select \
  --run <run> --req REQ-001
```

Work Orders then use `add-wo --req REQ-001`. A Work Order without `--req` is
refused when the intent has a requirements snapshot.

### 3. Align the intent (interactive)

Run the deterministic assessment first:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_intent.py" assess --run <run> --json
```

If it reports `needs_alignment`, resolve each signal with the human, one at a
time:

1. **Gather project context before proposing anything.** Read the repository
   README/docs, recent `git log`, the code and tests under `owned_files`, and
   the project's existing conventions. Candidate options must be grounded in
   this repository, not generic advice.
2. **Draft 2-3 candidate resolutions per signal.** Each candidate states the
   concrete intent, its consequence or trade-off, and which one you recommend
   and why.
3. **Ask through Claude Code's native interactive question UI**
   (`AskUserQuestion`): one signal per question, options = the candidates, and
   the built-in **Other** option is the human's "write my own answer" path.
   Prefix each question with the card's three-line ASCII flow map (`L3` / `L2` /
   `L1`, with `▶ … ◀` on the current step), then add your own ASCII diagram of
   the material the human is checking: for intent, goal, non-goals, acceptance,
   scope and the consequence of each choice; for an escalation, the operation,
   its target and its irreversible effect. Ground the diagram in
   `L3-intent/intent.json`, the card, and repository evidence — not memory. The
   shape is yours to choose; the requirement is that the human can see what they
   are confirming without opening files. Do not dump all questions at once. Do
   not answer for the human.
4. **Write the choices to a JSON array:**

```json
[
  {"code": "vague_term:fast", "choice": "p95 < 300ms under the load test", "source": "proposed"},
  {"code": "non_goals_missing", "choice": "do not change CLI flags", "source": "user"}
]
```

`source` is `proposed` when the human picked a candidate and `user` when they
wrote their own answer.

5. **Record the alignment:**

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_intent.py" record \
  --run <run> --status aligned --session-id "${CLAUDE_CODE_SESSION_ID:-}" \
  --resolutions <path|->          # JSON file, inline JSON, or - for stdin
```

`aligned` is refused unless the array covers every current signal. `--answers`
remains an optional summary and is derived from the resolutions when omitted.

If the ambiguity cannot be resolved before execution, record explicit debt
instead:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_intent.py" record \
  --run <run> --status deferred --session-id "${CLAUDE_CODE_SESSION_ID:-}" \
  --reason "<why this can wait>"
```

Optional term work:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_intent.py" glossary --run <run> --write
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_intent.py" adr --run <run> --title "<decision>"
```

Without an alignment record, `record-intent` and `sign` write an
`intent.alignment` caution and continue in the default advisory mode; strict
mode refuses.

**Anti-patterns:** asking ten open questions in one message, presenting options
that ignore the repository, letting the agent answer its own questions, or
recording `aligned` with choices that do not cover every signal.

### 4. Render the intent card and confirm (human gate H1)

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" intent --run <run>
```

Card creation needs no secret. A card is an integrity-hashed position report;
the human's explicit reply is the gate. The PM's Visual Brief is required in
addition to the card (see `references/visual-briefs.md`).

The card lists each acceptance command and its expected result. Those commands
are what G0 will execute with a shell; the human is approving the exact commands
shown, not just a count.

Render the card, add the H1 intent diagram, then use the interactive question UI
(Start / Edit / Cancel).

- If the human chooses **Start**, record the exact choice:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" record-intent \
  --run <run> --session-id "${CLAUDE_CODE_SESSION_ID:-}" --message "confirmed"
```

  This native path asks the host for Allow when available and creates a cleaner
  audit record. A direct `sancai_state.py sign/record-intent` after a clear
  conversational confirmation is also allowed; it records an advisory when no
  card is used.

- If the human chooses **Edit** or **Cancel**, update the intent or stop; do not
  record an approval.

For high-risk runs (`T3`/`T4`, or `SANCAI_REQUIRE_TTY_SIGN=1`), prefer the card +
`sancai_decide.py sign` path:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" sign \
  --run <run> --session-id "${CLAUDE_CODE_SESSION_ID:-}" --message "confirmed" \
  --card-id <CARD-ID> --card-code <CODE>
```

`sancai_human.py sign` remains the T4/terminal-only option when the repository
requires a real TTY process.

On success, `sign` and `record-intent` write
`<run>/L3-intent/intent.html` and print a deterministic intent map: goal,
non-goals, acceptance commands and expected results, owned scope, selected
requirements, work orders with their file/requirement bindings, budget,
integration/science policy, open questions, the signed snapshot, and the next
command. The command also prints the absolute HTML path and its `file://` URI.

Show the map to the human and give them the HTML link. If the harness has a
browser/view tool, open the URI with it; otherwise show the `file://` link for
the human to click. Do not replace the map with a prose summary or skip straight
to `claim`. The same file can be regenerated at any time with
`sancai_state.py brief --run <run>`.

### 5. Run the loop automatically

After H1 approval, verify the working tree is clean outside `.sancai/`, then
create the run branch once:

```bash
git status --porcelain --untracked-files=no -- . ':(exclude).sancai'
git switch -c "sancai/<run>"
```

If it prints anything, stop: commit or stash the existing tracked work on its
own branch, or ask the human how to proceed. Never carry unrelated changes into
the run branch. `.sancai/` is expected to change during a run; it is excluded
from this check and from every evidence hash, and it is committed at H3. Only
`L2-harness/tokens/` is never committed.

Then run the loop without asking the human to type commands:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" transition --to executing
# If step 2 selected requirements, every Work Order must bind one:
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" add-wo --id WO-001 \
  --files "<exact paths>" --req REQ-001 --reversible true
# Legacy intent without requirements: omit --req.
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" claim --wo WO-001 --by executor
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" progress \
  --wo WO-001 --status doing --item "executor dispatched"
```

Then spawn **`sancai-executor`** with:

- one session for this Work Order (reuse for fixes/retries, fresh for the next WO)
- the Work Order id and `owned_files`
- the acceptance criteria excerpt
- `${CLAUDE_PLUGIN_ROOT}/references/design-principles.md`
- `${CLAUDE_PLUGIN_ROOT}/references/coding-standards.md`
- `${CLAUDE_PLUGIN_ROOT}/references/comment-standard.md`
- `${CLAUDE_PLUGIN_ROOT}/references/data-model-standard.md`
- `${CLAUDE_PLUGIN_ROOT}/references/verification-standard.md`
- `${CLAUDE_PLUGIN_ROOT}/references/expected-change.md`
- `${CLAUDE_PLUGIN_ROOT}/references/execution-discipline.md`
- `${CLAUDE_PLUGIN_ROOT}/references/git-workflow.md`
- `${CLAUDE_PLUGIN_ROOT}/references/progress-updates.md`

If the Work Order intentionally changes a protected path, the executor submits
an EC draft through `sancai_change.py propose`. Do not let it edit the draft
after the first G0 run: G0 freezes the draft under L2 and G3 rejects drift.

After the executor reports:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_check_ac.py" --run <run> --wo WO-001
```

G0 now runs `test_policy.command` and coverage separately, classifies declared
failures, and freezes the EC manifest. Inspect `tests`, `coverage`,
`integrity_violations`, `expected_changes`, and `regressions` in the evidence
before preparing the verifier.

Optionally prepare a one-time token bound to this Work Order's current evidence.
It is an audit aid, not a requirement:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" verifier-prepare \
  --run <run> --wo <WO-ID>
```

If used, pass the printed `<token-id>:<token-value>` pair to the verifier; it may
use it as `--verifier-token` when writing the verdict. The file stores only a
hash, so reading the token directory does not reveal the value. Without a token,
the verdict records a `verdict.no_token` advisory and continues.

Then spawn **`sancai-verifier`** as a fresh one-shot `Task`/`Agent` with the raw evidence + AC + diff (never the executor's narrative, and never a session that saw earlier work). The verifier writes its verdict through `sancai_verdict.py` with a fresh `--context-id` (different from the executor and its claim) and a `--prompt-hash`; a pass verdict carrying a blocker/critical finding records a strong advisory (strict mode rejects).

If `intent.science.required` or `evidence.science_required` is true, spawn
`sancai-science-auditor` as another
fresh one-shot instance and record its audit through
`sancai_science.py record-audit`. The gate requires a
`pass` audit for every Work Order; `fail` sends the WO back, and
`unverifiable`/missing blocks it. When ECs exist, the audit must list their ids
so the gate can verify coverage.

Then:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_gate.py" --run <run> --wo WO-001 --apply
```

When the last WO verifies, the gate moves the run to `integrating` if
`intent.integration_policy` requires it, otherwise directly to `reviewing`
(legacy). In `integrating`, run the harness-owned integration gate:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_integration.py" check --run <run>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" transition --to reviewing
```

If integration fails, the run stays `integrating` and the failure blocks H3.
Return to execution with a concrete integration Work Order:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" transition --to executing
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" add-wo --integration \
  --id WO-INT-001 --files "<exact paths>" --reversible true
```

`WO-INT-*` goes through claim, executor, G0, and G3 like any other Work Order.
Do not hand-edit integration evidence. See
`${CLAUDE_PLUGIN_ROOT}/references/integration-gate.md`.

### 5. Stop only on the three triggers

Ask the human only when:

1. **irreversible** — delete, force-push, pay, deploy, change permission
2. **out_of_scope** — outside `owned_files`, new dependency, production access
3. **spec_ambiguous** — AC conflict or missing definition

Everything else (style, naming, normal test failures, reversible refactors) is the executor's job.

If an escalation reveals work that should not enter this run, capture it in the
run-local staged backlog instead of widening scope:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" capture \
  --title "<discovery>" --type finding --priority P2 \
  --source "run:<run>/WO:<wo>" --relation unrelated
```

Continue the run. A related capture may later be promoted by the human; an
unrelated one stays in the backlog.

### 6. Report

When the run reaches `reviewing`, report:

- Work Orders and gate results
- Requirement coverage (`REQ-*` → verified WOs)
- backlog items captured during the run
- evidence paths
- open findings
- ask for `/sancai accept`

---

## approve (H2)

1. Render the approval card; do not narrate it yourself:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" approve --run <run> --esc <ESC-ID>
```

The card's flow map marks `H2 approve`; keep that map visible when showing the
raw operation below. Before asking, add your own ASCII diagram of the decision:
operation → target → affected surface / diff → irreversible effect → options and
their consequences. Ground every node in the escalation payload or the diff, and
choose the shape that makes the trade-off legible.

If the card says `Missing: Action, Target, ...`, the executor did not record the
operation fields. Stop and paste the raw executor report; do not approve from the
escalation summary alone.

2. Show the **raw operation**: exact action, arguments, target, diff hash, why it is irreversible, what cannot be undone.
3. Require an explicit confirmation word (`confirmed` / `approved` / `yes`) in
   the human's reply. If a card is used, pass its id/code; the human does not
   type or copy the pair. A bare number (`1`) or `ok` is **not** approval for an
   irreversible action.
4. Mark the escalation approved. Prefer the native decision entrypoint; when a
   card was rendered, include its pair:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" approve \
  --run <run> --id <ESC-ID> --message "<verbatim>" \
  --session-id "${CLAUDE_CODE_SESSION_ID:-}" \
  --card-id <CARD-ID> --card-code <CODE>
```

If the human rejects, record the reason instead:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" reject \
  --run <run> --id <ESC-ID> --reason "<verbatim>" \
  --session-id "${CLAUDE_CODE_SESSION_ID:-}"
```

A rejection needs a concrete reason; silence or a bare `no` is not enough.
Direct `sancai_escalate.py approve|reject` after the same explicit confirmation
is allowed and records an advisory when no card is used.

5. Minting a capability token is optional. It is an audit artifact, not a
   requirement; high-risk repos can still use the native prompt:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" mint \
  --run <run> --action "<action>" --diff-sha "<sha>" --ttl 600
```

6. If a token is minted, hand it to the privileged executor. The plugin is not
   a sandbox; the audit trail records the action either way.

---

## accept (H3)

Render the acceptance card before asking for acceptance:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" accept --run <run>
```

The card's flow map marks `H3 accept`; the full upstream path stays visible so
the human accepts the outcome in context, not in isolation. Before asking, add
your own ASCII diagram of what was implemented: changed surface → checks and
evidence → gate/verifier verdicts → what was intentionally left out
(non-goals). This is the "show the finished work" diagram; there is no fixed
format, but every node must trace to a file, command, gate result, or verdict.

The card now prints the evidence detail itself: per-AC status and command, the
evidence file, requirement coverage, Work Order gate/verdict/evidence, findings,
still-open gaps, and non-goals. If any of those lines are missing from your
answer, the acceptance brief is incomplete; do not ask for acceptance.

Preconditions (advisory in default mode, enforced in strict): run is
`reviewing`; integration evidence passed (when the policy requires it); all Work
Orders `verified` or `merged`; every requirement selected in the intent has at
least one verified Work Order; the planning-time ledger baseline is unchanged.

Show only:

- Work Orders and gate results
- AC coverage
- requirement coverage (`REQ-*` → verified WOs)
- backlog items captured during this run
- evidence paths
- open findings
- what was **not** done (non-goals)

Do not show the raw diff unless asked.

Require an explicit acceptance word (`accept` / `accepted` / `confirmed`) in the
human's reply. Prefer the native entrypoint; when a card was rendered, include
its pair. A bare `ok` or `1` is not acceptance.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" accept \
  --run <run> --message "<verbatim>" --session-id "${CLAUDE_CODE_SESSION_ID:-}" \
  --card-id <CARD-ID> --card-code <CODE>
```

The accept card binds the run state, every Work Order state, gate results, the
findings hash, and the closeout plan hash. If verdicts contain findings, review
them with the human before accepting and pass:

```bash
  --ack-findings
```

Major findings should carry exactly one disposition in addition:

```bash
  --ack-findings --disposition "defer:<FOLLOWUP-ID>"    # capture a backlog TODO
  --ack-findings --disposition "waive:<reason>"   # accept the risk explicitly
```

`defer:<FOLLOWUP-ID>` must be a new, unused id. It stages a `finding` TODO in
`L2-harness/project-updates.json`, published to
`.sancai/project/backlog.json` by closeout and sourced to
`run:<run>/WO:<WO-ID>`. It does **not** create a new Work Order in the accepted
run; the human promotes it later if it should be planned.

On success, one closeout transaction publishes staged TODOs, upgrades selected
REQs to `verified`, regenerates the blueprint, and marks the run accepted. If
the process dies mid-closeout, do not re-run accept; resume the journal:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_closeout.py" status --run <run>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_closeout.py" resume --run <run>
```

After closeout, the human commits the published ledger — `requirements.json`,
`backlog.json`, and the regenerated `blueprint.md` under `.sancai/project/` —
as development content. Keep `.sancai/runs/` out of that commit.

Blocking (blocker/critical) findings should stop the acceptance; default mode
records a strong advisory, strict mode refuses. If the human refuses acceptance,
do not record an accept: keep the run in `reviewing` and record their reason.
Verified Work Orders are terminal; rework after H3 requires abandoning this run
and starting a new one. A consumed card is single-use; strict mode rejects a
replay, default mode records an advisory.

Merge/deploy is a separate irreversible action; use `/sancai approve` if needed.

---

## status

Read-only:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" status --run <run>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" status
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_graph.py" position --run <run>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_graph.py" show --run <run>
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_escalate.py" list --run <run>
```

Show:

```
Run: <run>   State: <state>   Layer: <L3/L2/L1>   Progress: <verified>/<total>
Trigger: <ESC-ID or ->
Open escalations: <n>

Acceptance: AC-1 passed, AC-2 failed
Requirements: REQ-001 covered
Work Orders: WO-001 verified gate=verified verdict=pass evidence=...
Findings: 1 (major WO-001)
Open: AC-2 failed
Next: ...
```

When the human says "做到哪了", "实现情况", or "请把需求实现情况图解说明给我",
this is a full **Status Brief**, not a prose recap. Use
`references/visual-briefs.md` and the card/status facts above; include AC, REQ,
WO/gate/verdict/evidence, findings, gaps, non-goals, and next action.

---

## abandon

Abandoning is a legitimate terminal state. It is a human decision: get an
explicit reason, then record it. The native entrypoint is recommended for the
audit trail but not required.

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" abandon \
  --run <run> --reason "<verbatim reason>"
```

Report: run id, reason, what was completed, what remains, evidence paths.
Do not delete `.sancai/runs/<run>/`; the audit trail must survive.


## Status and progress

`/sancai status` prints the state, layer, progress, next step, and open
escalations. For a read-only progress card with recent events, run
`sancai_card.py status --run <run>`; for the audit trail, run
`sancai_graph.py timeline --run <run> --last 20`.
