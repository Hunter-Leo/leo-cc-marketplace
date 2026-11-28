# G3 技术审稿 · 核心机制（01–08、10、11、附录 A/B/C）

审稿人：book-g3-tech-core（独立技术编辑，未参与写作）
基线：`feat/sancai-loop`，插件 `0.12.0-rc.1`
依据：`docs/sancai/book/SOURCE-NOTES.md`（权威事实底稿）、`OUTLINE.md` 章节契约、仓库当前代码
范围：`01-control-crisis.html` – `08-verification.html`、`10-integration-closeout.html`、`11-loop-control.html`、`appendix-a-schema.html`、`appendix-b-states.html`、`appendix-c-commands.html`
未读：其他审稿人的报告（按要求保持独立）

---

## 结论

**PASS WITH CHANGES**

- P0：0
- P1：1
- P2：5

核心状态机、门禁优先级、证据字段、closeout 事务、预算与指纹的描述与当前代码高度一致。没有发现错误的 gate 结果、错误的状态迁移或不存在的主代码路径。需要修改的是一处“卡片行为”表述，以及五处 schema/前置条件的范围写错。

---

## P0（must fix）

无。

---

## P1

### P1-1 `[05] 05-intent.html:213` — Start 选项被写成卡片级门控，实际只在签署命令层强制

原文：

> intent 卡只有三个选项：Start、Edit、Cancel。Start 只在 alignment 为 `aligned` 或显式 `deferred` 时可用……

读起来是卡片会按 alignment 状态禁用 Start。实际不是。

代码证据：

- `plugins/sancai-loop-plugin/scripts/sancai_card.py:162-166`：`_intent_payload` 的 intent 分支无条件写入三个选项 `Start` / `Edit` / `Cancel`，没有任何 alignment 条件或 disabled 字段。
- `plugins/sancai-loop-plugin/scripts/sancai_card.py:350`：alignment 状态只作为 `alignment_status` 放进 payload 供人阅读，不参与选项生成。
- 真正的强制在签署命令：`plugins/sancai-loop-plugin/scripts/sancai_state.py:214-223` `require_alignment`；调用点为 `cmd_sign` 的 `scripts/sancai_state.py:365` 与 `cmd_record_intent` 的 `scripts/sancai_state.py:431`。

建议修法：改为“卡片始终列出 Start；点击后 `record-intent` / `sign` 通过 `require_alignment` 拒绝未对齐的 intent；卡片 payload 显示 `alignment_status` 供人判断”。若希望书里写“Start 不可用”，则需要先实现卡片级禁用，而不是只靠下游命令拒绝。

---

## P2

### P2-1 `[10] 10-integration-closeout.html:128` — integration report 目录被写得比代码更窄

原文：

> `report` 可选且必须位于 `.sancai/runs/<run>/L2-harness/integration/` 下

代码证据：`plugins/sancai-loop-plugin/scripts/sancai_change.py:108-113` `validate_report_path` 只要求前缀 `.sancai/runs/<run>/L2-harness/`，并不要求 `integration/` 子目录。

建议修法：改为“必须位于 `.sancai/runs/<run>/L2-harness/` 下”；若 `integration/` 只是约定，明确写成约定。

### P2-2 `[A] appendix-a-schema.html:151` — `executor_context_id` 的写入者写成 “init / 状态更新”

代码证据：

- 唯一赋值点：`plugins/sancai-loop-plugin/scripts/sancai_state.py:334`（`cmd_init`）。
- 读取点：`plugins/sancai-loop-plugin/scripts/sancai_gate.py:79`、`plugins/sancai-loop-plugin/scripts/sancai_verdict.py:204`。
- 代码中没有“状态更新”时改写 `executor_context_id` 的路径。

建议修法：写入者改为 `init`。如果设计上允许后续更新，应补代码或在表里标注“当前仅 init 写入”。

### P2-3 `[A] appendix-a-schema.html:170` — `reversible` / `blast_radius` 被写成“用于授权”

原文：

> 可逆性与影响半径，用于授权与风险判断

代码证据：

- 只在 `plugins/sancai-loop-plugin/scripts/sancai_state.py:651-660`（`cmd_add_wo`）存储，默认 `reversible=true`、`blast_radius=low`。
- 只在 `plugins/sancai-loop-plugin/scripts/sancai_graph.py:200-201` 展示。
- `sancai_capability.py` / `sancai_hook.py` 的写入判定不读取这两个字段；`06-work-order.html` 的正文也明确说它们是声明，不是授权谓词。

