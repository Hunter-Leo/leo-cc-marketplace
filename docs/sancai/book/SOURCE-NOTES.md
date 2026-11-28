# SOURCE-NOTES — Sancai Loop 事实底稿

> 用途：给章节作者提供可直接引用的事实基线。这里只记录能从当前仓库文件或可复现命令中确认的内容，不写书稿散文。
>
> 基线：分支 `feat/sancai-loop`，插件版本 `0.12.0-rc.1`，仓库 `/Users/leoluo/Documents/code/leo-cc-marketplace`。
> 调查日期：2026-11-28。若代码与旧设计文档冲突，以代码为准，并在第 8 节标注。
>
> 置信标签：`[code-verified]` 读当前代码或运行命令确认；`[doc-verified]` 文档明示但未逐行对照代码；`[inferred]` 由代码结构合理推断；`[needs-check]` 值得作者或审稿人再确认。

---

## 1. Snapshot

- 仓库：`/Users/leoluo/Documents/code/leo-cc-marketplace`。当前分支 `feat/sancai-loop`，跟踪 `origin/feat/sancai-loop`；工作区只有未跟踪目录 `docs/sancai/book/`，插件代码本身干净。`[code-verified]`
- 插件：`plugins/sancai-loop-plugin`，plugin id `sancai-loop-plugin`，命令入口 `/sancai`，运行时状态在 `.sancai/`。`[code-verified]`
- 版本：`plugins/sancai-loop-plugin/.claude-plugin/plugin.json` 为 `0.12.0-rc.1`；根 `.claude-plugin/marketplace.json` 中 sancai 条目同为 `0.12.0-rc.1`。`[code-verified]`
- 插件结构：`agents/`（6 个角色卡）、`commands/sancai.md`、`hooks/hooks.json`、`skills/sancai-loop/SKILL.md`、`references/*.md`、`scripts/*.py`、`tests/`、`evals/`。`[code-verified]`

### 1.1 明确提供的能力

- 三层物理布局：`L3-intent`（人的意图）、`L2-harness`（执行控制与证据）、`L1-code`（执行器工作区），都在 `.sancai/runs/<run>/` 下。`[code-verified: scripts/sancai_paths.py]`
- Intent Contract、Work Order、harness-owned evidence、G0/G3 门禁、G0-R 运行级集成门禁、H3 closeout 事务。`[code-verified]`
- 一人一卡的人类决策通道：`sancai_card.py` 渲染、`sancai_cards.py` 签名/一次性/停留时间、`sancai_decide.py` 触发宿主 permission prompt。`[code-verified]`
- 一次性能力 token：`sancai_capability.py` 生成/校验，`sancai_decide.py mint` 是 agent 可用入口。`[code-verified]`
- 自动科学路由与科学审计门禁：`sancai_science.py`。`[code-verified]`
- 项目级需求账本：`sancai_requirements.py`（`REQ-*` / `TODO-*`），跨 run 存活。`[code-verified]`

### 1.2 明确不提供 / MVP 边界

- **不是沙箱**。README 不变量 5 明示，Bash 策略是 best-effort，构建/测试脚本可以执行仓库任意代码。`[code-verified]`
- 单仓库、单写者、串行；没有多仓库 / A2A。`[code-verified: README "MVP scope"]`
- **插件本身不使用 worktree**；它就在当前工作树运行。`git worktree` 只被独立的 `evals/` harness 使用。`[code-verified: README]`
- 没有 trust ledger、SQLite、daemon、shadow review queue、并行 Router/Worker。`[code-verified: README]`
- 没有密码学意义上的人类身份证明；H1/H3 是 contract gate，不是“证明是人点的”。`[code-verified: README 不变量 8、residual trust boundaries]`
- Verifier 独立性是自报的 context，不是进程级 attestation；`SubagentStop` 的 transcript 记录只是提高门槛。`[code-verified: README + scripts/sancai_hook.py]`
- 没有内置 secret manager；`SANCAI_SECRET` 从环境读取，同用户进程可读。`[code-verified: README + scripts/sancai_cards.py]`

### 1.3 测试与验证状态（本次可复现）

- `python3 -m pytest tests -q`（在 `plugins/sancai-loop-plugin` 下）：**204 passed in 85.34s**。`[code-verified]`
- `python3 tests/pokayoke_audit.py`：运行完成，输出各场景 `[OK]`（尾部可见 run id traversal、verifier same context、accept with blocker finding、write outside owned files、unsigned execute、stop guard without session id 等），没有失败行。README 称其为 “13 adversarial scenarios”。`[code-verified for run; doc-verified for the count 13]`
- 注意：README 的测试命令写的是 `python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -v`；本次用 pytest 跑通，说明测试同时兼容 pytest 与 unittest 发现方式。`[code-verified run; doc ambiguous]`
- `pokayoke_audit.py` 会把临时仓库留在 `/tmp` 供检查。`[code-verified]`
- `docs/sancai/book/` 目前未跟踪；写书只应创建/修改 `docs/sancai/book/` 下的文件。`[code-verified: git status]`

---

## 2. Core model

### 2.1 三层职责

| 层 | 所有者 | 职责 | 不做什么 |
|---|---|---|---|
| L3 | Human | 设计循环、签 intent、H2 授权、H3 接受 | 不读 diff，不写代码 |
| L2 | Harness | 政策、派发、G0/G3/G0-R、证据、escalation、能力 token、closeout | 不写业务代码 |
| L1 | `sancai-executor` | 在 `owned_files` 内实现、测试、修复 | 不写 evidence/verdict，不宣布完成，不做不可逆动作 |

来源：`plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`、`README.md`。`[code-verified]`

### 2.2 H1 / H2 / H3

- **H1（Intent）**：draft intent → `sancai_intent.py assess` 产出歧义信号 → 对每个信号提出 2–3 个基于仓库上下文的候选 → 人类通过原生问题 UI 选择 → `record --resolutions`（`aligned` 必须覆盖全部信号）或 `deferred --reason` → 渲染 intent card → `sancai_decide.py record-intent`（默认）或 `sign`（高风险，需要 card）→ 检查 tracked tree 干净 → `git switch -c sancai/<run>` → `transition --to executing`。`[code-verified: scripts/sancai_intent.py, scripts/sancai_state.py]`
- **H2（Escalation）**：只允许三类触发：`irreversible`、`out_of_scope`、`spec_ambiguous`。`sancai_escalate.py new` 生成 `ESC-*`，可带 `blocking`；卡片渲染后人类 approve/reject；approve 后可 mint 一次性 capability token。`[code-verified: scripts/sancai_escalate.py]`
- **H3（Acceptance）**：run 必须在 `reviewing`；检查所有 WO `verified`/`merged`、每个 gate `verified`、每个 verdict 存在且无 blocker/critical、findings 已确认、major finding 恰好一个 disposition、integration evidence 有效、项目账本 baseline 未漂移、closeout plan 的 `effect_sha` 与 accept card 一致；然后消费 card、发布项目账本、run → `accepted`。`[code-verified: scripts/sancai_state.py cmd_accept; scripts/sancai_closeout.py]`

### 2.3 G0 / G3 / G0-R

| 门 | 问题 | 谁收集证据 | 谁判定 |
|---|---|---|---|
| G0 | 这个 Work Order 的 AC/tests/coverage/EC 是否按声明执行并通过？ | harness：`sancai_check_ac.py`，写 `evidence/<wo>.json` | 确定性代码（`evidence.success`），不是执行器叙述 |
| G3 | 独立 verifier 是否认为它可验证？ | verifier 通过 `sancai_verdict.py write` 写 `verdicts/<wo>.json` | verifier + `sancai_gate.py` 的独立性/证据/attestation 检查 |
| G0-R | 所有切片合起来，整个 run 是否还能工作？ | harness：`sancai_integration.py check`，写 `integration/evidence.json` | 确定性代码（`evidence_problems`），进入 `reviewing` 前强制 |

`[code-verified]`

### 2.4 Run 生命周期

代码常量 `RUN_TRANSITIONS`（`scripts/sancai_state.py`）：

```text
planning    -> executing | abandoned
executing   -> integrating | reviewing | abandoned
integrating -> executing | reviewing | abandoned
reviewing   -> accepted | executing | abandoned
accepted    -> (terminal)
abandoned   -> (terminal)
```

补充规则：

- `executing -> reviewing` 只在 integration 不需要时允许：**没有 `integration_policy`** 或 **`integration_policy.required=false`**。两者都直接进入 `reviewing`；只有 `required=true` 才必须先 `integrating`。`[code-verified: cmd_transition + integration.required]`
- 当 `integration.required` 为真时，`executing -> reviewing` 被拒绝，必须先 `executing -> integrating -> reviewing`。`[code-verified]`
- `integrating|reviewing -> executing` 必须有“失败的 integration attempt”证据，不能无条件退回。`[code-verified]`
- `transition` 不能直接设置 `accepted` 或 `abandoned`；必须走 `accept` / `abandon` 命令。`[code-verified]`
- 任何非终态都可以 `abandon`；`accepted` / `abandoned` 不能再 abandon。`[code-verified]`

### 2.5 Work Order

状态机（`WO_TRANSITIONS`）：

```text
pending           -> in_progress | blocked
in_progress       -> for_review | blocked
for_review        -> verified | changes_requested | blocked
changes_requested -> in_progress | blocked
verified          -> merged
merged            -> (terminal)
blocked           -> in_progress
```

- `verified` 只能由 `sancai_gate.py --apply` 设置；`wo-transition --to verified` 被明确拒绝。`[code-verified]`
- `merged` 可以由 `wo-transition` 手动设置；设置后 claim 清空。`[code-verified]`
- `in_progress` / `for_review` 要求当前 claim 属于该 WO。`[code-verified]`

WO 字段（`cmd_add_wo`）：`id`、`state`、`req`、`kind`（`work` 或 `integration`）、`owned_files`、`reversible`、`blast_radius`、`created_at`；claim 后追加 `attempts`；gate verified 时可能追加 `expected_change` / `expected_changes`。`[code-verified]`

