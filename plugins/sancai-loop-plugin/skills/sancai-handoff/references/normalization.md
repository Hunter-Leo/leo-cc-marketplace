# Normalization

Goal: turn many interpreted source sets into one coherent Sancai ledger.

## Merge key

Two items are the same when **two of three** match:

1. normalized title (lowercase, trim, collapse whitespace, strip punctuation);
2. the set of cited paths (or their parent requirement folders);
3. a nearby legacy ID (same `001-*`, `REQ-*`, `WO-*`, etc.).

When merging, keep every citation in `provenance`, not just the first.

## Existing ledger merge

If `.sancai/project/requirements.json` or `backlog.json` already exists:

- Load it; never start from empty and overwrite.
- Allocate new IDs after `next_req` / `next_todo`, and also after the highest
  existing numeric ID.
- If an existing REQ has the same normalized title and a compatible status,
  attach provenance to it instead of creating a duplicate.
- Never downgrade an existing `verified` or `in_progress` status.
- Never change an existing `source`; append the migration reference in
  `notes` or `provenance`.
- If the existing file is invalid JSON, stop. Do not overwrite.

## Conflicts

A conflict is:

- same item, different `semantic_status` (for example `completed` vs `blocked`);
- same item, different priority more than one level apart;
- same legacy ID with different titles;
- two source sets claiming the same requirement with incompatible AC.

Do not pick a winner. Write both interpretations to `needs_review` in
`MIGRATION.md` and keep the item out of the accepted ledger if the conflict
affects its status or AC. A `needs_review` item may still have a provisional
`TODO` if it is clearly backlog work.

## ID allocation

- Requirements: `REQ-001`, `REQ-002`, …; `next_req` is one greater than the
  highest allocated.
- Backlog: `TODO-001`, `TODO-002`, …; `next_todo` is one greater than the
  highest allocated.
- IDs are stable for the migration; do not renumber later.
- Keep the legacy ID in `source` (`MIG-<id>:<legacy-id>`) and in `INDEX.md`.

## Status mapping

| Semantic status | Ledger result |
|---|---|
| completed | `REQ.status = accepted`; `history.meta.legacy_status = completed` |
| active | `REQ.status = accepted`; add a `TODO.pending` for remaining work if described |
| blocked | `REQ.status = accepted`; add a `TODO` (`type=finding`, P0/P1) for the blocker |
| planned | `TODO.status = pending` (`feature` or `improvement`) |
| issue | `TODO.type = bug` or `finding`, `status = pending` |
| decision | `MIGRATION.md` only |
| glossary | `.sancai/project/glossary.md` |
| runtime | `MIGRATION.json.dropped_runtime_state` |
| unknown | `needs_review`; do not guess a status |

**Never** map a legacy status to `verified`. Sancai's `verified` is produced
only by the verifier at G3/closeout.

## Provenance

Add to each imported REQ:

```json
"provenance": [
  {"source_set": "dev-root", "path": ".dev/001-user-auth/init.md",
   "heading": "## 需求", "quote": "..."}
]
```

Also mirror the full citation list in `MIGRATION.json` so a consumer that
rejects unknown ledger fields can still find the evidence.

## History

Every imported object starts with a history entry:

```json
{"ts": "2026-12-02T10:15:00+00:00", "event": "migrated",
 "meta": {"legacy_status": "completed", "source_set": "dev-root"}}
```

Use UTC ISO timestamps. Do not fabricate past decision events; the migration is
one event.
