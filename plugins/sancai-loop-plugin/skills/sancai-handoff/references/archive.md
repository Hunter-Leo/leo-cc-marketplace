# Archive

Goal: preserve every legacy workflow source as a findable, read-only view
inside Sancai, **without moving or deleting it**.

Default mode is `symlink`. Copy mode and source deletion are explicit,
separate, human-requested operations.

## Layout

```text
.sancai/project/migration/<MIG>/
  MIGRATION.md
  INDEX.md
  MIGRATION.json
  snapshot.json
  plan.json
  journal.json
  fusion-check.md
  legacy/
    <source-set-id>/              -> ../../../../../.dev
    <source-set-id>-files/        (virtual dir of per-file links)
```

Link targets are **relative** and must resolve inside the repository root.
Never link an absolute path, and never link outside the repo.

## Creating links

For a source set that is one directory:

```bash
MIG=.sancai/project/migration/MIG-20261202T101500Z
mkdir -p "$MIG/legacy"
ln -s "$(python3 -c 'import os,sys; print(os.path.relpath(sys.argv[1], sys.argv[2]))' .dev "$MIG/legacy")" \
      "$MIG/legacy/dev-root"
```

For scattered files, create a virtual directory and link each file:

```bash
mkdir -p "$MIG/legacy/scattered-files"
ln -s ../../../../../SPEC.md "$MIG/legacy/scattered-files/SPEC.md"
```

Rules:

- One link per unique target. If two workflows used `.dev`, link it once and
  record both source sets in `shared_targets`.
- Reject targets outside the repo root (`realpath` check).
- Do not link `.sancai/` itself, `.git/`, or excluded build/vendor dirs.
- Do not follow symlinks when discovering; link the symlink's in-repo path.
- If the filesystem cannot create symlinks, copy instead and set
  `archive.mode = "copy-fallback"`; tell the user.

## `MIGRATION.json`

```json
{
  "schema_version": 1,
  "migration_id": "MIG-20261202T101500Z",
  "created_at": "2026-12-02T10:15:00+00:00",
  "repo_root": "/abs/path",
  "archive": {
    "mode": "symlink",
    "root": ".sancai/project/migration/MIG-20261202T101500Z/legacy",
    "entries": [
      {
        "source_set": "dev-root",
        "link_rel": "dev-root",
        "target_rel_repo": ".dev",
        "type": "dir",
        "resolved_inside_repo": true,
        "tree_sha": "sha256:..."
      }
    ],
    "shared_targets": {".dev": ["dev-root", "team-root"]}
  },
  "ledger": {
    "requirements": ".sancai/project/requirements.json",
    "backlog": ".sancai/project/backlog.json",
    "blueprint": ".sancai/project/blueprint.md",
    "counts": {"requirements": 12, "todos": 30}
  },
  "dropped_runtime_state": [
    {"source_set": "team-root", "path": ".team/run/flow.json",
     "fields": ["leases", "claims", "scope_grants", "capability_tokens"]}
  ],
  "needs_review": [
    {"title": "导出报表", "reason": "status conflict: completed vs blocked",
     "citations": [{"path": ".dev/a.md", "heading": "## 导出报表"}]}
  ]
}
```

`tree_sha` is deterministic: sort relative paths, hash `path\0file_sha256\n`
for regular files, excluding `.git`, `node_modules`, `dist`, `build`, `.venv`,
`__pycache__`. It is used only for drift detection.

## Verify

For every entry:

1. `os.path.realpath(link)` is inside `repo_root`.
2. The target exists.
3. The link is relative.
4. Recompute `tree_sha`; if it differs, report drift (advisory).

## `materialize --copy` (explicit user request only)

Triggered only when the user says something like "把归档改为拷贝". Steps:

1. Copy each target to a temp dir next to the link, preserving mode and
   timestamps (`cp -a` or `rsync -a`).
2. Verify every file's sha256 against the link's current tree; abort on
   mismatch.
3. Replace the symlink with the copied directory (`mv`), then remove the link
   entry.
4. Update `MIGRATION.json`: `archive.mode = "copy"`, record `copied_at` and
   `copy_verified: true`.
5. Append to `journal.json`.
6. Do not delete the source yet. Tell the user the copy is verified and ask for
   a second confirmation before any deletion.

## `purge-source` (explicit user request + second confirmation only)

Preconditions: `archive.mode == "copy"`, `copy_verified == true`, link target
removed, source path inside repo, no active run.

1. Show the exact paths to be deleted and the verification result.
2. Ask a second, explicit confirmation.
3. Delete with `rm -rf` only those paths; record each in `journal.json`.
4. Never delete a path that is also linked by another migration or referenced
   by a non-migration file.
5. If anything is ambiguous, stop and report.

## Forbidden

- Auto-copying on migration.
- Auto-deleting any source.
- Editing files through `legacy/**`.
- Archiving secrets (`.env`, keys, tokens). Move suspicious files to
  `needs_review` and tell the user; never copy their content into reports.
