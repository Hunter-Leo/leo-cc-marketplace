# Discovery heuristics

Goal: find every artifact that looks like part of a prior workflow, without
knowing which workflow it is.

## Exclusions

Never scan or archive:

```text
.git/  node_modules/  dist/  build/  .venv/  venv/  __pycache__/
.sancai/  .pytest_cache/  .DS_Store
```

Do not exclude `.dev/`, `.team/`, `.superpowers/`, `docs/`, or `specs/`; those
are common legacy locations.

## Signals

| Level | Examples |
|---|---|
| Strong (3) | `.dev/`, `.team/`, `.superpowers/`, `docs/superpowers/`, `specs/`, `plans/`, `tasks/`, `adr/`, `decisions/`, `flow.json`, `run.json`, `handoff.md`, `progress.md` |
| Medium (2) | `SPEC.md`, `REQUIREMENTS.md`, `PLAN.md`, `TASKS.md`, `TODO.md`, `ROADMAP.md`, `BACKLOG.md`, `ISSUES.md`, `status:` frontmatter |
| Weak (1) | status table headers, checkbox lists, "Acceptance Criteria", "Work Order", status emoji (`✅`, `▶`, `⏸`, `⏳`) |

A directory with strong signals is a source set. A loose file with medium/weak
signals may be its own source set or join a nearby one.

## Grouping

1. Walk top-down from the repo root.
2. When a directory contains a strong signal, make it a source set and do not
   descend into its children as separate sets.
3. Group files under the same workflow root (for example `.dev/` and `.team/`
   used by the same team run) when their content references each other.
4. Files that cannot be grouped go into an `unknown-<n>` source set.
5. A `README.md` alone is not a workflow; require at least one medium/weak
   signal (status table, checklist, AC section).

## Limits

- Cap candidates at 200 files. Beyond that, process strong and medium signals
  only and record the skipped count.
- Do not follow symlinks outside the repo.
- Do not read binary files, lockfiles, or generated bundles.
- Skip files larger than 1 MiB unless they are the only evidence for a source
  set; record the skip.

## `snapshot.json`

Write this before interpretation:

```json
{
  "schema_version": 1,
  "migration_id": "MIG-20261202T101500Z",
  "created_at": "2026-12-02T10:15:00+00:00",
  "repo_root": "/abs/path",
  "source_sets": [
    {
      "id": "dev-root",
      "guess": "spec-coding",
      "root_rel": ".dev",
      "signals": ["strong:.dev", "medium:TODO.md"],
      "files": [".dev/blueprint.md", ".dev/TODO.md"],
      "shared_with": []
    }
  ],
  "skipped": [
    {"path": "node_modules/x", "reason": "excluded"}
  ]
}
```

`guess` is a hint, not a contract. If unsure, use `"unknown"`.

## Useful commands

```bash
# Candidate files, excluding noise
find . \
  \( -path ./.git -o -path ./node_modules -o -path ./dist -o -path ./build \
     -o -path ./.venv -o -path ./venv -o -path ./.sancai \) -prune -o \
  -type f \( -name 'SPEC.md' -o -name 'TODO.md' -o -name 'ROADMAP.md' \
     -o -name 'flow.json' -o -name 'run.json' -o -name 'blueprint.md' \) -print

# Status tables and checklists
grep -RIn --exclude-dir=.git --exclude-dir=node_modules \
  -E '✅|▶|⏸|⏳|Acceptance Criteria|Work Order' .
```

Prefer `rg` when available; fall back to `grep`/`find`.