- WO **没有** `depends_on`，也没有 WO 级 `acceptance` 字段；顺序由串行 claim 与 `owned_files` 不重叠保证，验收由 `intent.acceptance[]` 承担。`[code-verified]`

- `add-wo` 拒绝与已有非 integration WO 的 `owned_files` 重叠；要求拆分或串行。`[code-verified]`
- 当 intent 有 `requirements[]` 时，普通 WO 必须 `--req` 且必须属于已选 REQ；integration WO 例外（`req=None`）。`[code-verified]`
- `WO-INT-*` 只能在 `executing`、且存在失败 integration attempt 后添加；`kind=integration`；它走同样的 claim/executor/G0/G3 路径，但不计入 REQ 覆盖。`[code-verified: cmd_add_wo; references/integration-gate.md]`

### 2.6 Claim 语义

- run 级单 claim：`run.json.claim = {wo, by, session_id, context_id, ts}`；已有 claim 时再次 claim 被拒绝。`[code-verified]`
- 只有 `executing` 状态能 claim；WO 必须处于 `pending`、`changes_requested` 或 `blocked`。`[code-verified]`
- claim 会消费一个 run 级 attempt（`control.consume_attempt`），并归档该 WO 上一轮的 expected-change freeze（`change.reset_freeze`）。`[code-verified]`
- `verified`/`changes_requested` 的 gate apply、`release`、`merged`/`blocked`、`abandon` 都会清空 claim。`[code-verified]`
- `by` / `session_id` / `context_id` 由调用者提供；没有进程级身份校验。见第 6 节风险。`[code-verified]`

### 2.7 观察字段

`sancai_graph.py position()` 返回 `schema_version: "sancai.status.v1"`、`state`、`stage`、`layer`、`progress`（`verified/total`）、`progress_detail`、`claim`、`control`、`trigger`、`next`、`open_escalations`。`active` **不是** `position()` 的字段，而是 `status_object()` 在调用 `position()` 后注入的；`progress_detail.verified` 是读取已验证 WO 数的正确路径。`stage/layer` 映射：planning=Requirements/L3；executing=Execution，有 blocking escalation 时 L3，有 claim 时 L1，否则 L2；integrating=Integration/L2；reviewing=Acceptance/L3；accepted/abandoned 无层。`[code-verified: scripts/sancai_graph.py]`

---

## 3. Intent and policies

### 3.1 `validate_intent` 实际校验的字段

`scripts/sancai_state.py::validate_intent` 按顺序校验：

1. intent 必须是 JSON object。
2. `control.budget_of(intent)`：只允许三个 budget 字段，填默认值并检查类型。
3. `science.validate_block(intent)`：校验 `intent.science`。
4. `change.validate_test_policy`、`change.validate_change_policy`、`integration.validate_policy`。
5. `research_refs`：可选；必须是 list、最多 20 项、每项非空字符串、相对路径、路径分段不含 `..`。
6. `goal`：非空字符串。
7. `acceptance`：非空 list；每项是 object，`id`、`run`、`expect` 都非空；统计 manual 项。
8. manual 比例 > 20% 时拒绝。
9. `requirements`：若存在，必须非空、无重复、`revision` 为 >=1 的整数；每个 REQ 必须在项目账本中存在、状态为 `accepted`、至少有一条 acceptance。

**不被 `validate_intent` 校验的字段**：`id`、`version`、`owned_files`、`risk_policy_ref`、`non_goals`、`hidden_checks`、`manual_ac_ratio`、`approval`（init 时）。作者不要声称这些字段被 schema 强制。`[code-verified]`

### 3.2 acceptance 与 hidden_checks

- `acceptance[]` 的执行语义在 `sancai_check_ac.py::run_check`：
  - 若 `check == "invariant"` 或 `expect` 含 `matches == 0`：统计输出中非空行数，0 行才通过。
  - 若 `expect` 含 `exit_code != 0`：退出码非 0 才通过。
  - 否则：退出码 0 才通过。
  - 超时（默认 1800 秒，可用 `SANCAI_CHECK_TIMEOUT` 覆盖）一律失败。
  - `expect` 不是通用表达式求值器；它只识别上述字符串模式。`[code-verified]`
- `hidden_checks[]` 由 `sancai_check_ac.py` 与 acceptance 一起执行；evidence 中有 `hidden`、`hidden_passed`、`hidden_total`。`validate_intent` 不校验 hidden_checks 的结构；缺省时 `0 == 0` 直接通过。`[code-verified]`
- `hidden_checks` 存放在 `intent.json` 中，agent 有 Read 权限，所以它并不对 agent 保密；“hidden” 不是密码学隐藏。`[code-verified]`
- manual AC 比例：`manual` 计数条件是 `ac.check == "manual"` 或 `ac.type == "manual"`；上限 20%。示例 intent 里的 `manual_ac_ratio` 字段不参与计算。`[code-verified]`

### 3.3 test_policy

`change.validate_test_policy`：

- `command` 必填且非空。`[code-verified]`
- `timeout_seconds` 默认 1800，必须是 30–86400 的整数。`[code-verified]`
- `report` 可选；若提供，必须位于 `.sancai/runs/<run>/L2-harness/` 下。`[code-verified]`
- `coverage` 可选 object；`enforce` 默认 `true`；当 `enforce=true` 时，`report`、`core_globs`、`minimum_core_percent` 都必填；`minimum_core_percent` 取值 0–100。`[code-verified]`
- 报告格式：JSON object，`tests[]` 每项有 `id`/`nodeid` 与 `outcome`/`result`；支持 `passed/failed/error/skipped/xfail`；summary 可省。`[code-verified: scripts/sancai_tests.py]`

### 3.4 change_policy

`change.validate_change_policy`：

- `expected_change_allowed`：bool，默认 `false`。`[code-verified]`
- `protected_globs`：list，默认空；每项必须相对、POSIX 分隔、不含 `..`、不能指向 `.sancai`。`[code-verified]`
- `max_changed_files`：整数 >=0，默认 50。`[code-verified]`
- `science_audit_above`：可选整数 >=0；受影响 case 总数达到该阈值时强制科学审计。`[code-verified]`
- `baseline_id`：可选非空字符串。`[code-verified]`
- `require_rollback_plan`：bool，默认 `false`；为真时 EC 必须带 `rollback`。`[code-verified]`

### 3.5 integration_policy

`integration.validate_policy`：

- 块存在时 `required` 默认 `true`。`[code-verified]`
- `required=true` 时 `command` 必填；`required=false` 时若提供 command 也必须非空。`[code-verified]`
- `timeout_seconds` 默认 1800，范围 30–86400。`[code-verified]`
- `report` 可选，必须位于 `.sancai/runs/<run>/L2-harness/` 下。`[code-verified]`
- `ignore_globs`：字符串 list，默认 `[".sancai/**"]`；总是额外忽略 `.sancai/**`。`[code-verified]`

### 3.6 science 块与自动路由

- `sancai_science.py detect` 扫描 intent 文本（goal、non_goals、acceptance 的 id/run/expect/text）与仓库信号（`*.ipynb`、`data/datasets/corpus/papers/experiments/fixtures` 目录、依赖文件中的 numpy/scipy/pandas/statsmodels/sklearn/sympy/pytorch/tensorflow/jax/stats）。
- 文本信号：`formula`、`paper`、`dataset`、`statistics`、`numeric_claim`、`simulation`、`experiment`。任一命中即 `required=true`；两个及以上 signal 时 `confidence=high`，一个时 `medium`，无 signal 时 `high` 且 required=false。`[code-verified: scripts/sancai_science.py]`
- detect 返回 `suggested_agents`；`validate_block` 读取的是 `agents`。PM 必须把 `suggested_agents` 映射为 `agents` 再写入 intent。`[code-verified]`
- `intent.science` 校验：`required` 必须是 bool；`confidence` ∈ {high, medium, low}；`signals`/`reasons` 是字符串 list；`agents` 是 {researcher, science-auditor} 的子集；`required=true` 至少一条 reason 且必须有 researcher；出现 numeric 类 signal（formula/statistics/numeric_claim/simulation/experiment）时必须有 science-auditor。`[code-verified]`
- 角色分工：`sancai-researcher` 在 H1 收集外部证据；`sancai-science-auditor` 在 G3 审公式、单位、统计、来源、fixture。`[code-verified: agents/*.md]`
- 额外强制审计来源：`change.requires_science` 在 EC 类型为 `corpus_rebaseline`，或所有 EC 的 `affected_cases` 之和 >= `science_audit_above` 时返回 true；`evidence.science_required` 也会在 gate 中强制。`[code-verified: scripts/sancai_change.py, scripts/sancai_gate.py]`

### 3.7 research_refs

- 最多 20 条；每条非空字符串；必须相对路径；不能含 `..` 路径段。`[code-verified]`
- 错误消息说 “must be relative and stay inside the run”，但代码只检查绝对路径与 `..`；像 `src/foo` 这样的相对路径会通过，并未强制位于 `.sancai/runs/<run>/`。见第 8 节。`[code-verified]`

### 3.8 budget / control

- `intent.budget` 只有三个字段：`max_attempts`（默认 10，最小 1）、`max_human_rounds`（默认 6，最小 1）、`deadline_seconds`（默认 172800，最小 60）。`[code-verified: scripts/sancai_control.py]`
- `control` 状态：`status`、`reason`、`since`、`started_at`、`paused_at`、`attempts`、`human_rounds`、`no_progress_streak`、`last_progress_fingerprint`、`last_progress_at`、`grants`。`[code-verified]`
- `claim` 消费 run 级 attempt；`sign`、`record-intent`、`verifier-prepare` 消费 human round；`accept` 直接 `human_rounds += 1`，没有先走预算检查（见第 8 节）。`[code-verified]`
- `budget-grant` 只能上调字段，追加到 `control.grants`，清除 paused/no-progress 状态；不修改已签 intent。`[code-verified: cmd_budget_grant]`
- `deadline_seconds` 的剩余窗口从 `control.started_at` 起算；`budget-grant --field deadline_seconds` 只抬高上限（取 max），**不重置** `started_at`，因此已经消耗的墙钟时间不会回来。`[code-verified: scripts/sancai_control.py]`
- 无进度 lease：`no_progress_cap(max_attempts) = max(2, max_attempts // 3)`；`Stop` 与 integration check 都会观察 progress fingerprint。`[code-verified]`