建议修法：改为“用于展示与升级参考，不参与 capability 写入判定”。同时建议把 `06-work-order.html` 表 6.1 中 `reversible` 一行的“供升级与能力判断”一并收敛为“供升级参考”，避免与同章正文自相矛盾。

### P2-4 `[B] appendix-b-states.html:311` — “提交 G0”被写成有待强制的前置 claim/state

原文：

> 提交 G0 | 当前 claim 属于该 WO；WO 为 `in_progress` | `check_ac` | 没有 claim；claim 指向另一个 WO

代码证据：`plugins/sancai-loop-plugin/scripts/sancai_check_ac.py:116-137` 的 `main` 没有 claim 或 WO 状态前置检查；`wo_id` 来自 `--wo`，或在缺省时回退到 `run.claim.wo`（`:131-135`）。它会为任意存在的 WO 写 evidence。

建议修法：把该行标为“流程约定”，或注明“`check_ac` 本身不强制 claim/state；强制发生在 PM 编排与 gate 的 for_review 前置”。

### P2-5 `[10] 10-integration-closeout.html:213` — “minor 只需 --ack-findings”容易被读成 major 不需要 ack

原文：

> 只有 major findings 需要 disposition，minor 只需 `--ack-findings`

代码证据：`plugins/sancai-loop-plugin/scripts/sancai_state.py:951-953` 只要存在任何 finding 就要求 `--ack-findings`；major finding 还要求恰好一个 disposition（`:955-961`）。也就是说 major 既需要 `--ack-findings`，也需要 disposition。

建议修法：改为“任何 finding 都需要 `--ack-findings`；major finding 另需恰好一个 disposition；blocker/critical 永远不能 accept”。

---

## 已验证

以下内容逐项对照了当前代码/契约，未发现问题（或差异已在上面列出）。

### 状态机与门禁

- `scripts/sancai_state.py:41-48` `RUN_TRANSITIONS` 与书中第 4/10/附录 B 的转移表逐字一致；`planning→executing` 检查已签 intent、clean tracked tree，并记录 project baseline（`:554-574`）。
- `planning→executing` 的 alignment 前置通过签署快照间接保证（`require_signed_intent` + `intent_snapshot` 排除 `approval`，`:139-141`）；`require_alignment` 在 `cmd_sign`/`cmd_record_intent` 前置（`:214-223`、`:365`、`:431`）。
- `executing→reviewing` 在 `integration.required(intent)` 为真时被拒绝；`integrating/reviewing→executing` 要求失败的 integration attempt（`:575-600`）。
- `scripts/sancai_state.py:49-57` `WO_TRANSITIONS` 与第 6 章/附录 B 一致；`wo-transition --to verified` 被拒绝（`:742-748`）；`in_progress`/`for_review` 要求当前 claim 属于该 WO。
- `scripts/sancai_state.py:613-668` `cmd_add_wo`：`--req` 规则、`WO-INT-*` 前置、普通 WO 与所有已有 WO（不按状态过滤）的 `owned_files` 重叠检查、integration WO 豁免，均与第 6 章一致。
- `scripts/sancai_state.py:671-710` `cmd_claim`：仅 executing、无现存 claim、WO 为 pending/changes_requested/blocked；失败时 `control.pause` 并写 `budget_exhausted` 事件；claim 不改变 `wo.state`。
- `scripts/sancai_gate.py:137-370`：判定顺序与第 8 章表/图完全一致（problems→`blocked`；G0 失败→`changes_requested`；science fail→`changes_requested`；blocker/critical→`changes_requested`；pass→`verified`；其余→`changes_requested`）。`--apply` 的 for_review、blocked 不降级、EC 记录、清 claim 规则一致；全 WO verified 时自动进入 `integrating` 或 `reviewing`（`:343-355`）。
- `scripts/sancai_gate.py:180`：gate 在判定前确实重新运行 `sancai_check_ac.py`，第 8 章“G0 由 gate 触发”的说法成立。
- `scripts/sancai_check_ac.py:116-301`：`success` 合取、`expect` 的三种模式、hidden checks、tests/coverage/integrity 分支与第 8 章一致。注意 P2-4 的 claim/state 差异。

### 证据、verdict、attestation

