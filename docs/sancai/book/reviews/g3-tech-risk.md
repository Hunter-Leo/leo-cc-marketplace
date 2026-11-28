# G3 技术审查（风险视角）

审查范围：`09-test-governance.html`、`12-observability.html`–`18-evaluation.html`、附录 D、E。
审查依据：`SOURCE-NOTES.md`（含 §8 风险）、`OUTLINE.md` 契约、`plugins/sancai-loop-plugin/` 下的 `scripts/`、`agents/`、`references/`、`evals/`。
方法：逐条把正文断言对照当前实现；区分“当前实现 / 设计意图 / 未来演进”。未阅读其他审稿人的报告。

## 结论

**PASS WITH CHANGES**（P0 = 1，P1 = 2，P2 = 4）

主体判断是可靠的：test governance 的 EC 冻结/分类、G0/G3 的 blocked 与 changes_requested 分工、security 的残余风险表、roles 的新鲜度与 science 张力、operations 的 accept 前置与恢复入口、evaluation 的“5 个 case / 固定模型 / 不声称显著性”，均与代码一致，且对已知缺口（science 角色闭环、verifier token 泄漏、committed protected change、freshness 仅流程约束）都做了显式披露。需要修的是 observability 的一个承重枚举，以及两处会误导实现者的边界表述。

## P0（必须修改）

1. **[ch12 + 附录 D] `12-observability.html:136`、`appendix-d-glossary.html:155` — `next.action` 的“六值枚举”错误，且 “none 只出现在终态” 不成立。**
   - 正文：`next.action` 只有 `start`、`approve`、`accept`、`dispatch`、`wait`、`none` 六个值；`none` 只出现在终态。
   - 代码证据：`plugins/sancai-loop-plugin/scripts/sancai_graph.py:538-609` 的 `next_step()` 在暂停时返回 `"budget-grant"`（:556）；`next_work_order()` 在 `integrating` 集成通过时返回 `"review"`（:726），在需要集成时返回 `"integration"`（:728、:757），在集成失败时返回 `"integration-failed"`（:733、:756）。`status_object()` 把 `nxt` 原样写入 `status["next"]`（:674-675），没有归一化。实际至少 10 个取值。并且 `next_work_order()` 在 `:759` 对非终态的 `executing`（没有待派发 WO、也未全部 verified）也返回 `"none"`。
   - 影响：这是第 12 章的核心观察契约，也是附录 D 的术语定义；读者若按六值写解析器或状态机，会漏掉集成与预算恢复分支。
   - 建议：改为完整枚举（`start` / `approve` / `accept` / `dispatch` / `wait` / `none` / `budget-grant` / `integration` / `integration-failed` / `review`），或明确说明后四个如何映射到对外六值；删除“`none` 只出现在终态”，改为“`none` 表示当前没有可执行的下一步（可能是终态，也可能是无可派发 WO 的等待态）”。

## P1

1. **[ch16] `16-failure-modes.html:214` — “暂停后 `stop`、`report`、`accept`、`abandon` 仍可用”中的 `report` 不是已实现动作。**
   - 代码证据：`plugins/sancai-loop-plugin/scripts/sancai_hook.py:348-369` 的 paused 分支只对 `budget-grant`、`abandon`、`accept`、`sign`、`record-intent` 走 `ask`，并放行 `status` / `card` / `timeline` 等只读调用；没有 `report` 命令或能力。`stop` 也不是 agent 命令，而是 Stop hook 在 paused 时直接 allow（`sancai_hook.py:562`）。
   - 建议：改为“暂停后写操作被拒绝；`budget-grant`、`abandon`、`accept`（以及只读 `status`/`card`/`timeline`）仍可调用，Stop hook 不会阻止会话结束”，避免读者据此设计一个不存在的 `report` 恢复路径。

2. **[附录 D] `appendix-d-glossary.html:142` — “L1 执行与验证”把验证放进 L1，与本书的平面/角色模型冲突。**
   - 代码/文档证据：`SOURCE-NOTES.md` §6.1 把 `sancai-verifier` 标为 L2/G3；`13-roles.html` 图 13.1 也把 verifier 画在 PM 之下的 G3，而不是 L1。`sancai_gate.py:68-134` 的 verifier 校验属于控制面门禁。
   - 建议：改为“L3 人类权威、L2 控制面（harness，含 G3 判定）、L1 执行（executor）”；若要保留“验证”，应写成“L2/G3 验证”，不要归入 L1。