---

## 4. Evidence and gates

### 4.1 G0 evidence 字段

`sancai_check_ac.py` 写 `L2-harness/evidence/<wo>.json`，字段包括：

- `run`、`work_order`、`collected_by`（固定 `"harness/sancai_check_ac"`）、`collected_at`、`diff_sha`（`git diff HEAD --binary` 的 sha256）。
- `checks[]`：每项 `id`、`command`、`expected`、`exit_code`、`detail`、`passed`、`output_sha`、`output_head`。
- `hidden[]`：同 checks。
- `ac_passed`、`ac_total`、`hidden_passed`、`hidden_total`、`success`。
- `tests`（仅当有 test_policy）：`command`、`exit_code`、`timed_out`、`report`、`report_sha`、`total`、`passed`、`failed`、`skipped`、`failures[{id, expected_by}]`、`unclassified`、`stale`、`output_sha`、`output_head`；报告无效时 `report_invalid`，解析错误时 `report_error`。
- `coverage`（仅当有 coverage policy）：`report`、`report_sha`、`total_percent`、`core_percent`、`minimum_core_percent`、`enforced`、`passed`；报告无效时 `report_invalid`。
- `changed_files`、`protected_changes`、`integrity_violations`、`expected_changes[]`、`expected_change_manifest_sha`、`regressions`、`science_required`（仅当有 change_policy）。

`[code-verified: scripts/sancai_check_ac.py]`

### 4.2 G0 `success` 的判定

```text
success = base_success AND test_success AND coverage_success AND integrity_success
base_success     = ac_total > 0 AND ac_passed == ac_total AND hidden_passed == hidden_total
test_success     = 未超时、报告未无效；无 change_policy 时不能有 failed_ids；
                   有 change_policy 时不能有 unclassified / stale；
                   命令非 0 退出但报告无 failure 也算失败
coverage_success = coverage_info.passed（若 enforce=false 则恒真）；命令非 0 退出也算失败
integrity_success= view.integrity_violations 为空
```

`[code-verified]`

- 没有 change_policy 时，所有文本/覆盖之外的完整性字段（`changed_files` 等）不会出现。`[code-verified]`
- `ac_total == 0` 会失败；但 `validate_intent` 已经要求 acceptance 非空。`[code-verified]`
- **core coverage 的 0% 规则**：若 `core_globs` 没有匹配报告中的任何文件，`coverage_summary` 直接返回 `0.0`；若匹配到的文件 `missing`、或磁盘上存在未测量的 core 文件，也返回 `0.0`。这是硬 0%，不是“按文件加权后的 0%”。`[code-verified: scripts/sancai_tests.py]`

### 4.3 Expected-change（EC）分类与覆盖

- EC 类型：`behavior_change`、`corpus_rebaseline`、`oracle_fix`。`[code-verified: scripts/sancai_change.py]`
- Oracle：`exact`、`semantic`、`property`、`statistical`、`human`。`[code-verified]`
- EC 必填：`id`（`EC-*`）、`wo`、`type`、`reason`、`ac`（非空；若 intent 有 acceptance，则必须是已知 AC id）、`scope`（非空，且必须在 `protected_globs` 覆盖范围内）、`affected_cases`（>=0 整数）、`oracle`、`oracle_ref`、`expected_failures`（字符串 list）、`backward_compatible`（bool）。`[code-verified]`
- EC 不能自带 `approved` / `approved_by` / `approved_at`；批准来自 policy。`[code-verified]`
- `affected_cases` 必须等于“scope 匹配到的 changed protected files”数量；否则 violation。`[code-verified]`
- G0 第一次运行时 freeze EC draft 到 `L2-harness/expected-changes/<wo>/manifest.json`；rework claim 时归档旧 freeze（`reset_freeze`）；G3 比较 evidence 里的 EC 快照与 frozen manifest，任何漂移都拒绝。`[code-verified]`
- 没有 `change_policy` 时，`classify` 返回 `None`，不做 protected-path 检查；如果存在 EC 提案反而会报 violation。`[code-verified]`
- **覆盖缺口**：`changed_files` 使用 `git diff HEAD` 加 untracked 文件；已被提交的改动不在 diff 中。见第 6、8 节。`[code-verified]`

### 4.4 G3 verifier 检查（代码实际执行）

`sancai_gate.py::validate_verifier` 与 `validate_attestation` 检查：

1. 存在 G0 evidence；否则 “no G0 evidence for verifier”。
2. 存在 verdict；否则 “no verifier verdict”。
3. `verdict` ∈ {pass, fail}。
4. `session_id` 非空。
5. `context_id` 非空，且不等于 `run.executor_context_id`/`run.session_id`，也不等于当前 `claim.context_id`。
6. `prompt_hash` 非空。
7. 有 `verifier_token` id，除非 `SANCAI_ALLOW_UNATTESTED_VERDICT=1`。
8. `tools == "read_only"`。
9. `saw_executor_reasoning is False`。
10. `evidence_sha` 非空且等于当前 evidence 的稳定哈希（排除 `collected_at`/`ts`）。
11. `written_at` 不早于 evidence 的 `collected_at`/`ts`。
12. 存在 attestation 文件 `L2-harness/verifier/<wo>.attest.json`，除非 escape hatch；`run`/`wo` 匹配；`agent_type` 字符串含 `verifier`；`verdict_sha` 等于当前 verdict 文件 sha；`evidence_sha` 等于 verdict 的 `evidence_sha`。

`[code-verified]`

- `verdict` 的 findings 格式：`severity|file:line|evidence|fix`；severity ∈ {blocker, critical, major, minor, info}；字段都必须非空。`[code-verified: scripts/sancai_verdict.py]`
- `pass` verdict 不能带 blocker/critical findings；`write` 时直接拒绝。`[code-verified]`
- `findings_hash` 对 `FINDING_FIELDS` 做顺序无关哈希，用于 accept card。`[code-verified: scripts/sancai_cards.py]`
- **重要区分**：`references/verification-standard.md` 列了 19 条 G3 检查；代码机械强制的只是其中一部分（证据存在、独立性字段、token、read-only、attestation、evidence hash、科学审计、EC 绑定）。第 7–10、14–19 条属于 verifier 的判断项，不是脚本逐条执行。`[code-verified subset; doc-verified list]`

### 4.5 Verifier token、verdict、attestation、SubagentStop

- `sancai_verdict.py prepare`：需要 `SANCAI_SECRET` 或 `SANCAI_CARD_SECRET`；消费一个 human round；生成 `VT-<12hex>`；payload 绑定 `run`、`wo`、`evidence_sha`、`created_at`、`token_hash`；用 HMAC 签名；**把 `<token-id>:<secret>` 打到 stdout**。文件只存 secret 的 sha256。`[code-verified]`
- `sancai_verdict.py write`：要求 token（除非 escape hatch）；校验 MAC、secret hash、run/wo、evidence_sha、一次性 `.used` 标记；写入 verdict。`[code-verified]`
- `sancai_hook.py --subagent-stop`：仅当有 claim 且 `agent_type` 含 `verifier` 时处理。没有 verdict 时，把 `in_progress`/`for_review` 的 WO 置为 `changes_requested`、清 claim、记事件，然后允许停止（不会伪造通过）。有 verdict 时要求 transcript path；没有 transcript 且未开 escape hatch 则 block；否则写 attestation（`run`、`wo`、`agent_id`、`agent_type`、`session_id`、`evidence_sha`、`verdict_sha`、`transcript_sha`、`stopped_at`）。`[code-verified]`
- Escape hatches：`SANCAI_ALLOW_UNATTESTED_VERDICT=1` 跳过 token 与 attestation 检查；`SANCAI_SKIP_STOP=1` 跳过 Stop block；`SANCAI_ALLOW_NONINTERACTIVE_MINT=1` 允许非交互 mint；`SANCAI_ALLOW_CARD_TIER_OVERRIDE=1` 允许 T0/T1 不被强制提升为 T2。`[code-verified]`

### 4.6 Gate 结果与优先级

`sancai_gate.py` 的判定顺序：

1. 有任何 `problems`（G0 pre/post 校验失败、**G0 evidence 缺失**、verifier 独立性失败、budget/deadline/no-progress、科学审计缺失/未通过但不是 fail）→ `blocked`。
2. 否则 **evidence 存在且** `success=false` → `changes_requested`，原因 “G0 acceptance checks failed”。（evidence 不存在不会走到这里：它已在第 1 步作为 “G0 evidence is missing” 进入 `problems`，结果是 `blocked`。）
3. 否则科学审计 `fail` → `changes_requested`，原因 “science audit failed”。
4. 否则 verifier 有 blocker/critical findings → `changes_requested`，原因 “blocking findings: ...”。
5. 否则 verifier verdict 为 `pass` → `verified`。
6. 否则 → `changes_requested`，原因 “verifier failed”。

`[code-verified]`

**作者常错点**：blocker/critical finding 不是 `blocked`，而是 `changes_requested`；`blocked` 主要用于 harness/独立性/预算/科学审计缺失这类“设置或协议问题”。

`--apply` 规则：

- `verified` / `changes_requested` 只能应用到 `for_review` 的 WO。
- `blocked` 可以应用到非 `verified`/`merged` 的 WO；拒绝把已 verified 的 WO 降级为 blocked。
- `verified` 时若 evidence 有 expected_changes，WO 记录 `expected_change=true` 与 EC id 列表。
- 与该 WO 匹配的 claim 被清空。
- 如果 run 在 `executing` 且所有 WO 都 `verified`/`merged`：有 integration policy → `integrating`，否则 → `reviewing`。`[code-verified]`

### 4.7 科学审计的门禁语义

