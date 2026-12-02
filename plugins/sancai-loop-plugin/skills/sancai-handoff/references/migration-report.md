# Migration report

Two user-facing documents are generated per migration: `MIGRATION.md` (what
happened and what needs attention) and `INDEX.md` (how to find old requirements
from the new workflow).

## `MIGRATION.md`

```markdown
# Sancai handoff — MIG-20261202T101500Z

## 1. 归档方式
软连接（symlink）。源目录未移动、未删除；`.sancai/` 为本地索引，不入 git。
如需改为“拷贝归档并删除源数据”，请明确告知 Agent。

## 2. 来源

| Source set | Guess | Root | Files | Mode |
|---|---|---|---|---|
| dev-root | spec-coding | `.dev` | 18 | symlink |
| team-root | spec-team | `.team` | 9 | symlink |

## 3. 导入结果

- Requirements: 12 (accepted 9, proposed 3, verified 0)
- Backlog: 30 (pending 26, deferred 3, rejected 1)
- Decisions recorded: 4
- Runtime state dropped: 2 (claims/leases, capability tokens)

## 4. 状态映射

| Legacy | Sancai | Count |
|---|---|---|
| ✅ done | accepted | 8 |
| ▶ in-progress | accepted + pending TODO | 1 |
| ⏳ pending | proposed / pending | 3 |
| blocked | accepted + finding TODO | 1 |

Legacy “done” is **not** `verified`. Sancai verification requires a run and an
independent verifier.

## 5. 需人工确认

1. 导出报表 — status conflict (completed vs blocked). See `.dev/003-export/init.md`.
2. 通知服务 — no acceptance criteria derivable. See `.dev/TODO.md`.

## 6. 未归档 / 跳过

| Path | Reason |
|---|---|
| `docs/old/draft.md` | no workflow signal |
| `node_modules/...` | excluded |

## 7. 后续

1. `/sancai start` 开始新 run。
2. 在 `INDEX.md` 中按旧需求 ID 查找原文。
3. `needs_review` 项在首个 run 的 H1 中确认。

## 8. 运行记录

- Started: 2026-12-02T10:15:00+00:00
- Ledger written: requirements.json, backlog.json
- Blueprint regenerated: yes
- Fusion check: WARN (2 needs_review)
```

## `INDEX.md`

Purpose: map every imported legacy item to its Sancai ID and its archived
source, so a human can find history from the new workflow.

```markdown
# Legacy index — MIG-20261202T101500Z

## Requirements

| Legacy ID | Title | Sancai | Status | Source |
|---|---|---|---|---|
| 001-user-auth | 用户登录 | REQ-001 | accepted | [.dev/001-user-auth/init.md](legacy/dev-root/001-user-auth/init.md) |
| 002-export | 导出报表 | REQ-002 | accepted (needs review) | [.dev/002-export/init.md](legacy/dev-root/002-export/init.md) |

## Backlog

| Legacy ID | Title | Sancai | Type | Status | Source |
|---|---|---|---|---|---|
| todo-12 | 补充登录审计日志 | TODO-001 | feature | pending | [.dev/TODO.md](legacy/dev-root/TODO.md) |

## Decisions

| Title | Source |
|---|---|
| 使用 JWT 而非 session | [.dev/decisions/001-jwt.md](legacy/dev-root/decisions/001-jwt.md) |

## Runtime state dropped

| Source | Fields |
|---|---|
| .team/run/flow.json | claims, leases, scope grants, capability tokens |
```

Rules:

- One row per legacy item, even if skipped (`Sancai` = `—`).
- Links point into `legacy/`, never to the original path (so the index keeps
  working if sources are later purged).
- Use the legacy ID verbatim; do not normalize it.
- Mark `needs_review` in the status column.
