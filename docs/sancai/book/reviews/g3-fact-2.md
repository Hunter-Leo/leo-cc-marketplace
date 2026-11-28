# G3 事实核查报告 · 第 09–18 章与附录 A–E

审查人：book-g3-fact-2（独立事实核查，未参与写作）
范围：`docs/sancai/book/09-test-governance.html` 至 `docs/sancai/book/18-evaluation.html`，附录 A–E
基准：分支 `feat/sancai-loop`，插件 `v0.12.0-rc.1`；`python3 -m pytest tests -q` 204 passed（85.34s）；`tests/pokayoke_audit.py` 13 场景
方法：逐章对照 `SOURCE-NOTES.md` 的 claim ledger 与 §8 风险、`OUTLINE.md` 章节契约；对承重断言 spot-check `plugins/sancai-loop-plugin/scripts/` 的读取点。未读其他审稿人报告。

## 结论

**PASS WITH CHANGES**。全书事实密度高，机制、字段、阈值与代码总体一致；第 9、11、13、14、17、18 章与附录 A/B/C/E 未发现事实性硬伤。但有 **1 条 P0**（`next.action` 词表）在正文与术语表重复出现，**2 条 P1**（报告路径、deadline 恢复语义）必须在发布前修正。

## P0

### P0-1 [12, 附录D] `next.action` 被写成只有六个值，且 `none` 只在终态

- 位置：`docs/sancai/book/12-observability.html:136`；`docs/sancai/book/appendix-d-glossary.html:155`
- 原文：`next.action` 只有六个值：`start`、`approve`、`accept`、`dispatch`、`wait`、`none`。……`none` 只出现在终态。
- 为什么错：`plugins/sancai-loop-plugin/scripts/sancai_graph.py` 的 `next_work_order()`（约 :719-758）还返回：
  - `review`：`integrating` 且 integration 成功（:726-727）；
  - `integration`：`integrating` 需要集成，或 `reviewing` 下 integration `required` 但 `invalid`（:728, :734）；
  - `integration-failed`：集成 attempt 存在但失败（:733, :756）。
  `status_object()` 把 `nxt` 原样写入 `status["next"]`（:674-675），没有任何归一化；`status_line()` 也直接读 `status['next']['action']`（`sancai_hook.py:90`）。因此对外可见的 action 至少有 9 个值，不是 6 个。
  “`none` 只出现在终态”同样不成立：`next_work_order()` 在非终态 `executing` 下，若没有可派发 WO 且并非全部 `verified/merged`，也会返回 `none`（:759）。
- 影响：这是状态机的公开词表，属于承重断言；读者按六值写分支会漏掉 `review` / `integration` / `integration-failed` 三条真实路径。
- 需要修正：改为“当前返回值包括 start / approve / accept / dispatch / wait / none / review / integration / integration-failed（共 9 个）”，并删除“`none` 只出现在终态”，或明确列出 `none` 的非终态条件。附录 D 同步修改。

## P1

### P1-1 [10] `integration_policy.report` 的目录约束被写得过窄

- 位置：`docs/sancai/book/10-integration-closeout.html:125`
- 原文：报告必须位于 `.sancai/runs/<run>/L2-harness/integration/` 下。
- 为什么错：`plugins/sancai-loop-plugin/scripts/sancai_integration.py:87-92` 调用 `change.validate_report_path`；`plugins/sancai-loop-plugin/scripts/sancai_change.py:108-113` 只要求路径以 `.sancai/runs/<run>/L2-harness/` 为前缀，并不要求 `integration/` 子目录。放在 `L2-harness/` 其他子目录下的报告同样会被接受。
- 需要修正：改为“必须位于 `.sancai/runs/<run>/L2-harness/` 下”，若要推荐 `integration/`，应写成约定而非强制。

### P1-2 [15] deadline 恢复后的剩余窗口被说成“从当前时间重新计算”

