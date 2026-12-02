---
name: sancai-handoff
description: "Use when migrating an existing project workflow (spec-team, spec-coding, superpowers, or any custom/unknown process) into Sancai. Discovers legacy requirement docs and runtime artifacts, archives them under .sancai via relative symlinks, imports history into requirements.json and backlog.json, and runs an advisory fusion check. Triggers: 接力, 迁移到 Sancai, handoff, 归档旧工作流, 导入历史需求, migrate to sancai, legacy workflow, spec-team to sancai, spec-coding to sancai."
---

# Sancai Handoff

Migrate a project from **any** prior workflow into Sancai without losing history.

This skill is agent-driven on purpose. Do **not** assume the old workflow came
from this marketplace, and do **not** require a fixed adapter. Read the
repository, understand the old artifacts, and translate them.

## What this skill does

1. Finds legacy workflow artifacts anywhere in the repo.
2. Reads them and extracts requirements, backlog items, decisions, and evidence.
3. Archives the original artifacts under `.sancai/project/migration/<MIG>/legacy/`
   as **relative symlinks**; sources stay in place.
4. Writes the Sancai project ledger (`requirements.json`, `backlog.json`) and
   regenerates `blueprint.md`.
5. Runs an **advisory** fusion check and reports drift, conflicts, and gaps.
6. Tells the user the archive is symlink-based and how to request a copy+purge.

## What this skill does not do

- It does not start a Sancai run. Run `/sancai start` afterwards.
- It does not move, copy, or delete the old workflow directories by default.
- It does not mark legacy "done" work as `verified`; only a Sancai verifier can.
- It does not resolve genuine conflicts for the user; it records them as
  `needs_review`.
- It does not add a migration script or a fixed list of supported workflows.

## Hard rules

1. **No marketplace assumption.** A prior workflow may be spec-team,
   spec-coding, superpowers, a hand-written `SPEC.md`, or something unknown.
2. **Archive everything that looks like a workflow.** If multiple workflows were
   mixed, archive all of them; do not pick one.
3. **Migration is not certification.** A legacy `done` / `completed` /
   `merged` / `verified` maps to `REQ.status = accepted` only. Never write
   `verified`.
4. **No citation, no ledger entry.** Every imported REQ/TODO must cite a real
   path, heading, and quote.
5. **Refuse while a run is active.** If `.sancai/active` points at an unfinished
   run, stop and ask the human to finish or abandon it first.
6. **Symlink by default.** Link the original paths; do not move or delete them.
   Do not auto-copy and do not auto-purge.
7. **`legacy/**` is read-only.** Never edit the source through the archive.
8. **The fusion check is advisory.** It reports `OK` / `WARN` / `INCOMPLETE`; it
   never blocks the handoff. Only the three safety stops below stop the flow.

## Safety stops (the only ones)

- An active Sancai run exists.
- A ledger file exists but cannot be parsed and would be overwritten.
- The user asks to delete source data before a verified copy exists.

For everything else: warn, record, continue.

## Flow

### 0. Preflight

1. Find the repo root: the nearest ancestor with `.git` or `.sancai`.
2. Read `.sancai/active` (JSON with `run`, `state`, `updated_at`). If it is
   present and `state` is not `accepted` / `abandoned`, stop and name the run.
3. Record `git status --short --branch`. Do not commit during migration.
4. Check `.sancai/project/requirements.json` and `backlog.json`.
   - Missing: start from the empty skeletons in `templates/`.
   - Present and valid: merge into them; never overwrite existing IDs or
     statuses.
   - Present and invalid: stop; do not overwrite.

### 1. Discover

Scan the repo for workflow artifacts. Exclude `.git`, `node_modules`, `dist`,
`build`, `.venv`, `venv`, `__pycache__`, `.sancai`, `.pytest_cache`, and
`.DS_Store`.

Use strong, medium, and weak signals; group related files into **source sets**
(one per workflow/root). Unrecognized artifacts become an `unknown` source set
and are still archived.

Write `snapshot.json` with candidates, groups, and exclusions. Read
`references/discovery.md` for the exact heuristics and limits.

### 2. Interpret

For each source set, read the docs and produce items:

```text
legacy_id, title, kind, status_raw, semantic_status,
priority, acceptance[], citations[], source_set, notes
```