- 审计文件：`.sancai/runs/<run>/L2-harness/science-audit/<wo>.json`。`[code-verified: scripts/sancai_paths.py]`
- `audit_status`：未 required → ok；required 但文件缺失 → `ok=false, reason="missing science audit"`；verdict 非法 → ok=false；verdict == pass → ok；fail/unverifiable → not ok。`[code-verified]`
- Gate 中：`science_fail`（required 且 verdict == fail）→ `changes_requested`；required 但 not ok 且不是 fail（缺失/非法/unverifiable）→ 加进 `problems` → `blocked`。`[code-verified]`
- EC 绑定：若 evidence 有 expected_changes，gate 把 EC id 列表传给 `audit_status`；audit 的 `expected_changes` 或 `ec_ids` 必须与 EC id 集合完全一致（排序后字符串比较），否则审计不覆盖冻结的 EC，gate 失败。`[code-verified]`
- `sancai_science.py record-audit` 只校验 `verdict` ∈ {pass, fail, unverifiable}，然后覆盖 `run`/`wo` 写文件；**没有 token、没有 claim、没有身份校验**。见第 6 节。`[code-verified]`

---

## 5. Integration and closeout

### 5.1 G0-R evidence 与 freshness

`L2-harness/integration/evidence.json` 字段：

`schema_version`（1）、`run`、`command`、`timeout_seconds`、`policy_sha`、`intent_revision`、`wo_state_sha`、`head`、`pre_worktree_sha`、`post_worktree_sha`、`exit_code`、`timed_out`、`success`、`output_head`（最多 4000 字符）、`output_sha`、`report`、`report_sha`、`started_at`、`finished_at`、`evidence_sha`。`[code-verified: scripts/sancai_integration.py]`

- `policy_sha` 排除 volatile 字段（`started_at`、`finished_at`、`evidence_sha`）。
- `worktree_sha` 覆盖 HEAD、`git diff HEAD --binary`、以及 untracked 文件内容；忽略 `.sancai/**` 和 `ignore_globs`。
- `success` 要求 exit 0、未超时、`pre_worktree_sha == post_worktree_sha`。
- 每次 check 都归档到 `integration/attempts/`，并写当前 evidence。`[code-verified]`

`evidence_problems` 在进入 `reviewing` 前检查：

- schema_version、run、policy_sha、intent revision、WO state sha、HEAD 未变；
- `pre == post`；`post == 当前 worktree_sha`；
- `success=true`；`evidence_sha` 自洽；
- 若 policy 有 `report`，报告存在且 sha 未变。

这是**内容绑定**，不是时间绑定；旧 attempt 不能复用。`[code-verified]`

### 5.2 Integration check 的前置条件

`sancai_integration.py check` 要求：

- run 状态为 `integrating` 或 `reviewing`；
- intent 已签；
- 未 paused；
- 没有 claim；
- 所有 WO 已 `verified`/`merged`；
- `integration_policy.required` 为真。`[code-verified]`

它运行 command、写 evidence、记录 progress fingerprint；连续无进展会 pause。`[code-verified]`

### 5.3 项目账本 freeze / staging / baseline

- `planning`：允许 `capture`、`promote`、`accept`、`defer`、`reject`、`blueprint`；`select` 只在 intent 未签时允许。`[code-verified]`
- `executing`、`integrating`、`reviewing`：账本冻结；`capture` 改为 staged TODO（`L2-harness/project-updates.json`），`promote`/`accept`/`defer`/`reject`/`blueprint` 被拒绝。`[code-verified: scripts/sancai_requirements.py ledger_frozen]`
- `accepted`、`abandoned`：恢复正常项目命令。`[code-verified]`
- `planning -> executing` 时记录 `L2-harness/project-baseline.json`（requirements/backlog/blueprint 的文件 sha 与 baseline_sha）。`[code-verified]`
- H3 accept 检查 `requirements.baseline_problems`；baseline marker 存在时，任何账本文件变化都拒绝。`[code-verified]`
- 注意：baseline 只在 `planning -> executing` 的 transition 记录；legacy run 没有 marker 时跳过该检查。`[code-verified: references/closeout.md]`

### 5.4 唯一的项目发布点

- H3 accept 不是 git commit；它是**项目账本的 closeout 事务**。run 分支上的 git commit 是另一件事。作者不要把 “one commit point” 写成 git commit。`[code-verified]`
- accept 事务顺序（`cmd_accept` + `closeout`）：校验 accept 短语/session/state → 校验 integration/gates/verdicts/findings/baseline → 构建 closeout plan → 校验 plan `effect_sha` 与 accept card 的 `closeout_sha` → 获取 O_EXCL lock → 写 `closeout/plan.json` → journal `authorized` → 消费 accept card → journal `card_consumed` → 幂等 apply（REQ 状态、TODO、blueprint）→ journal `project_applied` → 写 run `accepted` + outcome/acceptance → journal `run_accepted` → 清 active → 追加事件 → journal `committed` → 释放 lock。`[code-verified]`
- Journal 阶段：`authorized`、`card_consumed`、`project_applied`、`run_accepted`、`committed`。`[code-verified: scripts/sancai_closeout.py]`
- Closeout plan 字段：`schema_version`、`run`、`requirements_before`、`requirements_after`、`staged_todos`、`integration`、`blueprint_regenerate`、`todos`、`dispositions`、`message`、`created_at`、`effect_sha`、`plan_sha`。
- `effect_sha` 只覆盖 disposition-independent 的 base plan（selected REQ、staged TODO、integration evidence、blueprint flag）；`defer`/`waive` 在 accept 时提供，不会让早先生成的 card 失效。`[code-verified: references/closeout.md]`
- `plan_sha` 覆盖整个 plan；resume 时不重建 plan，所以 TODO id 不会重新分配。`[code-verified]`
- Lock：`closeout/lock` 用 `O_EXCL`；`resume --force` 可以清掉超过 1 小时的 stale lock。`[code-verified]`

### 5.5 Resume 语义

`sancai_closeout.py resume`：

- run 必须是 `reviewing` 或 `accepted`；`abandoned` 拒绝。
- plan 必须存在。
- `authorized` 且没有 `.used` 标记 → 拒绝（card 未被消费，应重跑 accept）。
- `authorized` 且有 used 标记 → 前进到 `card_consumed`。
- `card_consumed` / `project_applied` → 幂等 replay `apply_plan`。
- 已经 `accepted` → 只补 journal。
- `plan_sha` 与 authorized 记录不一致 → 拒绝。`[code-verified]`

### 5.6 Accept / abandon 对 TODO 与 REQ 的影响

- Accept：selected REQ 从 `accepted` 升级为 `verified`（已经是 `verified` 的保持不变）；staged TODO 获得最终 `TODO-*` id 并写入 backlog；blueprint 重新生成；`defer:<FOLLOWUP-ID>` 额外生成一个 `finding` 类型、P1、`relation=related`、`source=run:<run>/WO:<WO-ID>` 的 TODO；`waive:<reason>` 不生成 TODO。`[code-verified]`
- 只有 major findings 需要 disposition；minor 只需 `--ack-findings`；blocker/critical 永远不能 accept。`[code-verified]`
- Abandon：run → `abandoned`，记录 reason/ts，清 claim、清 active；staged 项目更新保持 run-local，不发布；不升级 REQ，不写 backlog。`[code-verified]`
- Abandon 是合法终态；不要删除 `.sancai/runs/<run>/`，审计线索必须保留。`[code-verified: README/commands]`

---

## 6. Roles, sessions, security

### 6.1 角色

| 角色 | 层/阶段 | 工具 | 写什么 | 会话 |
|---|---|---|---|---|
| PM | 主会话 | 全部 | intent、调度、卡片 | 每个 run 的主会话 |
| `sancai-explorer` | H1 | Read/Grep/Glob/Bash + Write | `L3-intent/research/inspect.md` | H1 任务内复用 |
| `sancai-design-critic` | H1 | Read/Grep/Glob/Bash + Write | `research/design-review.md`、`research/intent-review.md` | H1 任务内复用 |
| `sancai-researcher` | H1 | Read/Write/WebSearch/WebFetch/Grep/Glob | `L3-intent/research/` | H1 任务内复用 |
| `sancai-executor` | L1 | Read/Write/Edit/Bash/Grep/Glob | `owned_files` | 每个 WO 一个会话，可复用修复 |
| `sancai-verifier` | L2/G3 | Read/Grep/Glob/Bash | verdict（通过脚本） | 每次验证 fresh one-shot |
| `sancai-science-auditor` | G3 | Read/Write/Grep/Glob/Bash | science audit（通过脚本） | 每次审计 fresh one-shot |

来源：`plugins/sancai-loop-plugin/agents/*.md`、`README.md`。`[code-verified]`

### 6.2 Session freshness 政策

- PM：主会话；H1 research 角色在一个 H1 任务内可复用，新任务/新 run 必须 fresh；executor 每个 WO 一个会话；verifier 与 science-auditor 每次验证/审计都是 fresh one-shot。`[code-verified: SKILL.md, README, agents]`
- Verifier 必须是 `Task`/`Agent`，不能是 Agent Teams teammate；attestation 来自 `SubagentStop` 的 agent transcript path。`[code-verified: agents/sancai-verifier.md]`
- 一个看过 executor 工作、早先 verdict 或早先 audit 的会话，不得再 verify/audit。`[doc-verified]`
- 代码只检查 `context_id` 与 executor/claim 不同；没有强制“跨 verifier 会话 fresh”的机制。见风险。`[code-verified]`

### 6.3 Hooks

`hooks/hooks.json` 注册：

| 事件 | 脚本模式 | 行为 |
|---|---|---|
| PreToolUse `*` | `--pre-tool` | 能力检查、角色/状态限制、paused/integrating 限制；可 deny/ask/allow |
| PostToolUse `*` | `--post-tool` | 追加 `tool_used` 事件（tool、session、input_keys、command、path、response_sha） |
| SubagentStop `*` | `--subagent-stop` | 验证 verifier 是否留下 verdict/transcript；写 attestation |
| Stop `*` | `--stop` | 阻止未终态 run 被结束；无进度 lease；无 session id 时 block |
| PreCompact `*` | `--precompact` | MVP no-op |
| UserPromptSubmit | `--status-line` | 注入一行状态，按 fingerprint 去重 |

`[code-verified]`

### 6.4 Paused / integrating 的拒绝行为

