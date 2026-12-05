# Visual Briefs

PM owns every human-facing brief. The harness card gives the position; the PM
adds the decision material. A card alone is not a brief, and prose alone is not
a brief.

## 1. The rule

**No Visual Brief, no decision. No Visual Brief, no completion claim.**

This applies to:

- H1 intent confirmation
- H2 irreversible / out-of-scope / ambiguous escalation
- H3 acceptance
- any answer to "做到哪了", "实现情况", or "请把需求实现情况图解说明给我"

The brief must let the human check the thing in front of them without opening
files. Ground every line in one of:

1. the rendered card from `sancai_card.py`
2. `sancai_facts` data exposed by the accept card or `status` (`brief`)
3. a file, command, gate result, verdict, or event in the repo

Never reconstruct facts from memory. If a fact is missing, write `Missing:` and
say what is missing; do not fill the gap with a guess.

## 2. Decision Brief

Before any human decision, render the card first:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" current --run <run>
```

Then add the PM's own ASCII brief. There is no fixed drawing format; the
required content is:

```text
Position      where this decision sits in L3 → L2 → L1
Trigger       what happened that requires a human
Settled       facts already verified (paths, counts, hashes, exit codes)
Decision      one sentence: what the human is deciding
Options       each option → consequence → recommendation
Authorizes    what "confirmed/approved/accepted" will cause
Inspect       exact files / commands the human can check
Reply         the exact word or card id/code to return
```

Keep it sized to the decision. A one-line confirmation still needs the position,
the trigger, and the consequence of confirming.

## 3. H1 intent confirmation

The H1 card already renders the signed intent map. The PM's brief must add:

- goal and non-goals
- acceptance criteria in checkable form
- owned scope / files
- risk policy, budget, and science routing
- what each choice (Start / Edit / Cancel) authorizes
- the intent and card paths

Do not summarize the intent map in prose and skip the diagram.

## 4. H2 escalation

Required fields, in this order:

```text
Operation            exact command or action
Target               path / service / resource
Affected surface     files or diff hash
Irreversible effect  what cannot be undone
Rollback             what recovery is possible, or "none"
Options              approve / reject / narrow the plan / details
```

Record them when raising the escalation:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_escalate.py" new \
  --run <run> --wo <WO> --type irreversible \
  --action "<command>" --target "<path>" --diff-sha "<sha>" \
  --irreversible-effect "<effect>" --rollback "<rollback>"
```

If the card prints `Missing: Action, Target, ...`, stop and paste the raw
executor report. Do not approve from the escalation summary alone.

## 5. H3 acceptance

The accept card prints the evidence detail. The PM's ASCII brief must walk:

```text
Changed surface → AC checks + evidence → gate/verdict per WO → findings → non-goals
```

Required content:

- every AC: id, status, command, evidence path
- every selected REQ: covered / partial / uncovered, and the WO that carries it
- every WO: state, gate, verdict, evidence path
- findings: severity, WO, summary, disposition if any
- still-open gaps
- non-goals and captured out-of-scope TODOs
- what accepting authorizes (closeout publishes staged TODOs/REQs)

If any of those is absent, the acceptance brief is incomplete and PM must not ask
for acceptance.

## 6. Status Brief

Trigger phrases:

- "做到哪了"
- "实现情况"
- "请把需求实现情况图解/可视化说明给我"
- any equivalent request for progress

Run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_card.py" status --run <run>
```

The output reads `status["brief"]` from `sancai_facts`: acceptance, requirements,
work orders, findings, gaps, non-goals, captured TODOs, and next action. The PM
must present all of them, not a prose recap.

Minimum shape:

```text
Position / state / progress
AC:      AC-1 passed · AC-2 failed · AC-3 not_run
REQ:     REQ-001 covered · REQ-002 partial
WO:      WO-001 verified gate=verified verdict=pass evidence=...
         WO-002 in_progress gate=- verdict=- evidence=...
Findings: <severity> <WO>: <summary>
Open:    <gaps>
Next:    <action> — <reason>
```

If the run is accepted or abandoned, say so and give the terminal evidence
paths. Do not describe an unfinished run as done.

## 7. HTML escalation

Produce a self-contained HTML report when any of these is true:

- the brief is longer than ~60 lines
- H3 has more than 8 ACs or more than 5 WOs
- the decision changes architecture, scope, risk policy, or science routing
- the human asks for an HTML / visual report

Use `sancai_view.py html --kind status|evidence|... --run <run> --out <path>` for
the harness view, then add the PM's decision/acceptance sections. The HTML must
cite the same facts as the terminal brief; it is not a second source of truth.

## 8. Anti-patterns

- Asking "confirm?" with no position, trigger, or consequence.
- Showing a bare option list before the human has seen the decision material.
- Replacing the card's flow map with a prose summary.
- Saying "all tests pass" without AC ids, commands, and evidence paths.
- Saying "done" when a gate, verdict, or acceptance is still open.
- Calling a status request "almost there" instead of listing gaps and next action.
