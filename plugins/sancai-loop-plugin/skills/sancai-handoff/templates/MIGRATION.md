# Sancai handoff — <MIG>

## 1. 归档方式

<symlink | copy-fallback | copy>

源目录未移动、未删除；`.sancai/` 为本地索引，不入 git。

如需改为“拷贝归档并删除源数据”，请明确告知 Agent。

## 2. 来源

| Source set | Guess | Root | Files | Mode |
|---|---|---|---|---|
| <id> | <guess> | `<root>` | <n> | <mode> |

## 3. 导入结果

- Requirements: <n> (accepted <n>, proposed <n>, verified 0)
- Backlog: <n> (pending <n>, deferred <n>, rejected <n>)
- Decisions recorded: <n>
- Runtime state dropped: <n>

Legacy “done” is **not** `verified`. Sancai verification requires a run and an
independent verifier.

## 4. 状态映射

| Legacy | Sancai | Count |
|---|---|---|
| <status> | <mapping> | <n> |

## 5. 需人工确认

<numbered needs_review items with paths>

## 6. 未归档 / 跳过

| Path | Reason |
|---|---|
| <path> | <reason> |

## 7. 后续

1. `/sancai start`
2. 在 `INDEX.md` 中按旧需求 ID 查找原文
3. 在首个 run 的 H1 中确认 `needs_review`

## 8. 运行记录

- Started: <ts>
- Ledger written: `<files>`
- Blueprint regenerated: <yes/no>
- Fusion check: <OK/WARN/INCOMPLETE>