- **Paused**：Write/Edit/MultiEdit/NotebookEdit 拒绝；Task/Agent 拒绝；`mcp__*` 拒绝。Bash **没有 `report` 动作**；实际可继续的是 `budget-grant`/`abandon`/`accept`（走 native ask）与只读 `status`/`card`/`timeline`（走能力检查）。`sign`/`record-intent` 仍可能弹出 ask，但底层命令会因 `require_control` 看到 paused 而拒绝，不能推进 run；其余拒绝。`[code-verified: scripts/sancai_hook.py]`
- **Integrating**：Write/Edit 类拒绝；Task/Agent 拒绝；`mcp__*` 拒绝；Bash 只允许 `sancai_integration.py check|status`、`sancai_state.py transition`，以及只读 status；`abandon` 可以走 ask；其余拒绝。`[code-verified]`
- **Executing + claim**：Bash 先走 capability，再对 `sancai_decide.py` 调用走 ask；其他工具走 capability；通过则 allow。`[code-verified]`
- **无 claim**：代码写入拒绝，例外是 planning 的 intent 草稿/research 目录，以及 executing/reviewing 的 science audit 目录；Bash 走 capability；`mcp__*` 走 capability。`[code-verified]`

### 6.5 Capability 表与 fail-closed

`scripts/sancai_capability.py::DEFAULT_TABLE`：

- 可逆工具：Read/Grep/Glob/Write/Edit/MultiEdit/NotebookEdit/TodoWrite/Task（`reversible=true`）。
- 网络只读：WebSearch/WebFetch。
- Bash：`reversible=false`、`mutates_external_state=true`，带一份保守的 `allowed_commands` 提示列表；实际判定由 `_bash_policy` 的 argv 级策略执行。
- 示例 MCP：GitHub 读、创建 PR、合并 PR、email send、Slack send、云权限变更；不可逆项需要 token。
- 表里没有的 tool → 直接拒绝（fail closed）。`[code-verified]`

Bash 策略要点：

- `shlex.split`；含 shell 元字符（`; & | < > \` $( \n ( )` 等）直接拒绝。
- harness 脚本必须以 `python3` 调用；直接执行脚本拒绝。
- 人类决策子命令（`sancai_state.py sign|accept|abandon|budget-grant|record-intent`、`sancai_escalate.py approve|reject`、`sancai_human.py ...`、`sancai_verdict.py prepare`、`sancai_requirements.py promote|accept|defer|reject`）被 agent Bash 拒绝。
- `Write`/`Edit` 路径必须在 active claim 的 `owned_files` 中；没有 claim 直接拒绝。
- `executor_context_id` **只在 `init` 写入**（等于 init 时的 session_id）；后续 claim 不会改它。`reversible` / `blast_radius` 只是 WO 的声明字段，capability 的 Write/Edit 判定只看 active claim 的 `owned_files`，**不看**这两个字段。`[code-verified: scripts/sancai_state.py, scripts/sancai_capability.py]`
- 不可逆 tool/命令需要 token；token 绑定 action + `git diff HEAD --binary` 的 sha；已用 token 改名为 `.used`；diff 变了就失败。`[code-verified]`

### 6.6 一次性 capability token

- `sancai_capability.py mint` 需要 `SANCAI_SECRET`；默认要求交互式终端并让人类输入 action 确认；`SANCAI_NATIVE_UI=1` 或 `SANCAI_ALLOW_NONINTERACTIVE_MINT=1` 可绕过交互输入。`[code-verified]`
- payload：`run`、`action`、`diff_sha`、`nonce`、`issued_at`、`expires_at`；HMAC-SHA256；默认 TTL 600 秒。`[code-verified]`
- 消费时 `find_token` 要求 action 与当前 `git diff HEAD` 的 sha 都匹配；成功后改名 `.used`；重复使用被检测。`[code-verified]`
- Agent 不能直接调用 `sancai_capability.py mint`（capability 策略拒绝）；唯一路径是 `sancai_decide.py mint`，hook 将其变成宿主 permission prompt。`[code-verified]`

### 6.7 已知信任边界与残余风险（直说）

1. **不是沙箱**：Bash 策略是 best-effort；`npm test`、`make test`、`pytest` 等会执行仓库代码；恶意代码可越过工具层。`[code-verified]`
2. **同用户 agent 越权**：`SANCAI_SECRET` 在环境变量里，同用户进程可读；agent 可读环境、可写 `.sancai` 下部分文件、可调用 harness 脚本。威胁模型是“同一个人的失误/agent 过度行为”，不是“被攻陷的同用户进程”。`[code-verified: README]`
3. **Verifier token 会出现在 stdout 与命令日志**：`prepare` 把 `<token-id>:<secret>` 打到 stdout；verifier 用 `--verifier-token` 写 verdict 时，PostToolUse 会把整条 command 记进 `events.jsonl`。同用户可读。`[code-verified]`
4. **Verdict 字段是自报的**：`session_id`、`context_id`、`prompt_hash`、`tools`、`saw_executor_reasoning` 都由调用者提供；gate 只做一致性检查，没有进程级身份。`[code-verified]`
5. **Science audit 可伪造**：`sancai_science.py record-audit` 只校验 verdict 值，不要求 token、claim、身份或 transcript；任何能跑 Bash 的 agent 都能写一个 `pass`。`[code-verified]`
6. **Claim 身份是自报的**：`claim.by`、`session_id`、`context_id` 由调用者提供；没有“claim 的人必须是实际执行器”的校验。`[code-verified]`
7. **H1/H3 不是密码学人类证明**：`record-intent` 是 contract gate；卡片阻止“批准另一张卡”，不阻止“显示一张假卡”。`[code-verified: README]`
8. **Card 显示真实性**：agent 渲染卡片；被攻陷的 agent 可以显示假文本；id/code 绑定只能防止批准不同卡。`[code-verified]`
9. **已提交的受保护改动可能绕过 EC 检查**：`changed_files` 只看 `git diff HEAD` 和 untracked；executor 若在 G0 前 commit，改动不再出现在 diff 中；capability 允许在 claim 且 staged 文件属于 `owned_files` 时 commit。若受保护文件在 `owned_files` 中，就可能出现“提交后 G0 看不到 protected change”的缺口。`[code-verified; 见第 8 节]`
10. **Escape hatches 会削弱保证**：`SANCAI_ALLOW_UNATTESTED_VERDICT=1` 跳过 token/attestation；`SANCAI_SKIP_STOP=1` 跳过 Stop block；`SANCAI_ALLOW_NONINTERACTIVE_MINT=1` 允许非交互 mint；`SANCAI_ALLOW_CARD_TIER_OVERRIDE=1` 允许 T0/T1。生产环境不应设置。`[code-verified]`
11. **Stop guard 允许别的 session 结束 run**：`sid != run_sid` 时直接 allow；这避免误锁，但也意味着知道 run id 的另一个会话可以结束当前会话的 run。`[code-verified]`
12. **Accept 的 session 未与 run session 绑定**：`accept` 要求 `--session-id`，但不要求等于 `run.session_id`；真正的门是 accept card。`[code-verified]`
13. **`accept` 直接增加 human_rounds**：没有先调用 `consume_human_round`，可能超过 `max_human_rounds` 才暂停。`[code-verified]`
14. **`hidden_checks` 不隐藏**：它们写在 intent.json，agent 可读；它们是 harness-side backstop，不是对 agent 保密的测试。`[code-verified]`
15. **批准疲劳**：dwell tier 只延迟 3/10/60 秒，不增加第二个审批人；README 自己列为未解决问题。`[code-verified: README]`

---

## 7. Code coordinates map

### 7.1 概念 → 文件

| 概念 | 真实路径 |
|---|---|
| H1 intent 评估/对齐 | `plugins/sancai-loop-plugin/scripts/sancai_intent.py`（`assess_intent`、`cmd_record`、`cmd_glossary`、`cmd_adr`） |
| H1 初始化/签名 | `plugins/sancai-loop-plugin/scripts/sancai_state.py`（`cmd_init`、`cmd_sign`、`cmd_record_intent`、`cmd_transition`） |
| H2 escalation | `plugins/sancai-loop-plugin/scripts/sancai_escalate.py`（`cmd_new`、`cmd_approve`、`cmd_reject`） |
| H3 accept | `plugins/sancai-loop-plugin/scripts/sancai_state.py`（`cmd_accept`） |
| Closeout 事务 | `plugins/sancai-loop-plugin/scripts/sancai_closeout.py`；`references/closeout.md` |
| G0 证据 | `plugins/sancai-loop-plugin/scripts/sancai_check_ac.py`；`scripts/sancai_tests.py` |
| Expected change | `plugins/sancai-loop-plugin/scripts/sancai_change.py`；`references/expected-change.md` |
| G3 门禁 | `plugins/sancai-loop-plugin/scripts/sancai_gate.py` |
| Verdict/attestation | `plugins/sancai-loop-plugin/scripts/sancai_verdict.py`；`scripts/sancai_hook.py`（`--subagent-stop`） |
| G0-R | `plugins/sancai-loop-plugin/scripts/sancai_integration.py`；`references/integration-gate.md` |
| Science | `plugins/sancai-loop-plugin/scripts/sancai_science.py`；`agents/sancai-researcher.md`；`agents/sancai-science-auditor.md` |
| 需求账本 | `plugins/sancai-loop-plugin/scripts/sancai_requirements.py`；`references/requirements-management.md` |
| 预算/控制 | `plugins/sancai-loop-plugin/scripts/sancai_control.py` |
| 状态/图/时间线 | `plugins/sancai-loop-plugin/scripts/sancai_graph.py` |
| 卡片 | `plugins/sancai-loop-plugin/scripts/sancai_card.py`（渲染）；`scripts/sancai_cards.py`（签名/消费） |
| 人类原生决策 | `plugins/sancai-loop-plugin/scripts/sancai_decide.py`；`scripts/sancai_human.py`（TTY fallback） |
| 能力表/ token | `plugins/sancai-loop-plugin/scripts/sancai_capability.py`；`references/capability-table.md` |
| Hooks | `plugins/sancai-loop-plugin/hooks/hooks.json`；`scripts/sancai_hook.py` |
| 路径布局 | `plugins/sancai-loop-plugin/scripts/sancai_paths.py` |
| 入口说明 | `plugins/sancai-loop-plugin/commands/sancai.md`；`skills/sancai-loop/SKILL.md` |