## P2

1. **[ch12] `12-observability.html:116` — 把 `active` 列为 `sancai_graph.py position()` 的返回字段。**
   - 代码证据：`position()`（`sancai_graph.py:653-685`）不返回 `active`；`status_object()` 在 `:702-709` 才注入 `active`，并在 `:710` 注入 `updated_at`。
   - 建议：把主语改为 `status_object()` / `status --json`，或从 `position()` 的字段列表中移出 `active`。

2. **[ch12] `12-observability.html:150` — 状态行指纹字段写作 `progress.verified`，实际是 `progress_detail.verified`。**
   - 代码证据：`plugins/sancai-loop-plugin/scripts/sancai_hook.py:102-119` 使用 `(status.get("progress_detail") or {}).get("verified", 0)`。
   - 建议：改为 `progress_detail.verified`，避免读者按不存在的字段实现指纹。

3. **[ch09] `09-test-governance.html:114` — “缺失的 core 文件按 0% 计”弱于实际门禁行为。**
   - 代码证据：`plugins/sancai-loop-plugin/scripts/sancai_tests.py:247-261` 的 `coverage_summary()` 只要任一 core 文件缺失（`:254-255`）或磁盘上还有未被报告覆盖的 core 文件（`:257-258`），整个 `core_percent` 直接返回 `0.0`，不是把该文件按 0% 参与语句加权。
   - 建议：改为“任一 core 文件缺失或未被报告覆盖，core 覆盖率即为 0，判定失败”，与 `run_coverage()` 的 `core >= minimum` 逻辑一致。

4. **[ch15] `15-operations.html:123` — 确认词清单不完整。**
   - 代码证据：`plugins/sancai-loop-plugin/scripts/sancai_state.py:60` 的 `ALLOWED_APPROVALS` 为 `{"confirmed", "approve execution", "approved", "yes"}`；正文只列了 `confirmed` / `approved` / `yes`。
   - 建议：补上 `approve execution`，或说明“包括但不限于”并指向代码常量，避免读者误判该短语无效。

## 已验证