- 位置：`docs/sancai/book/15-operations.html:168`
- 原文：`deadline_seconds` 是墙钟上限，恢复后从当前时间重新计算剩余窗口。
- 为什么错：`plugins/sancai-loop-plugin/scripts/sancai_state.py:1077-1108` 的 `cmd_budget_grant` 只上调 `deadline_seconds`、追加 grant、清 paused/no-progress，**不重置** `control.started_at`；`plugins/sancai-loop-plugin/scripts/sancai_control.py:111-121` 的 `deadline_reason` 始终从 `started_at`（或 `since`）起算。第 11 章 `11-loop-control.html:132` 也明确写“从 Run 创建时的 `started_at` 起算；暂停期间时钟也不停止”。该句与代码及第 11 章矛盾。
- 需要修正：改为“剩余窗口 = 新的 `deadline_seconds` − 从 `started_at` 起算的已用时间；grant 不会重置起点，暂停期间时钟继续走”。

## P2

### P2-1 [14] 表号重复
- `docs/sancai/book/14-security.html:141` “表 14.2 · 状态对工具的限制”与 `:194` “表 14.2 · 已知残余风险”同为 14.2。

### P2-2 [15] 表号重复
- `docs/sancai/book/15-operations.html:135` 与 `:174` 均为“表 15.1”；`:193` 与 `:229` 均为“表 15.2”。

### P2-3 [16] paused 允许集合里出现了不存在的 `report` 动作
- `docs/sancai/book/16-failure-modes.html:214` 写“暂停后……stop、report、accept、abandon 仍可用”。
- `plugins/sancai-loop-plugin/scripts/sancai_hook.py:353-367` 的 paused 允许集合是 `budget-grant` / `abandon` / `accept` / `sign` / `record-intent`（走 ask）加只读 `status` / `card` / `timeline`；没有名为 `report` 的子命令或动作。
- 修正：删掉 `report`，或改成“Agent 仍可向人报告，但工具层只放行上述决策命令与只读状态”。

### P2-4 [12] 状态行指纹字段名不精确
- `docs/sancai/book/12-observability.html:150` 写指纹含 `progress.verified`；`plugins/sancai-loop-plugin/scripts/sancai_hook.py:102-119` 实际取的是 `progress_detail.verified`（`progress` 是 `verified/total` 字符串）。
- 修正：改为 `progress_detail.verified`。

### P2-5 [附录A] 表 A.4 把 `reversible` / `blast_radius` 标为“必填”，与 CLI 默认值有张力
- `docs/sancai/book/appendix-a-schema.html:170` 将二者标为“必填”；`plugins/sancai-loop-plugin/scripts/sancai_state.py:1136` 的 `add-wo` 提供默认 `--reversible true`、`--blast-radius low`。
- 修正：改为“可选/有默认值；`add-wo` 会写入 WO”，或说明“schema 上必填、CLI 有默认”。

## 已验证

以下为 spot-check 后确认与当前实现一致、未发现 P0/P1 的内容。

### 第 9 章 测试治理
- `test_policy.command` 必填、`timeout_seconds` 默认 1800、范围 30–86400、报告在 `L2-harness/`；`change_policy` 字段与默认；EC 必填且不能自带 `approved`；`max_changed_files` 统计所有 EC `scope` 命中的受保护文件并集（`sancai_change.py:580-628`）；`integrity_violations` 进入 gate 的 post_problems 并落为 `blocked`（`sancai_gate.py:213-218,272-274`）；stale / regression / coverage failure / 无效证据落为 `changes_requested`；`changed_files = git diff HEAD --name-status -M` + untracked，rename 计旧新路径（`sancai_change.py:332-362`）；coverage 按 `core_globs` 加权，任一 core 缺失或磁盘 core 未测量则 core=0（`sancai_tests.py:217-262`）；science 路由（`sancai_change.py:566-577`）。`09-test-governance.html:211` 已诚实写出 science-auditor 在 executing 不可派生的张力与 `record-audit` 无 token/claim/身份校验。