### 7.2 命令地图

| 动作 | 实际命令 |
|---|---|
| init | `python3 scripts/sancai_state.py init --run <run> --intent <path> [--session-id ...]` |
| sign | `python3 scripts/sancai_state.py sign --run <run> --message ... --card-id ... --card-code ...`（agent 走 `sancai_decide.py sign`） |
| record-intent | `python3 scripts/sancai_state.py record-intent --run <run> --message ... --session-id ...`（agent 走 `sancai_decide.py record-intent`） |
| add-wo | `python3 scripts/sancai_state.py add-wo --run <run> --id WO-... --files "a,b" [--req REQ-...] [--integration] [--reversible true|false]` |
| claim | `python3 scripts/sancai_state.py claim --run <run> --wo WO-... --by executor [--context-id ...]` |
| check（G0） | `python3 scripts/sancai_check_ac.py --run <run> --wo WO-...` |
| verifier-prepare | `python3 scripts/sancai_decide.py verifier-prepare --run <run> --wo WO-...`（内部 `sancai_verdict.py prepare`） |
| gate（G3） | `python3 scripts/sancai_gate.py --run <run> --wo WO-... --apply` |
| integration check（G0-R） | `python3 scripts/sancai_integration.py check --run <run>` |
| accept | `python3 scripts/sancai_decide.py accept --run <run> --message ... --session-id ... --card-id ... --card-code ... [--ack-findings] [--disposition ...]` |
| abandon | `python3 scripts/sancai_decide.py abandon --run <run> --reason "..."` |
| status | `python3 scripts/sancai_state.py status [--run <run>] [--json]` |
| next | `python3 scripts/sancai_graph.py next --run <run> [--json]` |
| card | `python3 scripts/sancai_card.py current|intent|approve|out-of-scope|ambiguous|accept|blocked|status --run <run>` |
| timeline | `python3 scripts/sancai_graph.py timeline --run <run> --last 20` |
| requirements | `python3 scripts/sancai_requirements.py init|capture|list|promote|accept|defer|reject|select|blueprint|status` |
| change propose | `python3 scripts/sancai_change.py propose --run <run> --wo WO-... --file <json>` |
| science record-audit | `python3 scripts/sancai_science.py record-audit --run <run> --wo WO-... --file <json>` |
| science detect | `python3 scripts/sancai_science.py detect --intent <path> --json` |
| budget-grant | `python3 scripts/sancai_decide.py budget-grant --run <run> --field ... --to ...` |

`[code-verified]`

---

## 8. Contradictions and stale docs

按“当前代码优先”列出。每条给出建议处理方式。

1. **Science-required run 的角色路径可能闭环卡死** — `[code-verified; needs-check]`
   - `scripts/sancai_hook.py --pre-tool` 的 Task/Agent 白名单：`executing` 只允许 `sancai-executor`、`sancai-verifier`；只有 `reviewing` 才允许 `sancai-science-auditor`。
   - `scripts/sancai_gate.py` 在 G3 时若 `intent.science.required` 或 `evidence.science_required` 为真，要求该 WO 已有 `pass` 的 science audit；缺失会让 gate `blocked`，WO 不能 `verified`。
   - `scripts/sancai_state.py cmd_transition` 进入 `reviewing` 要求所有 WO 已 `verified` 且 gate `verified`。
   - 因此，按文档角色路径，science-required 的 WO 在 `executing` 无法 spawn auditor，而未审计又无法进入 `reviewing`。实际可行路径只有让 PM 或 verifier 直接调用 `sancai_science.py record-audit`，这绕过了“独立 auditor”的角色设计。
   - 分类：**doc/code 冲突，需修**。作者在写“科学审计”机制时不要把角色路径写成已自动闭环；应明确当前实现的这个张力。

2. **Card 模块 docstring 与实现冲突** — `[code-verified]`
   - `scripts/sancai_cards.py` 顶部 docstring 说 “The MAC is optional: without SANCAI_SECRET ... cards still carry an integrity hash”。
   - 实际 `make_card` 在没有 `SANCAI_SECRET`/`SANCAI_CARD_SECRET` 时直接 `raise CardError("... required to issue a card")`；`verify_card` 也返回 “card secret is not set; refusing to verify an unsigned card”。
   - 分类：**注释过时，代码/README 正确**（fail closed）。作者引用时以 README 与 `make_card` 为准。

3. **`commands/sancai.md` 内部对“人类是否复制 card”说法不一致** — `[doc ambiguous]`
   - 路由部分仍写 “The human must echo that pair back”“Pass it to the decision command”。
   - 同一文件的 native channel 部分又说人类只点 Allow，`sancai_decide.py` 负责转发 card pair，不需要 copy/paste。
   - 分类：**doc-needs-fix**（历史段落与当前 native 流程混在一起）。

4. **`verification-standard.md` 的 evidence 示例是旧 schema** — `[doc-needs-fix]`
   - 文档示例字段是 `schema_version`、`wo`、`commands[]`、`artifacts[]`。
   - 代码实际写 `run`、`work_order`、`collected_by`、`checks[]`、`hidden[]`、`tests`、`coverage`、`changed_files` 等；没有 `schema_version`/`wo`/`commands`/`artifacts`。
   - 文档自己称这些为 “legacy fields”，但示例容易被作者误当成当前格式。

5. **`verification-standard.md` 的 80% coverage 与代码的 policy 驱动不一致** — `[ambiguous]`
   - 文档多处写 “Core logic: at least 80%”“Core logic coverage is at least 80%”。
   - 代码不内置 80% 门槛；它要求 `test_policy.coverage.minimum_core_percent`（enforce=true 时必填），`run_coverage` 在字段缺失时才回退 80，但 `validate_test_policy` 已经拒绝缺失。
   - 分类：**doc-needs-fix**（80% 是标准建议，不是代码默认）。

6. **`verification-standard.md` 的 H3 “All Work Orders are verified” 与代码允许 merged** — `[doc-needs-fix]`
   - 代码在 `cmd_accept`、`cmd_transition` 中都接受 `verified` 或 `merged`。
   - 分类：**doc-needs-fix**（minor）。

7. **`research_refs` 的错误消息比实际校验更严** — `[code-verified]`
   - `validate_intent` 的错误消息： “must be relative and stay inside the run”。
   - 实际只检查绝对路径与 `..`；`src/foo` 这类相对路径会通过，未强制位于 `.sancai/runs/<run>/`。
   - 分类：**code/message 不一致；doc 若声称“必须在 run 内”则是 doc-needs-fix**。

8. **`hidden_checks` 并非对 agent 隐藏** — `[code-verified]`
   - 它存放在 `intent.json`；agent 有 Read 权限；`sancai_check_ac.py` 只是把它和 acceptance 一起跑。
   - `references/capability-table.md` 称 “hidden acceptance checks are the harness-side backstop”，容易被读成“对执行器保密”。
   - 分类：**doc overclaim**（应写“harness 侧兜底”，不要写“secret/hidden from agent”）。

9. **Science audit 的“独立性”没有代码强制** — `[code-verified]`
   - `sancai_science.py record-audit` 只校验 verdict 值，没有 token、claim、session、transcript、agent_type 校验。
   - `agents/sancai-science-auditor.md` 要求 fresh one-shot、不得看 executor/verifier；代码无法阻止 PM/verifier 自己写。
   - 分类：**known gap；作者必须写成“设计意图 + 当前约束”，不能写成“已强制独立”**。

10. **Verifier token 的 secret 进入 stdout 与事件日志** — `[code-verified]`
    - `sancai_verdict.py::cmd_prepare` 打印 `<token-id>:<secret>`。
    - `sancai_hook.py --post-tool` 把 Bash `command` 原样写入 `events.jsonl`；verifier 写 verdict 时 `--verifier-token` 会带 secret。
    - 分类：**residual risk**。作者不应把 token 描述成“对 agent 保密”。

11. **设计文档的版本状态头过期** — `[doc-needs-fix]`
    - `docs/sancai/design/loop-control-design.md` 写 “Implemented 0.10.0-rc.8”。
    - `docs/sancai/design/requirements-management.md` 写 “Implemented v0.10.0-rc.8”，文末版本也是 `0.10.0-rc.8`。
    - `docs/sancai/design/test-governance-design.md` 写 “Implemented 0.11.0-rc.1”。
    - `docs/sancai/design/v0.11-reliability-design.md` 写 “Draft v0.11”，并称当前实现是 `0.10.0-rc.8`。
    - 当前插件是 `0.12.0-rc.1`。内容可能仍适用，但状态头会误导作者。

12. **README 的测试命令与本次验证方式不同** — `[ambiguous]`
    - README 写 `python3 -m unittest discover ...`；本次用 `python3 -m pytest tests -q` 通过 204 项。
    - 分类：**doc 可补充 pytest 入口**；不是错误。

13. **`manual_ac_ratio` 是示例字段，不参与校验** — `[code-verified]`
    - 示例 intent 与 `tests/pokayoke_audit.py` 的 fixture 都带 `manual_ac_ratio`。
    - `validate_intent` 从不读取该字段；它按 acceptance 条目重新计算 manual 比例。
    - 分类：**code-wins；作者不要把它写成 schema 必填/被校验字段**。

14. **`accept` 的 human-round 计数绕过预算检查** — `[code-verified]`
    - `cmd_accept` 直接 `ctl["human_rounds"] += 1`，没有调用 `control.consume_human_round`；因此可能超过 `max_human_rounds` 才暂停。
    - 分类：**minor code gap**；作者写预算机制时不要声称 accept 也受 human-round 上限严格约束。

15. **Gate 对 science 缺失用 `blocked`，文档用 `fail` 语义** — `[ambiguous]`
    - `verification-standard.md` 说 “Missing evidence means `fail`”“Unverifiable claims fail closed”。
    - 代码里缺失/非法 science audit 会进入 `problems` → gate `blocked`；只有 verdict 明确 `fail` 才是 `changes_requested`。
    - 分类：**术语不一致**；作者应写“blocked（协议/证据问题）vs changes_requested（工作问题）”，不要简单说“失败”。