`citations[]` entries are `{path, heading, quote}` and must be real. Every item
that enters the ledger needs at least one citation. If a legacy "done" item has
no acceptance criteria, derive a verifiable one from the cited text and mark
`ac_derived: true`; if that is impossible, put it in `needs_review` and
continue. Read `references/interpretation.md`.

### 3. Normalize

Merge all source sets:

- Dedupe by normalized title + cited file set + nearby legacy ID.
- Keep all provenance; never discard a conflicting source.
- Conflicts (same item, different status/priority) go to `needs_review`; do not
  auto-adjudicate.
- Allocate `REQ-NNN` / `TODO-NNN` after the existing `next_req` / `next_todo`.
- Set `source` to `MIG-<id>:<legacy-id>`.
- Map statuses with the table in `references/ledger-schema.md`.

### 4. Human gate

Present one plan and ask for approval (use the native question UI when
available). The plan shows:

- source sets and file counts;
- proposed REQs and TODOs, including conflicts and `needs_review`;
- archive links that will be created;
- ledger files that will be written or merged;
- the advisory nature of the fusion check.

One approval is enough. After approval, do not interrupt again except for the
safety stops, a suspected secret, or an explicit copy/purge request.

### 5. Apply

Write the migration artifacts under
`.sancai/project/migration/<MIG>/`:

```text
MIGRATION.md  INDEX.md  MIGRATION.json  snapshot.json
plan.json     journal.json  fusion-check.md  legacy/
```

Then:

1. Merge the ledger carefully (see `references/ledger-schema.md`). Write atomically
   (temp file + rename) and `chmod 600`.
2. Create **relative symlinks** under `legacy/` to the original paths. Reject
   targets outside the repo. If symlinks are unavailable, fall back to a copy
   and record `mode: "copy-fallback"`.
3. Run the existing blueprint generator:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" blueprint
   ```

4. Write `MIGRATION.json` with `archive.mode`, link entries, `tree_sha`, and
   counts. Write `journal.json` with what was actually done.

Read `references/archive.md` before creating links.

### 6. Fusion check

Run the checklist in `references/fusion-check.md` and write
`fusion-check.md`. It is **advisory**:

- `OK`: core checks pass.
- `WARN`: non-core issues (broken link, drift, `needs_review`, blueprint gap).
- `INCOMPLETE`: core files missing or unparseable. Fix once and re-run; if still
  incomplete, report the caveat and continue.

Never refuse to hand off because the check is not `OK`.

### 7. Handoff

End with this notice (fill in the migration ID):

```text
归档方式：软连接（symlink）。
源目录未移动、未删除；.sancai/ 为本地索引，不入 git。

如需改为“拷贝归档并删除源数据”，请明确告知 Agent，例如：
  "把 MIG-<id> 的归档改为拷贝，并删除源数据"
Agent 会先拷贝并校验哈希，再二次确认后删除源。
```

Then tell the user the next step is `/sancai start`, and point them at
`INDEX.md` for history lookup.

## Ledger summary

See `references/ledger-schema.md` for the exact JSON. Key points:

- `requirements.json`: `{schema_version, next_req, requirements}`.
- `backlog.json`: `{schema_version, next_todo, items}`.
- `REQ` fields: `id`, `title`, `status`, `priority`, `source`, `acceptance`,
  `depends_on`, `notes`, `created_at`, `updated_at`, `history`.
- `TODO` fields: `id`, `title`, `type`, `priority`, `status`, `relation`,
  `source`, `notes`, `req`, `created_at`, `updated_at`, `history`.
- `provenance` is an extension field; keep it in the REQ and mirror it in
  `MIGRATION.json`.
- Legacy completed → `accepted`; never `verified`.

## Archive summary

See `references/archive.md`. Key points:

- Link the source-set root (or a virtual directory of per-file links).
- Use relative links; verify they resolve inside the repo.
- Compress shared targets: link `.dev` once even if two workflows used it.
- Never edit through the archive.
- `materialize --copy` and `purge-source` are **explicit user requests only**.

## References

- `references/discovery.md` — scan heuristics and `snapshot.json`.
- `references/interpretation.md` — item extraction and citations.
- `references/normalization.md` — merge, dedupe, conflicts, IDs.
- `references/ledger-schema.md` — exact ledger JSON and status mapping.
- `references/archive.md` — symlink layout, hashes, materialize/purge.
- `references/fusion-check.md` — advisory checklist and output.
- `references/migration-report.md` — `MIGRATION.md` and `INDEX.md` templates.
- `templates/` — start-from skeletons.