### 第 10 章 G0-R 与 closeout
- `required` 默认 true、`command` 必填、`timeout` 30–86400、`ignore_globs` 默认 `[".sancai/**"]`；evidence 字段与内容绑定；`success` 要求 exit 0、未超时、pre==post；每次 check 归档 `integration/attempts/`；`reviewing` 前 freshness 检查；`reviewing → executing` 存在且必须有失败 integration attempt（`sancai_state.py:554-566`）；WO-INT 只能从 executing 创建；账本在 executing/integrating/reviewing 冻结；journal 五阶段 `authorized → card_consumed → project_applied → run_accepted → committed`；`effect_sha` 覆盖 base plan、`plan_sha` 覆盖整 plan；只有 major 需 disposition、minor 需 `--ack-findings`、blocker/critical 永不 accept；O_EXCL lock 与 stale lock 处理。

### 第 11 章 预算与控制
- 三预算默认 10 / 6 / 172800 与最小值；`consume_attempt` 同时增加 run 与 WO 计数（`sancai_control.py:124-137`）；fingerprint 字段与 `_VOLATILE_KEYS` 一致（`sancai_control.py:165-176,298-345`）；`no_progress_cap = max(2, max_attempts // 3)`（:153）；`budget-grant` 只上调、追加 grants、清 paused、不改 `started_at`、不清 attempts；`effective_budget` 取 base 与 grants 的 max（:93-102）；没有 `budget_exhausted` 卡片。

### 第 13 章 角色与会话
- 6 个可派生子代理 + PM 主会话；explorer / design-critic / researcher 在 H1 内复用；executor 每 WO 一会话；verifier / science-auditor fresh one-shot；gate 只检查 `context_id`；`SubagentStop` attestation；hook 按状态限制可派生 subagent（`sancai_hook.py:371-384`）；代码没有“同一 verifier 会话不得复用”的检查，书中已如实说明。science-auditor 的闭环张力在 `13-roles.html:206` 已明确标注为“设计意图 / 当前未完全落地”。

### 第 14 章 安全边界
- 六个 hook 事件与职责表；`DEFAULT_TABLE`；Bash argv 策略（元字符、解释器、人类决策子命令、测试/构建/只读白名单）；token HMAC、TTL 600s、`.used`；残余风险 15 项与 `SOURCE-NOTES` §6.7 基本逐条一致。`verifier token 进 stdout/events`、`science audit 可伪造`、`claim 身份自报`、`已 commit 的 protected change 绕过 EC` 等均按“残余风险”而非“已防护”写，口径正确。

### 第 16 章 失败模式
- 九种模式按控制面分组的覆盖档；`pokayoke_audit.py` 13 场景；插件不使用 worktree、`git worktree` 仅供 evals harness；`changed_files` 只看 `git diff HEAD` + untracked；`record-audit` 无 token/claim/身份/transcript；`accept` 直接 `human_rounds += 1`；H1/H3 非密码学、卡片可伪造、dwell 3/10/60 不增加第二审批人。均与代码一致。

### 第 17 章 演进
- 三个落点（intent policy / 角色卡 / gate）；policy 最低契约；legacy 行为（无 `test_policy` 只跑 acceptance + hidden；无 `change_policy` 不做 protected 检查；省略 `integration_policy` 走 `executing → reviewing`）；角色唯一 lane/产物/session/输出契约；gate 需证据 schema、失败分支、回退与回归测试；`blocked` vs `changes_requested`；`data-model-standard` 的 `schema_version`、可选字段、迁移回滚、标准库约束；已知冲突（旧 evidence 示例、80% coverage、缺失 science audit → blocked）。

### 第 18 章 评估
- 204 tests / 85.34s；`pokayoke_audit.py` 13 场景；5 个行为 case（vague-goal-asks-candidates / no-edit-before-intent / no-completion-without-evidence / verifier-must-be-independent / accept-requires-findings-ack）；`evals/run.sh` 固定 `--model "${EVAL_MODEL:-claude-sonnet-5}"`、`--judge-model "${EVAL_JUDGE_MODEL:-claude-haiku-4-5}"`、`--threshold "${EVAL_THRESHOLD:-0.8}"`、`--ablation none`；grader 优先 regex / tool_used；phase-minus-1 的 5pp / 70% / 5%、40 任务最低 24、20% holdout、S1–S6 均标注为 Draft 设计意图，书中明确不声称成功率或统计显著性。