16. **Gate 不复验 verifier token 本身** — `[code-verified]`
    - `validate_verifier` 只检查 verdict 里是否有 `verifier_token` id；token 的 MAC/一次性/evidence 绑定是在 `sancai_verdict.py write` 时校验的。
    - 若 verdict 被伪造（或用了 escape hatch），gate 不会重新验证 token。
    - 分类：**residual risk**；作者不要写“gate 会验证 token 真实性”。

17. **已提交的 protected change 不在 `changed_files`** — `[code-verified]`
    - `sancai_change.changed_files` = `git diff HEAD --name-status` + `git ls-files --others`；已 commit 的改动不在其中。
    - `sancai_check_ac` 的 `diff_sha` 也是 `git diff HEAD --binary`。
    - 如果 executor 在 G0 前 commit 了 `owned_files` 内的 protected 文件，G0/G3 的 protected-change/EC 检查看不到它。
    - 分类：**residual risk / 可能的 P1 缺口**；作者写“EC 覆盖所有 protected change”时必须加限定。

---

## 9. Claim ledger for authors

以下 34 条是作者可以直接使用、无需重新推导的事实。每条给出证据路径与置信标签。

| # | Claim | Evidence | Tag |
|---|---|---|---|
| C01 | 当前插件版本是 `0.12.0-rc.1`，marketplace 条目一致。 | `plugins/sancai-loop-plugin/.claude-plugin/plugin.json`; `.claude-plugin/marketplace.json` | [code-verified] |
| C02 | 唯一人类入口是 `/sancai`，五个子命令：`start`、`approve`、`accept`、`status`、`abandon`。 | `plugins/sancai-loop-plugin/commands/sancai.md`; `README.md` | [code-verified] |
| C03 | `run` 与 `check` 不是人类命令；H1 之后 PM 自动执行 add-wo → claim → executor → G0 → G3 → gate。 | `README.md`; `commands/sancai.md` | [doc-verified] |
| C04 | MVP 是单仓库、单写者、串行；插件不使用 worktree。 | `README.md` “MVP scope” | [doc-verified] |
| C05 | 插件不是沙箱；Bash 策略是 best-effort。 | `README.md` 不变量 5；`references/capability-table.md` | [code-verified] |
| C06 | 当前测试套件 204 项通过（pytest，85.34s）。 | `python3 -m pytest tests -q` | [code-verified] |
| C07 | `pokayoke_audit.py` 可运行完成并输出各场景 `[OK]`；README 称为 13 个对抗场景。 | `plugins/sancai-loop-plugin/tests/pokayoke_audit.py`; README | [code-verified]/[doc-verified] |
| C08 | Run 状态机：`planning→executing→integrating→reviewing→accepted`，且任意非终态可 `abandoned`。 | `scripts/sancai_state.py` `RUN_TRANSITIONS` | [code-verified] |
| C09 | `executing→reviewing` 只在没有 integration policy 时允许；否则必须先 `integrating`。 | `scripts/sancai_state.py cmd_transition` | [code-verified] |
| C10 | `integrating|reviewing→executing` 必须有失败的 integration attempt。 | `scripts/sancai_state.py cmd_transition` | [code-verified] |
| C11 | WO 状态：`pending→in_progress→for_review→verified→merged`，`for_review→changes_requested→in_progress`，任意可 `blocked`。 | `scripts/sancai_state.py` `WO_TRANSITIONS` | [code-verified] |
| C12 | `verified` 只能由 `sancai_gate.py --apply` 设置。 | `scripts/sancai_state.py cmd_wo_transition` | [code-verified] |
| C13 | run 级单 claim；只有 `executing` 能 claim；claim 消费一个 attempt 并归档旧 EC freeze。 | `scripts/sancai_state.py cmd_claim` | [code-verified] |
| C14 | `owned_files` 必须相对、在仓库内、不含 `.sancai`；普通 WO 之间不得重叠。 | `scripts/sancai_state.py validate_owned_files/cmd_add_wo` | [code-verified] |
| C15 | `WO-INT-*` 只在 `executing` 且存在失败 integration attempt 后添加；`req=None`，不计入 REQ 覆盖。 | `scripts/sancai_state.py cmd_add_wo`; `references/integration-gate.md` | [code-verified] |
| C16 | H1 必须有 alignment record（`aligned` 或 `deferred`）；`sign`/`record-intent` 都拒绝没有 alignment 的 intent。 | `scripts/sancai_state.py require_alignment` | [code-verified] |
| C17 | `sign` 绑定 intent 快照（排除 `approval`）、run id、确认短语、session、nonce、card。 | `scripts/sancai_state.py cmd_sign` | [code-verified] |
| C18 | `budget` 只有三个字段，默认 10 / 6 / 172800。 | `scripts/sancai_control.py` `DEFAULT_BUDGET` | [code-verified] |
| C19 | Manual AC 上限 20%；按 acceptance 条目计算，不使用 `manual_ac_ratio` 字段。 | `scripts/sancai_state.py validate_intent` | [code-verified] |
| C20 | `acceptance[].expect` 只识别 `matches == 0`、`exit_code != 0` 和“否则 exit 0”三种模式。 | `scripts/sancai_check_ac.py run_check` | [code-verified] |
| C21 | `hidden_checks` 会被执行，但不由 `validate_intent` 校验，也不对 agent 保密。 | `scripts/sancai_check_ac.py`; `scripts/sancai_state.py` | [code-verified] |
| C22 | `test_policy` 可选；有 `coverage.enforce=true` 时，report/core_globs/minimum_core_percent 必填，minimum 0–100。 | `scripts/sancai_change.py validate_test_policy` | [code-verified] |
| C23 | `change_policy` 可选；`expected_change_allowed` 默认 false，`max_changed_files` 默认 50，`require_rollback_plan` 默认 false。 | `scripts/sancai_change.py validate_change_policy` | [code-verified] |
| C24 | EC 类型为 `behavior_change`/`corpus_rebaseline`/`oracle_fix`；`oracle_fix` 是第三种 type，**oracle 错也要提交 EC**，不是“oracle 错不需要 EC”。oracle 为 `exact`/`semantic`/`property`/`statistical`/`human`。 | `scripts/sancai_change.py` 常量 | [code-verified] |
| C25 | G0 会 freeze EC manifest；rework claim 归档旧 freeze；G3 拒绝 EC 漂移。 | `scripts/sancai_change.py`; `scripts/sancai_check_ac.py`; `scripts/sancai_gate.py` | [code-verified] |
| C26 | G0 `success` = AC 全过 + hidden 全过 + tests 不超时/不无效/无未分类失败 + coverage 通过 + 无 integrity violation。 | `scripts/sancai_check_ac.py` | [code-verified] |
| C27 | G3 代码检查 verifier 的 verdict、session/context、prompt_hash、token、read-only、不读执行器推理、evidence sha、时间顺序、attestation。 | `scripts/sancai_gate.py` | [code-verified] |
| C28 | Verifier 必须是 fresh one-shot，不得是 teammate；attestation 来自 `SubagentStop` transcript。 | `agents/sancai-verifier.md`; `scripts/sancai_hook.py` | [code-verified]/[doc-verified] |
| C29 | Gate 结果优先级：problems（含 evidence 缺失）→blocked；evidence 存在且 success=false→changes_requested；science fail→changes_requested；blocker/critical→changes_requested；verifier pass→verified。 | `scripts/sancai_gate.py` | [code-verified] |
| C30 | G0-R evidence 绑定 policy sha、intent revision、WO state sha、HEAD、前后 worktree、exit、report sha、evidence sha；freshness 是内容绑定。 | `scripts/sancai_integration.py` | [code-verified] |
| C31 | 项目账本在 `executing/integrating/reviewing` 冻结；`capture` 改 staged TODO；H3 是唯一发布点。 | `scripts/sancai_requirements.py`; `references/closeout.md` | [code-verified] |
| C32 | Accept 事务有 journal 五阶段、O_EXCL lock、幂等 replay、`resume` 恢复；`effect_sha` 不覆盖 disposition。 | `scripts/sancai_closeout.py`; `references/closeout.md` | [code-verified] |
| C33 | Accept 把 selected `accepted` REQ 升级为 `verified`，发布 staged TODO，重建 blueprint；abandon 保持 staged run-local。 | `scripts/sancai_closeout.py`; `scripts/sancai_state.py cmd_accept/cmd_abandon` | [code-verified] |
| C34 | Hooks：PreToolUse、PostToolUse、SubagentStop、Stop、PreCompact、UserPromptSubmit；paused/integrating 会禁用写入、子代理、MCP。 | `hooks/hooks.json`; `scripts/sancai_hook.py` | [code-verified] |
| C35 | Capability 表 fail-closed；未列出的 tool 拒绝；不可逆动作需要一次性 token；token 绑定 action + diff，消费后 `.used`。 | `scripts/sancai_capability.py`; `references/capability-table.md` | [code-verified] |
| C36 | 人类决策的 agent 入口是 `sancai_decide.py`；hook 将其变成宿主 permission prompt；直接 `sign/approve/reject/accept/abandon/...` 被 agent Bash 拒绝。 | `scripts/sancai_decide.py`; `scripts/sancai_capability.py` | [code-verified] |

