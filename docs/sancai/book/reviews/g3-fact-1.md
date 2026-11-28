# G3 事实核查 · 第 01–08 章

- 审查对象：`docs/sancai/book/01-control-crisis.html` – `docs/sancai/book/08-verification.html`
- 对照基线：`docs/sancai/book/SOURCE-NOTES.md`、`docs/sancai/book/OUTLINE.md`、`plugins/sancai-loop-plugin/` 代码
- 版本：`0.12.0-rc.1`（`plugins/sancai-loop-plugin/.claude-plugin/plugin.json` 与 `.claude-plugin/marketplace.json:52` 一致）
- 只读审查；未编辑正文；未阅读其他审稿人报告或 `reviews/ch01-*.md`。

## 结论

**PASS WITH CHANGES**

硬数字、版本、代码坐标与大部分机制断言可追溯。发现 1 条 P0（图 8.2 把「缺证据」误写成 `changes_requested`）与 1 条 P1（图 4.1 把 H3 拒绝写成独立回退条件）。两者都在「门禁语义」这一承重位置，建议修订后复审该两处。

## P0（1 条）

- **[08] `docs/sancai/book/08-verification.html:186`（图 8.2 desc）与 `:202`（SVG 第 2 行）— 「evidence 缺失，或 evidence.success = false」→ `changes_requested`。**
  - 为何错：`plugins/sancai-loop-plugin/scripts/sancai_gate.py:222-223` 在 `evidence is None` 时把 `"no G0 evidence for verifier"` 放进 `verifier_problems`；`:228` `problems += verifier_problems`；`:272-273` 只要 `problems` 非空就 `result = "blocked"`。因此**缺 evidence 是 `blocked`**，不是 `changes_requested`；只有「evidence 存在但 `success=false`」才是 `changes_requested`（`:274-276`）。
  - 该断言还与本文件 `:239`（`blocked` = 协议/证据设置问题）及 `03-trust-model.html:150`（缺 evidence → `blocked`）直接矛盾。
  - 修正：第 2 行拆开——缺 evidence 归第 1 行 `problems`（`blocked`）；第 2 行只保留 `success=false`。

## P1（1 条）

- **[04] `docs/sancai/book/04-architecture.html:52`（图 4.1 desc）与 `:102`（SVG 边标签）— 「G0-R 失败与 H3 拒绝都退回 executing」/「H3 拒绝 / integration 失败」。**
  - 为何不成立：`plugins/sancai-loop-plugin/scripts/sancai_state.py:561-566` 在 `cur in ("integrating", "reviewing")` 且 `nxt == "executing"` 时，要求 `integration.load_evidence` 非空且 `success` 为假；**H3 拒绝本身（integration 已通过时）不满足该谓词，不能回 `executing`**。
  - `plugins/sancai-loop-plugin/references/integration-gate.md:91-92` 也只说 `integrating → executing` 与 `reviewing → executing` 需要一次失败尝试，未把 H3 拒绝列为触发条件。
  - 同章 `04-architecture.html:208` 已正确写「只有存在失败的 integration attempt，才能从 integrating 或 reviewing 回到 executing」，故 `:52/:102` 是内部不一致的过度归因。
  - 修正：边标签与 desc 去掉「H3 拒绝」，改为「integration 失败（存在失败 attempt）」；若要保留 H3 拒绝语义，须写明它只有在此后产生失败 attempt 时才可回退。

## P2（2 条）

- **[04] `docs/sancai/book/04-architecture.html:127`（亦见 `:52`、`:113`）— 「executing → reviewing 只在没有 integration_policy 的 legacy run 上允许」。**
  - `plugins/sancai-loop-plugin/scripts/sancai_integration.py` 的 `required(intent)` 在 policy 存在但 `required=false` 时也返回 `False`，此时同样允许跳过 `integrating`。表述应改为「integration 不需要时（无 policy 或 required=false）」。

- **[06] `docs/sancai/book/06-work-order.html:156` — 表 6.1 说 `reversible`「供升级与能力判断」。**
  - 同页 `:163` 明确「capability 的写入判定主要看 claim 与 owned_files，不会因为 `reversible=false` 就自动拒绝一个写操作」。表格措辞会让读者误以为它是能力谓词；建议改为「供升级与人类判断」。

## 已验证