- `scripts/sancai_verdict.py:136` 生成 `VT-<12hex>`；`:148` 把 `<token-id>:<secret>` 打到 stdout；`:130` prepare 消费 human round；`:212-215` 拒绝带 blocker/critical 的 pass。
- `scripts/sancai_hook.py:599-603`：Stop 无 session id 时 block；`sid != run_sid` 时 allow；与第 11 章描述一致。
- 第 8 章对残余风险的直说（gate 不复验 MAC、token secret 进入 stdout/事件日志、verifier 字段自报、science audit 可伪造、已提交改动不在 diff）与代码一致，未发现 overclaim。

### Loop control

- `scripts/sancai_control.py:17-20` 默认 10/6/172800；`:49-55` 最小 1/1/60；`:153-154` `no_progress_cap=max(2, max_attempts//3)`。
- `::consume_attempt`（`:124-138`）同时增加 run 级与 WO 级 attempts；第 11 章“一次 claim 各加一”成立。
- `::effective_budget`（`:93-102`）取基础值与所有 grant 的最大值；`cmd_budget_grant`（`sancai_state.py:1077-1110`）只上调、追加 grants、清除 paused/no-progress；第 11 章一致。
- 指纹的易变键集合 `sancai_control.py:165-167` 与第 11 章列出的 `collected_at/written_at/created_at/updated_at/started_at/finished_at/timestamp/duration_ms` 完全一致；payload 组成（`:313-333`）与书中描述一致。

### Integration 与 closeout

- `scripts/sancai_integration.py:63-98` policy 校验、`:319-343` check 前置（integrating/reviewing、已签 intent、未 paused、无 claim、全部 WO verified/merged、required）与第 10 章一致。
- `scripts/sancai_integration.py:271-288` evidence 的 `schema_version`、`output_head[:4000]` 等字段与附录 A 一致。
- `scripts/sancai_closeout.py`：`effect_sha`/`plan_sha`、journal 五阶段、resume 规则、O_EXCL lock 与 3600 秒 stale 清理均与第 10 章一致；`cmd_accept`（`sancai_state.py:975`）确实比较 `plan.effect_sha` 与 card `closeout_sha`。
- `scripts/sancai_requirements.py:270-284` baseline 记录 requirements/backlog/blueprint 三个文件哈希；`baseline_problems` 只在 marker 存在时检查，与第 10 章一致。
- `scripts/sancai_paths.py:74-198` 的目录布局（L3/L2/L1、gates、tokens、verifier、science-audit、expected-changes、integration、project-baseline、project-updates、closeout、audit、project、`status.last`、`capability-table.json`）与附录 B 一致。
- `closeout` 的 defer 生成 `finding` 类型、P1、`relation=related` 的 TODO（`sancai_closeout.py:138-164`），与第 10 章一致。

### Intent、卡片、脚本清单

- `sancai_intent.py:56-98` 的七类信号与第 5 章表 5.3 一致；`:131` 需要对齐时退出码 2；alignment 字段（`:235-250`）与第 5 章列出的字段完全一致。
- `sancai_state.py:139-141` `intent_snapshot` 排除 `approval`；`cmd_record_intent`/`cmd_sign` 都拒绝未对齐 intent。
- `sancai_card.py:609-630` 的卡片子命令与附录 C 一致；intent 卡选项为 Start/Edit/Cancel（但见 P1-1）。
- `scripts/*.py` 共 21 个，附录 C 的脚本清单、子命令、人类/agent 禁止路径与代码一致（`sancai_decide.py` 的唯一 agent 入口、`sancai_capability.py` 的 fail-closed 表、Bash argv 策略）。
- `agents/sancai-executor.md:94` 的报告契约 `verdict: PASS | FAIL | BLOCKED` 与第 7 章一致；`sancai_escalate.py:260` 只有 `irreversible/out_of_scope/spec_ambiguous` 三类，与第 7 章的提醒一致。

### 已读但未运行

- 未重新运行 `pytest`/`pokayoke_audit.py`；SOURCE-NOTES 记录 204 passed / 13 场景，本次仅做静态代码对照。
- 未读其他审稿人报告；未修改任何书稿或插件代码。
- `OUTLINE.md` 第 6 章契约仍写 `depends_on` 与 WO `acceptance` 字段，当前代码没有这两个字段；`06-work-order.html` 已正确写明“没有 depends_on”。这是 OUTLINE 陈旧，不是书稿缺陷，供主编收口时参考。