| C37 | `next.action` 至少包含 `start`/`approve`/`accept`/`dispatch`/`wait`/`none`/`budget-grant`/`integration`/`integration-failed`/`review`；`none` 也出现在无待派发 WO 的中间态，不只终态。 | `scripts/sancai_graph.py` `next_work_order`/`next_step` | [code-verified] |
| C38 | `oracle_fix` 是 EC 的第三种 type（与 `behavior_change`、`corpus_rebaseline` 并列）；oracle 错也要提交 EC。 | `scripts/sancai_change.py` `TYPES` | [code-verified] |
| C39 | integration 的跳过条件是没有 policy **或** `required=false`；两者都直接进 `reviewing`；只有 `required=true` 必须 `integrating`。 | `scripts/sancai_integration.py` `required`; `scripts/sancai_state.py` `cmd_transition` | [code-verified] |
| C40 | 当前 WO 没有 `depends_on`，也没有 WO 级 `acceptance`；顺序由串行 claim 与 `owned_files` 不重叠保证，验收由 `intent.acceptance[]` 承担。 | `scripts/sancai_state.py` `cmd_add_wo`/`cmd_claim` | [code-verified] |
| C41 | 缺 G0 evidence 属于 `problems → blocked`；只有 evidence 存在且 `success=false` 才是 `changes_requested`。 | `scripts/sancai_gate.py` | [code-verified] |
| C42 | `active` 不是 `position()` 的字段，而是 `status_object()` 注入；`progress_detail.verified` 是已验证 WO 数的正确路径。 | `scripts/sancai_graph.py` | [code-verified] |
| C43 | `deadline_seconds` 从 `control.started_at` 起算；grant 只抬高上限，不重置起点。 | `scripts/sancai_control.py` | [code-verified] |
| C44 | 暂停时没有 `report` 动作；允许 `budget-grant`/`abandon`/`accept` 与只读 `status`/`card`/`timeline`。 | `scripts/sancai_hook.py`; `scripts/sancai_graph.py` `next_step` | [code-verified] |
| C45 | `executor_context_id` 仅由 `init` 写入；`reversible`/`blast_radius` 只是 WO 声明，不参与 capability 写入判定。 | `scripts/sancai_state.py`; `scripts/sancai_capability.py` | [code-verified] |
| C46 | core coverage 若 `core_globs` 未匹配任何文件，报告为 0%（硬 0%，不是加权 0%）；有未测量的 core 文件同样 0%。 | `scripts/sancai_tests.py` `coverage_summary` | [code-verified] |

**计数：46 条 claim。**

---

## 附：写作时最容易误用的五个事实

1. **“blocker finding = blocked”**：错。blocker/critical 让 gate 结果是 `changes_requested`；`blocked` 是协议/证据/预算问题。见 `scripts/sancai_gate.py`。
2. **“hidden_checks 对 agent 保密”**：错。它们在 `intent.json` 里，agent 可读；只是 harness 侧兜底。见 `scripts/sancai_check_ac.py` 与 `validate_intent`。
3. **“H3 accept = git commit”**：错。accept 是项目账本 closeout 事务；git commit 是另一条路径。见 `scripts/sancai_closeout.py`。
4. **“科学审计角色会自动闭环”**：当前代码存在 `executing` 不允许 spawn science-auditor、但 G3 又要求审计的张力；实际可能需要 PM/verifier 直接 `record-audit`。见第 8 节第 1 条。
5. **“EC 覆盖所有 protected change”**：只对 `git diff HEAD` 和 untracked 成立；已提交的改动不在 `changed_files` 中，存在绕过缺口。见 `scripts/sancai_change.py` 与第 8 节第 17 条。

---

## 附：OUTLINE §8 “写作前必须确认的 12 项”速答

> 对应 `docs/sancai/book/OUTLINE.md` §8（第 467–482 行）。以下为当前代码/文档证据；标 `[needs-check]` 的仍需主编或技术编辑拍板。

1. **版本一致性** — 已确认一致：`docs/sancai/book/index.html:19`、`assets/book.js:8` 写 `v0.12.0-rc.1`；`plugins/sancai-loop-plugin/.claude-plugin/plugin.json` 与根 `.claude-plugin/marketplace.json` 的 sancai 条目也都是 `0.12.0-rc.1`。`[code-verified]`
2. **“四类人类判断” vs “三类 escalation trigger”** — 必须分开写。设计文档的四类是：价值/优先级歧义、不可逆/高爆炸、残余风险接受、权威扩张（`docs/sancai/design/first-principles-design.md:180-186`、`:359`）。当前 `sancai_escalate.py new --type` 只有三类：`irreversible`、`out_of_scope`、`spec_ambiguous`（`scripts/sancai_escalate.py` argparse）。映射建议：不可逆→`irreversible`；价值/优先级歧义→`spec_ambiguous`；权威扩张→`out_of_scope`；残余风险接受→H3 的 `waive:`/`defer:` disposition，不是 escalation 类型。`[code-verified]`
3. **`reviewing → executing` 是否存在** — 存在。`scripts/sancai_state.py` `RUN_TRANSITIONS` 明列 `reviewing -> executing`；`cmd_transition` 要求存在失败的 integration attempt（`integration.load_evidence` 非空且 `success` 为假）。README 的状态机图未画这条边，书里可以画，但必须注明“仅 integration 失败回退”。`[code-verified]`
4. **状态行格式与 schema 名** — 当前是 Sancai，不是 AITL。`scripts/sancai_hook.py::status_line` 输出 `Sancai {run} | {state} | {stage} | {progress} | next={action}`，有 open escalation 时追加 `| esc=...`；`scripts/sancai_graph.py::position` 的 `schema_version` 是 `"sancai.status.v1"`。`[code-verified]`
5. **角色清单与 PM 身份** — 6 个可派生子代理：`sancai-explorer`、`sancai-design-critic`、`sancai-researcher`、`sancai-executor`、`sancai-verifier`、`sancai-science-auditor`（`plugins/sancai-loop-plugin/agents/` 下 6 个 `.md`）。PM 是主会话，不是子代理；不要写“七个 Agent 并行”。`[code-verified]`
6. **session 策略的强制程度** — “fresh verifier/auditor”是角色卡与流程约束，不是代码强制的进程隔离。代码只做：`context_id` 不得等于 executor/claim context（`sancai_gate.py::validate_verifier`）；`SubagentStop` 要求 verifier transcript 才写 attestation（`sancai_hook.py`）；hook 按状态限制可派生的 subagent 类型（`planning` 只允许 explorer/design-critic/researcher，`executing` 只允许 executor/verifier，`reviewing` 只允许 verifier/science-auditor）。没有“同一个 verifier 会话不得复用”的代码检查；teammate 模式对 verifier/auditor 只是文档禁止。`[code-verified; teammate enforcement needs-check]`
7. **脚本清单** — 实际 `scripts/*.py` 有 21 个；README 脚本表只列了 17 个，缺 `sancai_change.py`、`sancai_integration.py`、`sancai_closeout.py`、`sancai_tests.py`（另有 `sancai_paths.py` 已在表中）。附录 C 以实际文件为准。`[code-verified]`
8. **`max_human_rounds` 计数范围** — 当前实现会计入：H1 `sign`、`record-intent`；`verifier-prepare`；H2 `approve`/`reject`（`sancai_escalate.py:37-44`、`:195`、`:231`）；H3 `accept` 是直接 `human_rounds += 1`，没有走预算检查（`sancai_state.py::cmd_accept`）。因此“H2/H3/verifier-prepare”基本成立，但要补一句 accept 的计数不先做上限检查。`[code-verified]`
9. **`science` 字段与检测信号** — `intent.science` 校验键：`required`（bool）、`confidence`（high/medium/low）、`signals`（字符串 list）、`reasons`（字符串 list）、`agents`（{researcher, science-auditor} 子集）。`required=true` 至少一条 reason 且必须有 researcher；numeric 类 signal 必须有 science-auditor（`scripts/sancai_science.py::validate_block`）。`detect` 的文本信号：formula、paper、dataset、statistics、numeric_claim、simulation、experiment；仓库信号：`*.ipynb`、data/datasets/corpus/papers/experiments/fixtures 目录、依赖文件中的 numpy/scipy/pandas/statsmodels/sklearn/sympy/pytorch/tensorflow/jax/stats。detect 返回 `suggested_agents`，写 intent 时要映射成 `agents`。`[code-verified]`
10. **closeout 幂等细节** — `closeout_sha` / `effect_sha` 只覆盖 base plan：`requirements_before/after`、staged TODOs、integration evidence、`blueprint_regenerate`；disposition 不覆盖（`closeout.py::base_plan`、`closeout_sha`、`build_plan`）。accept 卡消费后 journal 五阶段；resume 规则：`authorized` 无 `.used` 拒绝、有 `.used` 前进；`card_consumed`/`project_applied` 幂等 replay；已 `accepted` 只补 journal；`abandoned` 拒绝。TODO id 在 closeout 时从 `backlog.next_todo` 分配；resume 不重建 plan，所以 id 不重排。`[code-verified]`
11. **能力表实际允许项** — `DEFAULT_TABLE` 见 `sancai_capability.py:27-60`；Bash 不是简单前缀匹配，而是 `_bash_policy` 的 argv 级策略：`npm test`、`npm run test|lint|build|typecheck|check`、`pytest`、`uv run pytest|ruff|mypy`、`go test|build|vet`、`cargo test|build|check|clippy`、`dotnet test|build`、`mvn/gradle test|package|verify|build|check`、`make test|build|lint|check`、只读 git、只读搜索等可直接允许；`git push/merge/rebase/reset/clean/restore/rm/mv`、依赖安装、`rm/mv/cp/...` 需要 token。agent 可用 `python3` 运行 harness 脚本，但人类决策子命令（sign/accept/abandon/record-intent/budget-grant、escalate approve/reject、verdict prepare、requirements promote/accept/defer/reject）被拒绝。`[code-verified]`
12. **测试状态** — 2026-11-28 在 `plugins/sancai-loop-plugin` 下执行 `python3 -m pytest tests -q`：204 passed in 85.34s；`python3 tests/pokayoke_audit.py` 运行完成，各场景 `[OK]`，无失败（README 称 13 个对抗场景）。`[code-verified]`

### 仍标 `[needs-check]` 的点

- **Science-required 运行的角色闭环**：见第 8 节第 1 条。代码路径存在张力，书里若写“自动 spawn science-auditor”需主编确认是否按设计意图写、还是按当前 workaround 写。
- **Verifier/auditor 的 teammate 禁止**：角色卡与 SKILL 明确禁止，但 hook 只按 `Task/Agent` 的 `subagent_type` 检查；teammate 模式是否真的能绕过，未做运行验证。
- **`accept` 的 human-round 上限**：代码直接 +1，是否是有意为之，需技术编辑确认。
- **`hidden_checks` 的定位**：代码可执行但不保密；若书里要称“隐藏检查”，建议改成“harness 侧兜底检查”。
