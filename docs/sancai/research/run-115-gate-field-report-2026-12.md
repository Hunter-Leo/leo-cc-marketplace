# Sancai 0.13.0-rc.2 实地运行反馈：run 115（corpus gate provenance）

- 日期：2026-12-04 ~ 2026-12-05
- 插件版本：`sancai-loop-plugin` 0.13.0-rc.2（marketplace commit `4ccf40a` 附近）
- 宿主仓库：`protein-studio`（uv workspace，Python 3.11，pytest）
- Run：`115-corpus-gate-provenance`，1 个 Work Order，`test_policy` 为全量 `pytest test/ -q`（约 54 分钟/轮）
- 结论：**流程最终 accepted（H3）、gate verified**；但在不改插件的前提下，G3 gate 对该 run **不可能通过**。本报告记录四处结构缺陷、两处操作层摩擦、复现方法与建议。

---

## 1. 使用经过（时间线）

| 时间 (UTC) | 事件 | 结果 |
|---|---|---|
| 12-03 02:15 | H1 签 intent（v3），创建 WO-001 | planning → executing |
| 12-03 ~07:00 | G0 第一、二轮 | 发现 AC-3 命令 12 deselected（`addopts -m 'not corpus'`），经 H1 补签加 `-m corpus` |
| 12-03 09:47 | G0 第三轮 | 4/4 AC、全量 3685 passed；verifier pass（2 minor） |
| 12-03 09:52 | verifier 写 verdict | **gate 首跑 blocked**：evidence_sha 不符、verdict 早于 evidence、transcript 变化 |
| 12-04 16:22 | G0 第四轮（打补丁后） | evidence stable sha `bc2afcf7…` |
| 12-04 17:54 | gate 第二跑 | G0 完成，但在 apply 阶段 `run is paused: deadline exceeded: 199913s >= 172800s`；且 evidence 中 `expected_change_manifest_sha` 漂移（`fa5c39db…`→`754d4177…`），verdict 再次失效 |
| 12-05 00:58 | 人工批准延长预算；修 claim/freeze；新 token 重写 verdict | evidence stable sha `9eef76cf…`，attestation 匹配 |
| 12-05 01:53 | gate 第三跑 | **verified**，`reasons=[]`；run → reviewing → accepted |

同一条 `test/` 全量套件在这一个 run 内被 G0 执行了 4 次（gate 每次 `--apply` 都会重跑 G0），约 4 小时纯等待。缺陷本身不导致错误结论，但会让 gate 永远 say no，并诱发大量重复执行。

---

## 2. 结构缺陷

### D1 — `normalize_output` 不识别 pytest 汇总行，evidence 每跑必变

- 位置：`scripts/sancai_check_ac.py:32-36`；同函数复制在 `scripts/sancai_tests.py:12-15`
- 机制：只归一化 unittest 的 `Ran N tests in Xs` 与 `in N seconds`；pytest 输出 `13 passed in 0.22s` 原样进入 `checks[].output_sha` / `output_head`。`evidence_sha` 因此在每次重跑时变化。
- 证据：G0 两轮 `report_sha` 完全相同（`4ba19eaa…`），只有 `output_sha` 不同；diff 后仅耗时字符串有差异。
- 影响：`sancai_gate.py:203-211` 每次 apply 都重跑 G0，随后 `:112-113` 用新 evidence 比对 `verdict.evidence_sha`，必然不符。
- 建议修复：在归一化中加 pytest 汇总规则，例如
  `r"(\d+ (?:passed|failed|skipped|deselected|xfailed|xpassed|warnings?)[^\n]*?) in [0-9.]+s(?: \([0-9:]+\))?(?=\n|$)"` → `\1 in <time>s`，并补单测覆盖多段汇总（`35 passed, 3686 deselected in 477.27s (0:07:57)`）。

### D2 — gate 的 evidence 新鲜度校验与“verdict 先写”互斥

- 位置：`scripts/sancai_gate.py:203-211`（无条件重跑 check_ac）、`:112-113`、`:115-119`
- 机制：gate 在验证前重跑 G0；只要 D1 存在，新 evidence 的 sha 与 `collected_at` 都变，于是要求 verdict 既绑定**新** evidence sha、又写于**新** `collected_at` 之后。verifier 只能在 gate 之前写，因此任何真实 run 都失败；gate 内部也没有可插入 verifier 的窗口。
- 自洽条件：`sancai_check_ac.py:317-322` 规定“stable 内容相同则沿用旧 `collected_at`”。修好 D1 后 evidence 字节稳定，该路径才成立。
- 建议：要么按 D1 修归一化，要么让 gate 对“上一轮快照”做实质相等校验（前者更小、且符合 `references/verification-standard.md` 的幂等要求）。