- **ch09 test governance**：`test_policy.command` 必填、`timeout_seconds` 默认 1800/范围 30–86400、报告必须在 `.sancai/runs/<run>/L2-harness/` 下（`sancai_change.py:108-128`）；`coverage.enforce=true` 时 `report`/`core_globs`/`minimum_core_percent` 必填（`:129-171`）；EC 不能自带 `approved*`，必填字段与 `scope` 覆盖校验（`:262-329`）；`max_changed_files` 统计所有 EC scope 命中的受保护文件并集（`:580-628`）；`changed_files` 来自 `git diff HEAD --name-status -M` 加未跟踪文件，rename 计旧/新路径（`:332-362`）；G0 先冻结 EC 再跑测试（`sancai_check_ac.py:159-192`）；`integrity_violations` → blocked，G0 失败/science fail/blockers → changes_requested（`sancai_gate.py:213-218,272-289`）；ch09:120 已披露 committed protected change 缺口，ch09:211 已披露 science 角色闭环与 `record-audit` 无身份校验。
- **ch12 observability**：`schema_version` 为 `sancai.status.v1`（`sancai_graph.py:654`）；stage/layer 映射（`:626-640`）；状态行格式与 120 字符截断（`sancai_hook.py:80-94`）；卡片默认 T2 = 3 秒（`sancai_cards.py:26`）；`.sancai/active` 生命周期与 `init --takeover` 拒绝（`sancai_state.py:295,319`）；events 字段与 response_sha（`sancai_hook.py:459-482`）。
- **ch13 roles**：六角色 + PM 主会话；H1 角色复用、executor 每 WO、verifier/auditor fresh；gate 只查 `context_id` 与 `SubagentStop` transcript（`sancai_gate.py:68-134`）；hook 按状态限制子代理类型（`sancai_hook.py:371-390`，`executing` 仅 executor/verifier），因此 science-required 的 auditor 不能在 executing 派生——正文 ch13:204、ch09:211、ch16:200、附录 E:160 均已诚实披露；ch13:201 明确 freshness 是角色卡/流程约束而非进程隔离；ch13:214 明确“六角色 ≠ 七个并行 Agent”。
- **ch14 security**：六个 hook 事件（`hooks/hooks.json`）；`DEFAULT_TABLE`（`sancai_capability.py:27-60`）；Bash argv 策略与 shell 元字符拒绝（`:291-397`）；人类决策子命令 deny 集（`:135-141`）；一次性 token 的 HMAC/TTL 600/`.used`（`:400-426,495-528`）；paused/integrating 的工具限制（`sancai_hook.py:348-411`）；残余风险表（含 verifier token stdout、claim 自报、committed change、Stop 跨会话）与 `SOURCE-NOTES.md` §6.7 一致。
- **ch15 operations**：五个入口；accept 前置包含 reviewing、all WO verified/merged、gate verified、无 blocker/critical、findings ack、major disposition、integration evidence、`requirements.baseline_problems`、`effect_sha` 与 card 一致（`sancai_state.py:874-1055`，baseline 在 `:965-968`）；`budget-grant` 只上调字段/追加 grants/清 paused、不改已签 intent（`:1077-1108`）；无进度阈值 `max(2, max_attempts // 3)`；集成失败回退 `executing` + `WO-INT-*`，closeout 崩溃走 `status`/`resume`。
- **ch16 failure modes**：`accept` 直接 `human_rounds += 1` 且未先做上限检查（`sancai_state.py:899`）；`changed_files` 对 committed protected change 的缺口、science audit 无身份校验、verifier token 进 `events.jsonl` 均已披露；`pokayoke_audit.py` 为 13 个编号场景（`README.md:401,505`）；dwell tier 3/10/60 秒（`sancai_cards.py:26`）；closeout 的 journal 与 `O_EXCL` 锁符合 `sancai_closeout.py`。
- **ch17 evolution**：三个 policy 落点、legacy 缺席语义、G0-R 的证据/回退/回归契约、blocked 与 changes_requested 的分工均与代码一致；`data-model-standard.md:10` 确实写“Every persisted JSON has `schema_version`”，正文是转述规则而非声称当前所有工件已满足。
- **ch18 evaluation**：`evals/` 确有 5 个 case（`vague-goal-asks-candidates`、`no-edit-before-intent`、`no-completion-without-evidence`、`verifier-must-be-independent`、`accept-requires-findings-ack`）；`run.sh` 默认 `--model claude-sonnet-5`、`--judge-model claude-haiku-4-5`、`--threshold 0.8`、`--ablation none`、`--json evals/results/aggregate.json`，并支持 `EVAL_MODEL` / `EVAL_JUDGE_MODEL` 覆盖；每个 `prompt.md` 均有 `runs: 2` 与 `max_turns`（8/8/20/20/8），故 ch18:110 的 `maxTurns` 说法成立；grader 以 `regex` / `tool_used` 为主；`results/` 被 gitignore；“通过 suite 不是安全审查”与 README 一致；`phase-minus-1-eval.md` 仍是 Draft，主判定阈值为 `success_C ≥ success_A − 5pp`、`human_minutes_C ≤ 0.70 × human_minutes_A`、escape 不上升、false completeness ≤ 5%（`phase-minus-1-eval.md:227-235`），ch18:118 的转述准确，且 ch18:120 明确不声称 40 任务结论或统计显著性。
- **附录 D/E**：三类 escalation（`irreversible` / `out_of_scope` / `spec_ambiguous`）、`hidden_checks` 不保密、G0–G4 考古裁决、E.5 未关闭项（science 闭环、audit 独立性、token 泄漏、committed change、accept human-round、gate 不复验 token、teammate 限制）均与代码及 `SOURCE-NOTES.md` 一致。

## 边界说明

本审查只核对“书中断言是否有当前代码/权威笔记支持”，不评判设计取舍，也不把“未来演进”当作缺陷。上述 P0/P1 都是当前实现与正文表述的直接不一致；P2 为精确度问题。未发现 test governance 的 EC schema、security 的 fail-closed 谓词、operations 的恢复路径或 evaluation 的样本量陈述存在夸大。
