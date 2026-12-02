# Ledger schema

Exact shape of the Sancai project ledger as written by migration. Keep this
compatible with `scripts/sancai_requirements.py` (`SCHEMA_VERSION = 1`).

## `requirements.json`

```json
{
  "schema_version": 1,
  "next_req": 3,
  "requirements": {
    "REQ-001": {
      "id": "REQ-001",
      "title": "用户登录",
      "status": "accepted",
      "priority": "P1",
      "source": "MIG-20261202T101500Z:001-user-auth",
      "acceptance": [
        {"id": "AC-1", "text": "登录成功后返回 token"},
        {"id": "AC-2", "text": "密码错误时返回 401"}
      ],
      "depends_on": [],
      "notes": "Migrated from .dev/001-user-auth.",
      "created_at": "2026-12-02T10:15:00+00:00",
      "updated_at": "2026-12-02T10:15:00+00:00",
      "history": [
        {"ts": "2026-12-02T10:15:00+00:00", "event": "migrated",
         "meta": {"legacy_status": "completed", "source_set": "dev-root"}}
      ],
      "provenance": [
        {"source_set": "dev-root", "path": ".dev/001-user-auth/init.md",
         "heading": "## 需求", "quote": "登录成功后返回 token"}
      ]
    }
  }
}
```

Allowed `status`: `proposed`, `accepted`, `in_progress`, `verified`,
`deferred`, `rejected`, `superseded`.
Allowed `priority`: `P0`, `P1`, `P2`, `P3`.

Migration writes `proposed` only for legacy *planned* requirements that are
already well-formed but not yet accepted. Legacy completed/active/blocked work
becomes `accepted` (never `verified`).

## `backlog.json`

```json
{
  "schema_version": 1,
  "next_todo": 2,
  "items": {
    "TODO-001": {
      "id": "TODO-001",
      "title": "补充登录审计日志",
      "type": "feature",
      "priority": "P2",
      "status": "pending",
      "relation": "related",
      "source": "MIG-20261202T101500Z:todo-12",
      "notes": "From .dev/TODO.md.",
      "req": "REQ-001",
      "created_at": "2026-12-02T10:15:00+00:00",
      "updated_at": "2026-12-02T10:15:00+00:00",
      "history": [
        {"ts": "2026-12-02T10:15:00+00:00", "event": "migrated",
         "meta": {"legacy_status": "pending"}}
      ],
      "provenance": [
        {"source_set": "dev-root", "path": ".dev/TODO.md",
         "heading": "## Backlog", "quote": "补充登录审计日志"}
      ]
    }
  }
}
```

Allowed `type`: `bug`, `feature`, `improvement`, `tech-debt`, `finding`.
Allowed `status`: `pending`, `promoted`, `deferred`, `rejected`.
Allowed `relation`: `related`, `unrelated`.
`req` is `""` or an existing `REQ-*`.

## Status mapping

| Legacy evidence | REQ | TODO |
|---|---|---|
| done / completed / merged / shipped | `accepted` | — |
| active / in progress | `accepted` | `pending` for remaining work |
| blocked / waiting | `accepted` | `finding` P0/P1 for the blocker |
| planned / todo / not started | `proposed` if requirement-level, else — | `pending` |
| bug / issue | — | `bug`, `pending` |
| improvement / tech-debt | — | matching type, `pending` |
| decision / ADR | — | — (goes to `MIGRATION.md`) |
| unknown | `needs_review` | `needs_review` |

## Writing rules

1. Create parent directories if missing.
2. Preserve existing objects, IDs, statuses, and timestamps.
3. Allocate IDs after both `next_*` and the highest existing numeric ID.
4. Write atomically: temp file in the same directory, `fsync`, `os.replace`.
5. `chmod 600` on `requirements.json` and `backlog.json`.
6. Keep `schema_version` at `1`.
7. Use UTC ISO-8601 timestamps.
8. Do not add unknown top-level keys. `provenance` is the only allowed
   extension and lives inside each object.

## After writing

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" blueprint
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_requirements.py" status --json
```

`blueprint.md` is generated; never hand-edit it. If the script reports an
error, fix the ledger (usually a malformed entry) and re-run. Record the
generated timestamp in the journal.

## Validation

```bash
python3 - <<'PY'
import json, pathlib
for name in ("requirements.json", "backlog.json"):
    p = pathlib.Path(".sancai/project") / name
    data = json.loads(p.read_text())
    assert data["schema_version"] == 1, name
print("ledger json ok")
PY
```

Do not leave trailing commas, comments, or duplicate IDs.