### D3 — attestation 绑定主会话 transcript，sha 必然漂移

- 位置：`scripts/sancai_hook.py:777-792`（取 `payload.transcript_path`）、`scripts/sancai_gate.py:149-154`
- 机制：SubagentStop 载荷里的 `transcript_path` 是**父会话** JSONL；verifier 结束后主会话继续对话，文件持续增长。gate 再比对 `transcript_sha` 时必然不等。
- 证据：attest 里 `transcript` 指向 `~/.claude/projects/.../<主会话>.jsonl`；verifier `stopped_at` 之后该文件新增 465 条记录。
- 建议：绑定不漂移的产物（verdict 文件 sha + evidence sha），或改用 subagent 自己的 transcript 路径；至少不要让可增长的主会话文件参与强校验。

### D4 — `claim` 无条件重置 expected-change freeze，verdict 立即失效

- 位置：`scripts/sancai_state.py` `cmd_claim` 中 `change.reset_freeze(root, run, args.wo)`；`scripts/sancai_change.py:432-520`（manifest 含 `"frozen_at": now()`）、`:558-563`（归档为 `.superseded-*`）
- 机制：verifier 的 Stop hook 只有在 `run.json` 存在 `claim` 时才写 attestation（`scripts/sancai_hook.py:735-738`）。为满足它而 claim 会归档旧 manifest，下一次 G0 重新 freeze，`frozen_at` 改变 manifest sha，evidence 随之改变——verdict 又失效。形成“要 attestation 就得让证据失效”的循环。
- 证据：`expected_change_manifest_sha` `fa5c39db…`→`754d4177…`，其余字段（AC、测试计数、diff_sha、changed_files）逐字节相同。
- 建议：仅在真正 rework（WO 非 `for_review`）时 reset freeze；验证用途的 claim 不应影响 G0 证据。

---

## 3. 操作层摩擦

1. **token TTL 600s 短于一次验收命令**：`scripts/sancai_verdict.py` 的 `TOKEN_TTL_SECONDS = 600`；本 run 的 AC-2 单条耗时 482s，verifier 首次 verdict 在 token 过期 27.6s 后写入，`attestation` 被记为 `invalid`。建议 `verifier-prepare` 允许按 `test_policy.timeout_seconds` 设定 TTL，或在 verifier 开始前不签发、写完前才签发。
2. **attestation 依赖 claim 但文档未说明**：SKILL 只要求“起一个全新 verifier”；实际 hook 在 `claim` 为空时静默跳过 attestation，直到 gate 报 `missing verifier stop attestation` 才暴露。建议在 SKILL/verifier 角色卡中写明“验证期间需保持 claim”，或让 hook 从 verdict 推导 WO。

---

## 4. 建议的回归测试

- `normalize_output`：pytest 多段汇总、带 `(0:07:57)`、unittest 旧格式同时覆盖；两次不同耗时的同输出归一化后必须字节相等。
- gate 幂等：同一 worktree 连续两次 G0，第二次必须复用 `collected_at` 且 `evidence_sha` 不变。
- hook attestation：父会话 transcript 增长不应导致 gate 拒绝；verdict 文件 sha 与 evidence sha 仍是硬约束。
- claim/freeze：`for_review` 状态下的 claim 不得改变 `expected_change_manifest_sha`。

---

## 5. 复现材料

- run 目录：`protein-studio/.sancai/runs/115-corpus-gate-provenance/`
  - `L2-harness/g0-fourth.log`（补丁后 G0 完整输出）
  - `L2-harness/gate-second.log`（deadline 暂停）
  - `L2-harness/gate-third.log`（最终 verified）
  - `L2-harness/evidence/WO-001.json`（stable sha `9eef76cf…`）
  - `L2-harness/verdicts/WO-001.json` 与 `L2-harness/verifier/WO-001.attest.json`
- 本地补丁：安装缓存内的 `*.bak-115` 备份（`sancai_check_ac.py`、`sancai_tests.py`、`sancai_gate.py`、`sancai_state.py`）。

> 说明：以上补丁只应用在本机安装缓存，用于让该 run 收口；仓库源码未改动。若采纳，建议连同第 4 节的回归测试一起提交。
