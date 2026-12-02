# Fusion check

Advisory status of the handoff. Run after `apply`; write
`.sancai/project/migration/<MIG>/fusion-check.md`.

**It never blocks handoff.** Fix core failures once, re-run, then report the
caveat and continue.

## Core checks

| # | Check | Failure |
|---|---|---|
| C1 | `requirements.json` parses and `schema_version == 1` | `INCOMPLETE` |
| C2 | `backlog.json` parses and `schema_version == 1` | `INCOMPLETE` |
| C3 | `blueprint.md` exists and was regenerated after the ledger write | `INCOMPLETE` |
| C4 | Every imported REQ/TODO has at least one citation that resolves | `INCOMPLETE` |
| C5 | Every archive link is relative and resolves inside the repo | `INCOMPLETE` |
| C6 | `MIGRATION.json` parses and its counts match the ledger | `INCOMPLETE` |

## Advisory checks

| # | Check | Failure |
|---|---|---|
| A1 | `needs_review` is empty | `WARN` |
| A2 | Every source-set candidate was archived or explicitly skipped | `WARN` |
| A3 | `tree_sha` matches for every link (no drift) | `WARN` |
| A4 | Every `accepted` REQ has non-empty acceptance | `WARN` |
| A5 | No duplicate normalized titles across REQs | `WARN` |
| A6 | `INDEX.md` covers every imported legacy ID | `WARN` |
| A7 | No secret-looking content in migration reports | `WARN` |

## Status

- `OK`: all core checks pass and no advisory findings.
- `WARN`: all core checks pass, at least one advisory finding.
- `INCOMPLETE`: any core check fails. Fix once and re-run; if still failing,
  report and continue with an explicit caveat.

## Output

```markdown
# Fusion check — MIG-20261202T101500Z

Status: WARN
Checked at: 2026-12-02T10:20:00+00:00

## Core
- [x] C1 requirements.json
- [x] C2 backlog.json
- [x] C3 blueprint.md regenerated
- [x] C4 citations resolve (12 REQ / 30 TODO)
- [x] C5 archive links resolve (3 links)
- [x] C6 MIGRATION.json counts

## Advisory
- [ ] A1 needs_review: 2 items
- [ ] A3 drift: .dev/001-user-auth/init.md changed after snapshot
- [x] A4 acceptance present

## Needs review
1. 导出报表 — status conflict (completed vs blocked); see .dev/003-export/init.md
2. 通知服务 — no acceptance criteria derivable; see .dev/TODO.md

## Notes
- Archive mode: symlink
- No source was moved or deleted.
```

Keep it short; link paths instead of quoting large documents.