- **版本一致**：插件 manifest 与根 `marketplace.json:52` 均为 `0.12.0-rc.1`；八章 footer 一致，无版本漂移。
- **ch01**：开头明确标注「合成示例」「以量级示意（非实测）」；8 WO、200+ 工具调用、40+ 文件、2 个审查槽位均为 synthetic，不构成 measured 断言。四条代码坐标存在。
- **ch02**：P1–P9、六契约、I1–I9、L0–L5 与 `docs/sancai/design/first-principles-design.md` 一致；代码坐标存在；无硬数字。
- **ch03**：`plugins/sancai-loop-plugin/references/verification-standard.md:41-66` 恰为编号 1–19 条；「19 条」与 ch07/08 的引用一致。残余风险（非沙箱、`SANCAI_SECRET` 可读、token 进 stdout/events、自报字段、science 审计只校验 verdict 值、已提交改动不在 `git diff HEAD`）与 `SOURCE-NOTES.md` 一致。`03-trust-model.html:150` 的「缺 evidence → blocked」正确。
- **ch04**：`RUN_TRANSITIONS` / `WO_TRANSITIONS` 与 `sancai_state.py` 一致；`executing → reviewing` 仅在 integration 不需要时允许；`verified` 只能由 `sancai_gate.py --apply` 写入；`accepted` / `abandoned` 只能经 `accept` / `abandon` 进入。
- **ch05**：`scripts/sancai_intent.py:50-131` 的七信号与阈值一致——`goal_short`（<30 字符）、`vague_term`（`VAGUE_TERMS` 含 robust/scalable/better）、`non_goals_missing`、`acceptance_weak`、`manual_ratio_high`（>20%）、`owned_files_missing`、`open_question`；非 aligned 时 `sys.exit(2)`。alignment 块 11 字段（`schema_version`/`status`/`recorded_at`/`session_id`/`answers`/`reason`/`signals`/`questions`/`questions_sha`/`signals_sha`/`resolutions`）逐一核对一致。`scripts/sancai_card.py:163-165` 为 Start/Edit/Cancel；`scripts/sancai_state.py:139-140` 的 `intent_snapshot` 排除 `approval`；budget 默认 10/6/172800、最小 1/1/60 与 `sancai_control.py` 一致；`acceptance` 的 `id`/`run`/`expect` 必填与 manual >20% 拒绝一致。
- **ch06**：`scripts/sancai_state.py:642-648` 的重叠检查遍历全部 `work_orders`、仅对非 integration 新 WO 生效；`validate_owned_files` 只做 `normpath`、不展开 glob（`:225-240`）；`scripts/sancai_capability.py:187-192` 的 `_in_owned` 为精确字符串比较；`cmd_claim` 不修改 `wo.state`，写 `{wo, by, session_id, context_id, ts}` 并消费 attempt；`cmd_wo_transition` 拒绝直接 `verified`，`merged`/`blocked` 清空 claim。
- **ch07**：`agents/sancai-executor.md:44` 的循环文本为 `read → plan → implement → test → progress update → repeat`；`references/progress-updates.md:16-18` 的 `L2-harness/progress.md` 与 `audit/events.jsonl` 一致；`scripts/sancai_state.py:790,:1150` 的 `progress --status/--item` 一致；`scripts/sancai_paths.py:135-146` 的 EC 草案在 L1、冻结在 L2 一致；`references/verification-standard.md:45,:63` 第 5 条为测试弱化、第 17 条为 oracle 独立，与 `07-execution.html:170` 一致；3–5 文件建议见 `references/execution-discipline.md:33`。
- **ch08**：`scripts/sancai_gate.py:176-183` 在无 pre-problem 时运行 `sancai_check_ac.py`；`:272-289` 的判定优先级与正文一致（problems→blocked；`success=false`→changes_requested；science fail→changes_requested；blocker/critical→changes_requested；pass→verified；其余→changes_requested）；`:87` 只检查 `verifier_token` id、不复验 MAC；`scripts/sancai_verdict.py:136,:148,:212-215` 的 `VT-<12hex>`、stdout `<token_id>:<token_value>`、pass 禁 blocker/critical 均一致；`:317-321` 的 `--apply` 规则一致；science 缺失→blocked、fail→changes_requested 一致。
- **代码坐标**：八章引用的 `docs/sancai/design/first-principles-design.md`、`observability-design.md`、`run-closeout-design.md`、`plugins/sancai-loop-plugin/tests/pokayoke_audit.py`、`skills/sancai-loop/SKILL.md`、`commands/sancai.md` 等均存在。

## 核查边界

- 本报告只覆盖第 01–08 章；第 09–18 章与附录由其他审查员负责。
- 未做逐字校订；表格 caption 重号（ch02 的 `表 2.3` 出现两次、ch03 的 `表 3.2` 出现两次）属编辑问题，未计入 finding。
- 第 08 章「19 条中第 5、6、7–10、14–19 条依赖 verifier」是对检查项性质的概括；代码只机械执行其中一个子集，该概括与 `SOURCE-NOTES.md` 不冲突，未计为事实错误。