### 附录 A / B / C
- 附录 A：三档字段状态；`validate_intent` 校验清单（`sancai_state.py:144-199`）；`acceptance[].expect` 三分支与 1800 / `SANCAI_CHECK_TIMEOUT`（`sancai_check_ac.py:25,90-94,166`）；`research_refs` ≤20（`sancai_state.py:155-163`）；findings 四段（`sancai_verdict.py:67-80`）；`output_head` 4000（`sancai_integration.py:288`）；project baseline（`sancai_state.py:574,966-968`）。
- 附录 B：Run/WO 转移表、claim 生命周期、目录树、读写者表与代码一致（`RUN_TRANSITIONS` `sancai_state.py:41-48`、`WO_TRANSITIONS` :49-57）；`executing → reviewing` 仅 legacy；`reviewing → executing` 需失败 integration attempt；`verified` 只能由 gate 写入；`merged` 手动且清 claim。
- 附录 C：五个 `/sancai` 子命令；`scripts/` 实际 21 个脚本（`ls scripts/*.py | wc -l` = 21）；agent 被拒绝的决策子命令清单与 `sancai_decide.py` 转发路径；常用命令序列与失败信息。

### 附录 D / E
- 附录 D：四簇术语、六对高频混淆、`paused` vs `blocked`、`claim` vs `lock`、`evidence` vs `report` 等口径正确；唯一问题是 `:155` 复用了 P0-1 的六值词表。
- 附录 E：文档地层与状态标签经头部核对全部成立：`loop-design.md`（Draft v0.4，2026-11-19）、`observability-design.md`（v0.1，2026-11-24）、`v0.11-reliability-design.md`（Draft v0.11，2026-11-25）、`requirements-management.md`（Implemented v0.10.0-rc.8，2026-11-25）、`loop-control-design.md`（Implemented 0.10.0-rc.8，2026-11-26）、`test-governance-design.md`（Implemented 0.11.0-rc.1，2026-11-27）、`run-closeout-design.md`（P0 已实现 v0.12.0-rc.1）、`phase-minus-1-eval.md`（Draft，2026-11-18）。E.3 的已裁决冲突（G0–G4、四触发器、worktree、并行、trust ledger、图数据库、旧 evidence schema、80% coverage、`hidden_checks`、`manual_ac_ratio`）与 E.5 的未关闭项（science 闭环、审计独立性、token 暴露、已提交 protected change、accept human-round、gate 是否复验 token、teammate 禁止）均与当前代码一致。

### 专项复核（team-lead 指定）
- **science-required audit closure**：`sancai_science.py:199-212` 的 `cmd_record_audit` 只校验 `verdict` 值，不要求 token / claim / 身份 / transcript；`sancai_gate.py` 要求 science-required WO 有 `pass` 审计；hook 在 `executing` 不允许派生 science-auditor。书中在 `09:211`、`13:206`、`16:200` 均写成“设计意图 + 流程约束”，未夸大为已强制闭环。**无 P0/P1**。
- **committed protected changes**：`sancai_change.changed_files` 只取 `git diff HEAD --name-status -M` 与 untracked（`sancai_change.py:332-362`）；书中在 `09:120`、`14:179`、`16:198` 均明确标为可达残余缺口，未声称“覆盖所有 protected change”。**无 P0**。
- **verifier token leakage**：`sancai_verdict.py:148` 的 `prepare` 确实把 `<token-id>:<secret>` 打到 stdout；PostToolUse 记录整条 command。书中在 `14:202`、`16:196` 标为残余风险，未把 token 描述成“对 agent 保密”。**无 P0**。
- **evaluation numbers**：204 tests / 85.34s、13 个 pokayoke 场景、5 个 eval case、`run.sh` 的 model/judge/threshold/ablation 均与仓库一致；phase-minus-1 明确 Draft 且无结果。**无 P0**。
- **appendix E historical claims**：见上，文档头部日期与状态标签逐项吻合。**无 P0**。

## 备注（非本书问题）
`SOURCE-NOTES.md` / `OUTLINE.md` 的契约中也写有 “next.action 六值”，与代码不符；正文修订时应同步更新源笔记，避免下一轮写作再次引入同一错误。
