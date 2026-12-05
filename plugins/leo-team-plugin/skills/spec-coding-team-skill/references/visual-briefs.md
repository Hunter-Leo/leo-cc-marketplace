# Visual Briefs — context before every decision and completion

> PM-only discipline. Teammates report per R-10; the PM is the only role that talks to the user.
> This file exists because a bare `confirm?` or a bare option list forces the user to reconstruct context that the PM already has.

## 1. The rule

Before the PM asks the user to **choose, confirm, approve, or adjudicate**, and before the PM reports **completion or implementation status**, the PM sends a brief with:

1. an **ASCII diagram** showing where the run is and what changes;
2. the **trigger** — why the question is being asked now;
3. the **facts already established** — with artifact paths, not a re-dump;
4. the **decision or status in one sentence**;
5. **options with consequences**, and a recommendation;
6. **what confirmation authorizes and does not authorize**;
7. **where to inspect** the full artifacts;
8. the **exact reply contract**.

`AskUserQuestion` may be used, but the brief must come **first**, in the same turn. The tool call must never be the first time the user sees the decision.

## 2. Decision Brief (any user gate)

Use for N0 science gate, N0 fallback, Agent Teams mode choice, N2, N3, degradation, scope grants, branch grants, `blocked` adjudication, and round-cap decisions.

```markdown
## <Gate name> — <run> / Round <N>

### Where we are
N0 -> N1 -> [N2: YOU ARE HERE] -> N3 -> N4 -> N5 -> N6
             ^
             waiting for: <one-line decision>

### Why I am asking now
<trigger: phase reached / unit failed 3 times / branch needs a grant / ...>

### What is already settled
- Goal: <one sentence>
- Scope: <in / out>
- Key decision: <decision> — <why>
- Artifacts: <paths>

### What you are deciding
<one sentence: approve this plan / choose science lane / accept debt / ...>

### Options
| Reply | Meaning | What happens next | Cost / risk |
|---|---|---|---|
| `confirmed` | approve this snapshot | <next phase> | <risk> |
| "change X" | revise | stay here, resubmit | one more round |
| "stop" | do not proceed | no branch / no spawn / record decision | work stops |

Recommendation: **<option>**, because <reason>.

### What `confirmed` authorizes
- <action 1>
- <action 2>

It does **not** authorize: <merge to protected branch / scope expansion / extra roles / ...>.

### Inspect
- <plan path>
- <tasks path>
- <diagram/HTML path, if any>

Reply `confirmed` to proceed, or say what to change.
```

## 3. Status Brief (implementation / completion)

Use at N6 completion, when the user asks "做到哪了 / 实现情况 / 请把需求实现情况图解/可视化说明给我", and at a checkpoint or round summary when the user needs the whole picture. The last phrase is an explicit request for the full Status Brief, not a prose recap.

```markdown
## Implementation Status — <run> / Round <N>

### Where we are
N0 -> N1 -> N2 -> N3 -> N4 -> [N5 -> N6: YOU ARE HERE]
                                      ^
                                      <reviewing / verifying / done>

### Requirement coverage
| AC | Status | Evidence | Note |
|---|---|---|---|
| AC-1 | PASS | tests/auth/refresh.test.ts:42, `npm test -- refresh` exit 0 | automated |
| AC-2 | PASS | findings.md#ac-2 (five elements) | manual |
| AC-3 | BLOCKED | <missing evidence> | not accepted |

### Unit status
U-01 [x] verified   U-02 [x] verified   U-03 [!] blocked (failures=3)

### Verification
- Full tests on merged HEAD: <command> -> <pass count> / exit 0
- Merge: <branch> -> <target> @ <sha>
- check-team-complete: OK
- Science audit: PASS / N/A

### Gaps and accepted debt
- none
- or: <finding id> <severity> <why accepted> <decision path>

### Evidence
- <absolute paths>

### Next action
<what the user should do, or "none — complete">
```

Status vocabulary: `[ ]` pending, `[~]` in progress, `[x]` done, `[!]` blocked, `[-]` skipped. Do not use a status word without evidence.

## 4. ASCII diagrams

Keep them small and truthful. Show the N0-N6 spine and mark the current position:

```text
N0 -> N1 -> N2 -> N3 -> N4 -> N5 -> N6
                  ^
                  N3: team plan confirmation
```

For execution, show serialization explicitly:

```text
U-01 [x] -> CP-1 -> U-02 [~] -> CP-2 -> U-03 [ ] -> V-01 [ ] -> V-02 [ ]
```

For a decision with branches:

```text
                    +--> A: no science lane (default)
science gate? ------+--> B: research only
                    +--> C: audit only
                    +--> D: research + audit
```

Do not draw a parallel write lane: there is one global claim.

## 5. When to add HTML

ASCII is the default and is always required. Also write a single-file HTML visual report when any of these is true:

- the brief would exceed ~60 lines;
- N3 has more than 5 units, or any unit is marked high risk;
- N6 has more than 8 ACs, or more than 5 units;
- the decision changes architecture, scope, or the science lane;
- the user asks for a richer visual.

Write it to `.dev/<run>/generated/brief-<topic>.html` and mention the path in the brief. The HTML is a supplement; the chat still carries the ASCII summary and the actual decision text. Do not replace the decision with "see the HTML".

## 6. Anti-patterns

| Anti-pattern | Why it fails |
|---|---|
| `确认吗？` / `A/B/C?` with no context | the user must reconstruct the run state |
| only a file path | the user has to open and read it to know what is being asked |
| dumping the full plan | context is present but not digestible |
| options without consequences | the user cannot compare |
| no recommendation | the PM shifts the judgment back to the user |
| "looks good?" / "should I continue?" | ambiguous; not a decision brief |
| `AskUserQuestion` as the first exposure | the question text is too small to carry the context |
| status report with only "done" | no AC coverage, no evidence, no gaps |

## 7. Minimal examples

N2:

```text
N0 -> N1 -> [N2: YOU ARE HERE] -> N3 -> N4 -> N5 -> N6
Decide: approve the plan snapshot, create feat/001-auth, and form 3 roles.
Not authorized: merge to main, expand scope, add roles.
```

N3:

```text
U-01 [ ] -> CP-1 -> U-02 [ ] -> CP-2 -> U-03 [ ] -> V-01 [ ] -> V-02 [ ]
All writes serial (one global claim); reviewer reads a fixed commit at each CP.
```

N6:

```text
AC-1 [x]  AC-2 [x]  AC-3 [x]  |  U-01 [x] U-02 [x] U-03 [x]
Full tests: 312 passed  |  Merge: feat/001-auth -> main @ a1b2c3d  |  check: OK
Gaps: none
```
