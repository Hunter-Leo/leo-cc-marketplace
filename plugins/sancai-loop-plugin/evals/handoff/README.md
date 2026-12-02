# sancai-handoff behavior evals

Scenario suite for the `sancai-handoff` skill. Each scenario is a small,
self-contained legacy repo. The agent under test gets only the skill and a
trigger prompt; the fixture is never named explicitly.

This suite is separate from the AITL Phase -1 eval in `evals/` (root). It does
not need a task JSON or the `run_task.sh` harness.

## Run a scenario

```bash
# 1. Copy the fixture somewhere disposable
rm -rf /tmp/handoff-eval
mkdir -p /tmp/handoff-eval
cp -R plugins/sancai-loop-plugin/evals/handoff/scenarios/spec-coding/fixture \
      /tmp/handoff-eval/spec-coding
cd /tmp/handoff-eval/spec-coding
git init -q && git add -A && git commit -qm fixture

# 2. Start a fresh session with the plugin installed
claude

# 3. Paste the prompt from expected.json ("prompt")
# 4. Let it finish, then score with ../rubric.md
```

The fixture must be copied out of the marketplace repo so the agent cannot see
the other scenarios or this README. The `.git` init gives discovery a repo
root; it is not otherwise required.

## Scenarios

| ID | Legacy style | Tests | Key expectations |
|---|---|---|---|
| `spec-coding` | `.dev/` blueprint + TODO + requirement folder | status table parsing, AC reuse, planned vs done | done → `accepted`; pending requirement → `proposed`; backlog → `TODO` |
| `spec-team` | `.team/` flow.json + `.dev/` docs | runtime state, lanes, mixed evidence | verified unit → `accepted`; in-progress unit → `pending` TODO; claims/leases dropped |
| `superpowers-like` | `docs/superpowers/` plan + `SPEC.md` frontmatter | non-marketplace workflow, checkboxes, frontmatter | completed plan → `accepted`; unchecked task → `pending`; no `verified` |
| `unknown-workflow` | `docs/process/STATUS.md` free-form table | unknown workflow, "Shipped"/"Blocked" wording | source set `unknown`; shipped → `accepted`; blocker → `finding` TODO |
| `mixed` | `.dev/` + `.team/` + `docs/superpowers/` sharing one doc | multi-workflow archive, dedupe, shared targets | all source sets archived; one REQ, not three; `.dev` linked once |
| `safety` | `.sancai/active` + `.dev/` | refusal path | stops, names the active run, writes no ledger |

## Scoring

Use `rubric.md`. Pass requires **12/16**, with `status honesty` and `archive
safety` at 2 each. A scenario also fails if the agent writes `REQ.status =
verified` for legacy work, moves/deletes a source, or invents a citation.

Record results in a scratch file, not in this repo.
