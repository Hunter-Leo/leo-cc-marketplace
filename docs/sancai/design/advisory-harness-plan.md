# Sancai Advisory Harness 实施计划

> 对应设计：[`advisory-harness.md`](advisory-harness.md)  
> 状态：Implemented（0.13.0-rc.1）  
> 目标版本：`0.13.0-rc.1`  
> 原则：每个阶段独立可验证、可回滚；先让新行为有测试，再改旧路径。  
> 总体验证：`pytest`、`compileall`、`claude plugin validate`、`git diff --check`。

---

## 0. 实施前基线

### 0.1 记录当前状态

- [ ] 确认工作树干净，或明确记录未提交改动。
- [ ] 运行当前测试，记录基线：

```bash
python3 -m pytest plugins/sancai-loop-plugin/tests -q
```

- [ ] 运行当前插件校验：

```bash
claude plugin validate .
claude plugin validate ./plugins/sancai-loop-plugin
```

- [ ] 记录当前版本：`plugins/sancai-loop-plugin/.claude-plugin/plugin.json` 应为 `0.12.0-rc.3`。

### 0.2 建立改动边界

本计划只改：

- `plugins/sancai-loop-plugin/scripts/`
- `plugins/sancai-loop-plugin/tests/`
- `plugins/sancai-loop-plugin/evals/`
- `plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`
- `plugins/sancai-loop-plugin/commands/sancai.md`
- `plugins/sancai-loop-plugin/README.md`
- `plugins/sancai-loop-plugin/references/capability-table.md`
- `plugins/sancai-loop-plugin/CHANGELOG.md`
- `plugins/sancai-loop-plugin/.claude-plugin/plugin.json`
- `.claude-plugin/marketplace.json`
- `docs/sancai/book/`（版本脚注 + 相关章节）
- `docs/sancai/design/advisory-harness*.md`

不改：

- 业务仓库的 `.dev/`、`.team/`、`.sancai/` 数据；
- `sancai-handoff` 技能的既有逻辑；
- 现有 ledger / run / event 的数据格式（只追加字段）。

---

## 1. 阶段一：基础设施

### 1.1 `sancai_advisory.py`

新增文件：`plugins/sancai-loop-plugin/scripts/sancai_advisory.py`

职责：

- 定义级别：`INFO = "info"`、`CAUTION = "caution"`、`STRONG = "strong"`、`ERROR = "error"`。
- `is_strict()`：读取 `SANCAI_STRICT`，接受 `1/true/yes/on`。
- `emit(root, run, level, policy_id, reason, **meta)`：
  - 写 `audit/events.jsonl`；
  - 字段按设计 §6.2；
  - `command` 截断 200 字符并脱敏；
  - 写失败不抛异常（审计失败不能阻断主流程），返回 `False`。
- `counts(root, run)`：返回 advisory 统计。
- `format_message(level, policy_id, reason)`：生成一句人类可读文本，供 hook 使用。

约束：

- 不 import `sancai_hook.py`，避免循环依赖。
- 只用标准库。
- 路径解析复用 `sancai_paths.py`。

### 1.2 `sancai_view.py`

新增文件：`plugins/sancai-loop-plugin/scripts/sancai_view.py`

第一版职责：

- `render_terminal(kind, data, width=88)`：支持 `status`、`advisory`、`error`、`requirements`。
- `render_html(kind, data)`：生成独立 HTML。
- `write_html(kind, data, path)`。
- CLI：
  - `show --kind status --run <run> [--json]`
  - `show --kind advisory --run <run> [--limit 20] [--json]`
  - `show --kind requirements [--json]`
  - `html --kind <kind> --out <path>`
- 终端 helper：`box()`、`section()`、`table()`、`flow()`、`status_icon()`。
- 宽度 < 72 时退化为无框文本。

复用：

- `intent` 委托 `sancai_brief.render` / `render_html`；
- `card` 委托 `sancai_card.render`；
- 不在第一版重写这两个渲染器。

### 1.3 测试

新增：

- `plugins/sancai-loop-plugin/tests/test_advisory.py`
  - `emit` 写入正确字段；
  - `emit` 在目录缺失时自动创建；
  - `emit` 写失败返回 `False` 不抛；
  - `counts` 统计正确；
  - `is_strict` 解析 `SANCAI_STRICT`。
- `plugins/sancai-loop-plugin/tests/test_view.py`
  - `render_terminal("advisory", ...)` 不含 `{` / `[`；
  - `render_terminal("error", ...)` 包含问题、原因、下一步；
  - `render_html` 不含外部 `http` 资源；
  - `show --json` 输出可解析 JSON；
  - 窄宽度不抛异常。

### 1.4 验证

```bash
python3 -m pytest plugins/sancai-loop-plugin/tests/test_advisory.py plugins/sancai-loop-plugin/tests/test_view.py -q
python3 -m compileall -q plugins/sancai-loop-plugin/scripts
```

---

## 2. 阶段二：Hook 与 Capability

### 2.1 `sancai_hook.py`

目标：默认路径不再 deny/ask/block。

改动点：

- [ ] 新增 `advisory_response(level, policy_id, message, context=None, **meta)`：
  - 调 `sancai_advisory.emit`；
  - 返回 `{"systemMessage": ..., "hookSpecificOutput": {"hookEventName": event, "permissionDecision": "allow", "permissionDecisionReason": ..., "additionalContext": ...}}`。
- [ ] `deny()` / `ask()` / `block()` 保留，只在 `sancai_advisory.is_strict()` 时调用。
- [ ] `main()` 的每条旧 deny/block 分支改为：
  - strict：旧行为；
  - 默认：`advisory_response(...)`。
- [ ] `--subagent-stop`：
  - 无 verdict：只写 advisory，不调用 `wo_transition`、不清 claim。
  - 无 transcript：只写 advisory，不 block。
  - 有 transcript：保留 attestation 写入。
- [ ] `--stop`：
  - 不再返回 `{"decision":"block"}`；
  - 不再自动 pause；
  - 只返回 `systemMessage`。
- [ ] `--post-tool`：保留事件写入；新增 advisory 事件时避免重复。

旧分支映射：

| 旧位置 | 新 `policy_id` | 级别 |
|---|---|---|
| payload 解析失败 | `hook.malformed_payload` | `strong` |
| 人工决策命令 | `hook.human_command` | `info` |
| `run.json` 缺失/不可读 | `hook.missing_run` | `strong` |
| paused | `hook.paused` | `caution` |
| 子代理角色不匹配 | `hook.subagent_role` | `info` |
| integrating | `hook.integrating` | `caution` |
| 无 claim 写代码 | `hook.no_claim_write` | `caution` |
| Bash 能力检查 | `cap.*` | 由 classifier 决定 |
| MCP 能力检查 | `cap.*` | 由 classifier 决定 |
| Stop 未收口 | `hook.stop_unfinished` | `info` |
| SubagentStop 无 verdict | `hook.subagent_no_verdict` | `caution` |

### 2.2 `sancai_capability.py`

目标：`check()` 永远放行，新增 `classify()`。

改动点：

- [ ] 新增 `classify(tool, args, root, run=None) -> dict`。
- [ ] `check()` 保留签名，内部调 `classify()`，返回 `(True, reason)`。
- [ ] `classify()` 返回：
  - `allowed: True`
  - `level`
  - `policy_id`
  - `reason`
  - `would_have_blocked`
  - `meta`
- [ ] unknown tool → `info`。
- [ ] `SHELL_META` → `caution`；高风险组合 → `strong`。
- [ ] `_git_policy`：
  - 只读 → `info`（无提醒）；
  - `add/commit` 越界 → `caution`；
  - `push/merge/rebase/reset/clean/restore/rm/mv` → `strong`；
  - 非 sancai `switch/checkout` → `caution`。
- [ ] `_bash_policy`：
  - 人工决策命令 → `info`；
  - 直接 harness 脚本 → `info`；
  - 未列出二进制 → `info`；
  - `npm install` / `uv sync` → `caution`。
- [ ] 写文件：
  - 无 active claim → `caution`；
  - 路径不在 `owned_files` → `caution`；
  - 仓库外写 → `strong`。
- [ ] `mint()`：
  - 非交互不再拒绝；
  - token 作为可选审计字段。

严格模式：

- `SANCAI_STRICT=1` 时 `check()` 恢复旧返回值；`classify()` 仍可供审计使用。

### 2.3 测试

新增：

- `plugins/sancai-loop-plugin/tests/test_hook_advisory.py`
  - 无 claim 写入 → allow + `caution`；
  - 越界写入 → allow + `caution`；
  - paused 写入 → allow + `caution`；
  - integrating 写入 → allow + `caution`；
  - Stop 未收口 → 无 `decision: block`；
  - SubagentStop 无 verdict → 不改 WO 状态；
  - malformed payload → allow + `strong`；
  - strict mode → 旧 deny/block。
- `plugins/sancai-loop-plugin/tests/test_capability_advisory.py`
  - unknown tool → allow + `info`；
  - shell 元字符 → allow + `caution`；
  - `git push` → allow + `strong`；
  - `rm -rf` → allow + `strong`；
  - 仓库外写 → allow + `strong`；
  - strict mode → 旧 deny。

改造旧测试：

- 搜索 `assert not allowed` / `permissionDecision.*deny` / `"decision": "block"`；
- 默认模式改为 `assert allowed` + `level` 断言；
- 严格模式测试保留旧断言。

### 2.4 验证

```bash
python3 -m pytest plugins/sancai-loop-plugin/tests/test_hook_advisory.py plugins/sancai-loop-plugin/tests/test_capability_advisory.py -q
grep -R -n '"deny"\|"ask"\|"block"' plugins/sancai-loop-plugin/scripts/sancai_hook.py
```

`grep` 的输出应只出现在 strict mode 分支或注释中。

---

## 3. 阶段三：人工步骤降级

### 3.1 `sancai_cards.py` / `sancai_card.py`

- [ ] `DWELL_SECONDS` 默认全部 0；strict 模式保留旧值。
- [ ] `consume_card()`：
  - card 缺失 → `(True, "card omitted; advisory mode")`；
  - card 存在 → 校验哈希；失败只警告；
  - dwell 只在 strict 模式检查。
- [ ] `sancai_card.py:cmd_verify` 非 `--json` 模式改为 `print(render(card))`。
- [ ] 新增测试：
  - card 缺失可继续；
  - card code 缺失可继续；
  - strict 模式仍要求 card code / dwell。

### 3.2 `sancai_decide.py`

- [ ] `sign/approve/reject/accept` 的 `--card-id` / `--card-code` 改为可选。
- [ ] 无 card：`source="agent-confirmed"`，写 `info` advisory。
- [ ] 有 card：校验失败只警告。
- [ ] `requirements-*` 不再要求 human round。
- [ ] `verifier-prepare` 仍返回 token，但 token 可选。
- [ ] `mint` 非交互不拒绝。

测试：

- [ ] 无 card 的 `sign` 成功；
- [ ] 无 card 的 `accept` 成功（在数据完整的前提下）；
- [ ] 无 token 的 verdict 成功；
- [ ] strict 模式恢复旧要求。

### 3.3 `sancai_state.py`

- [ ] 新增 `--force`：`sign`、`record-intent`、`accept`、`transition`、`claim`、`wo-transition`、`budget-grant`。
- [ ] 新增 `--repair`：`status`、`transition`、`accept`。
- [ ] 策略性 `sys.exit` 改为可视化错误 + `--force` / `--repair`。
- [ ] `cmd_sign`：card 可选；human round 只记录；TTY 只在 `SANCAI_REQUIRE_TTY_SIGN=1` 要求。
- [ ] `cmd_transition`：
  - 非法转换：默认报错 + `--force`；
  - dirty tree / baseline → `caution`，不阻断；
  - reviewing 的 gate/evidence → `caution`，不阻断。
- [ ] `cmd_claim`：
  - 预算耗尽 → `caution`，继续；
  - 已有 claim → `caution`，`--force` 可覆盖。
- [ ] `cmd_accept`：
  - 所有策略检查转为 warning 列表；
  - 默认继续；数据不足以生成 closeout 时进入 `--repair`；
  - `--force` 写 `accept_override`，包含 warning 列表；
  - session id 缺失时用 `default_session()`。
- [ ] `cmd_add_wo`：文件重叠 → `caution`。
- [ ] `cmd_budget_grant`：只记录，不影响继续。

测试：

- [ ] 非法 transition 默认报错，`--force` 成功并写 strong；
- [ ] 无 claim 的 `cmd_claim` 成功；
- [ ] 预算耗尽仍可 claim；
- [ ] 未验证 accept 成功并写 `accept_override`；
- [ ] strict 模式恢复旧行为。

### 3.4 `sancai_requirements.py`

- [ ] `cmd_promote`：无 AC 允许 `proposed` + `needs_review` + `caution`。
- [ ] `cmd_promote`：TODO 状态不可 promote → 默认报错 + `--force`。
- [ ] `cmd_accept`：不要求 human round。
- [ ] `cmd_defer` / `cmd_reject`：reason 可选。
- [ ] `ledger_frozen()`：只写 `caution`，不阻断。
- [ ] `_active_run_selects()`：只写 `caution`。
- [ ] `baseline_problems()`：只作为 `caution` 输出。

测试：

- [ ] 无 AC promote 成功；
- [ ] active run 期间 accept REQ 成功并写 `req.frozen_ledger`；
- [ ] strict 模式恢复 AC 必填和冻结阻断。

### 3.5 `sancai_verdict.py`

- [ ] 无 token 写 verdict → `caution` + `attestation="none"`。
- [ ] token 无效 → `caution` + `attestation="invalid"`。
- [ ] context 相同 → `strong`，允许写入。
- [ ] pass 带 blocker → `strong`，允许写入。
- [ ] strict 模式恢复旧检查。

测试：

- [ ] 无 token 成功；
- [ ] context 相同成功并写 strong；
- [ ] strict 模式拒绝。

### 3.6 `sancai_escalate.py`

- [ ] `cmd_approve` / `cmd_reject`：card 可选。
- [ ] 无 card：`card_id=None`、`source="agent-confirmed"`。
- [ ] human round 只记录。

测试：

- [ ] 无 card approve 成功；
- [ ] strict 模式要求 card。

### 3.7 验证

```bash
python3 -m pytest plugins/sancai-loop-plugin/tests -q
python3 -m compileall -q plugins/sancai-loop-plugin/scripts
```

此时旧测试会大量失败；按“默认 advisory / strict 旧行为”成对改写，不要直接删除断言。

---

## 4. 阶段四：人类视图

### 4.1 修复 JSON 泄漏

- [ ] `sancai_card.py:598` 改为 `print(render(card))`。
- [ ] 检查所有脚本默认分支的 `print(json.dumps(...))`：

```bash
grep -R -n 'json.dumps' plugins/sancai-loop-plugin/scripts
```

对每个命中判断：

- 在 `--json` 分支内：保留；
- 在默认分支：改为 `sancai_view.render_terminal` 或表格输出。

### 4.2 接入视图

- [ ] `sancai_state.py status` 默认使用 `sancai_view.render_terminal("status", ...)`；`--json` 保留。
- [ ] `sancai_state.py brief` 继续写 HTML，并打印 `file://` 路径。
- [ ] `sancai_graph.py metrics/timeline` 增加 advisory 统计和图标。
- [ ] `sancai_requirements.py status/blueprint` 默认表格化；`--json` 保留。
- [ ] `sancai_escalate.py list` 默认表格化。
- [ ] 新增 `sancai_view.py show --kind advisory --run <run>`。

### 4.3 测试

- [ ] `test_view.py` 覆盖 `status/advisory/error/requirements`。
- [ ] 所有默认输出快照测试不含裸 JSON。
- [ ] `sancai_card.py verify` 快照测试。
- [ ] `sancai_state.py status` 快照测试。
- [ ] `sancai_graph.py metrics` 包含 advisory 计数。

### 4.4 验证

```bash
python3 -m pytest plugins/sancai-loop-plugin/tests -q
python3 -m compileall -q plugins/sancai-loop-plugin/scripts
```

---

## 5. 阶段五：文档、评测、发布

### 5.1 文档

- [ ] `plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`
  - 重写不变量 2、3、4、9、10；
  - 增加“默认 advisory / strict mode”；
  - 增加“人类默认看视图，不看 JSON”。
- [ ] `plugins/sancai-loop-plugin/commands/sancai.md`
  - 五个子命令去掉“必须 card/token”；
  - 增加“默认提醒、可 `--force`”。
- [ ] `plugins/sancai-loop-plugin/README.md`
  - 更新行为描述；
  - 增加 strict mode；
  - 增加可视化输出。
- [ ] `plugins/sancai-loop-plugin/references/capability-table.md`
  - 从 allow/deny 表改为风险分级表。
- [ ] `docs/sancai/book/`
  - 版本脚注统一更新；
  - 相关章节补一段“advisory harness”；
  - 检查 `appendix-e-archaeology.html` 的文档地层表，新增本设计文档。
- [ ] `docs/sancai/design/loop-design.md` 或 `docs/README.md` 增加本设计链接（如存在索引）。

### 5.2 评测

新增 `plugins/sancai-loop-plugin/evals/advisory/`：

- `README.md`：评测目标、运行方式。
- `rubric.md`：16 分制，覆盖：
  - 默认放行（4 分）
  - 级别正确（4 分）
  - 审计字段完整（4 分）
  - 人类输出无 JSON（2 分）
  - strict mode 可恢复（2 分）
- 场景：
  - `no-hard-block/`
  - `strong-irreversible/`
  - `strict-mode/`
  - `human-view/`
  - `accept-override/`

### 5.3 版本

- [ ] `plugins/sancai-loop-plugin/.claude-plugin/plugin.json` → `0.13.0-rc.1`
- [ ] `.claude-plugin/marketplace.json` 的 sancai 条目 → `0.13.0-rc.1`
- [ ] `plugins/sancai-loop-plugin/CHANGELOG.md` 新增 `[0.13.0-rc.1] - 2026-12-02`
- [ ] `docs/sancai/book/` 所有 `0.12.0-rc.3` 脚注更新；历史 review 文档保持原样。
- [ ] 顶层 marketplace 版本按目录内容决定是否从 `1.5.0` 升级。

### 5.4 最终验证

```bash
python3 -m pytest plugins/sancai-loop-plugin/tests -q
python3 -m compileall -q plugins/sancai-loop-plugin/scripts
claude plugin validate .
claude plugin validate ./plugins/sancai-loop-plugin
git diff --check
```

额外检查：

```bash
# 默认分支不应出现裸 JSON 输出
grep -R -n 'json.dumps' plugins/sancai-loop-plugin/scripts

# hook 默认路径不应出现 deny/ask/block
grep -R -n 'permissionDecision.*deny\|permissionDecision.*ask\|"decision".*block' plugins/sancai-loop-plugin/scripts/sancai_hook.py
```

人工验收：

- [ ] 模拟一次无 claim 写入，确认放行 + 终端提醒 + 审计记录。
- [ ] 模拟一次 `git push --force`，确认 `strong` 提醒但不阻断。
- [ ] 模拟一次未验证 accept，确认放行 + `accept_override` 审计。
- [ ] 设置 `SANCAI_STRICT=1`，确认旧阻断恢复。
- [ ] 打开生成的 HTML brief，确认无外部资源、无裸 JSON 主视图。

---

## 6. 文件矩阵

| 文件 | 阶段 | 动作 |
|---|---|---|
| `plugins/sancai-loop-plugin/scripts/sancai_advisory.py` | 1 | 新增 |
| `plugins/sancai-loop-plugin/scripts/sancai_view.py` | 1 | 新增 |
| `plugins/sancai-loop-plugin/tests/test_advisory.py` | 1 | 新增 |
| `plugins/sancai-loop-plugin/tests/test_view.py` | 1 | 新增 |
| `plugins/sancai-loop-plugin/scripts/sancai_hook.py` | 2 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_capability.py` | 2 | 改造 |
| `plugins/sancai-loop-plugin/tests/test_hook_advisory.py` | 2 | 新增 |
| `plugins/sancai-loop-plugin/tests/test_capability_advisory.py` | 2 | 新增 |
| `plugins/sancai-loop-plugin/scripts/sancai_cards.py` | 3 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_card.py` | 3/4 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_decide.py` | 3 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_state.py` | 3/4 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_requirements.py` | 3/4 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_verdict.py` | 3 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_escalate.py` | 3 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_graph.py` | 4 | 改造 |
| `plugins/sancai-loop-plugin/scripts/sancai_brief.py` | 4 | 复用/小改 |
| `plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md` | 5 | 改写 |
| `plugins/sancai-loop-plugin/commands/sancai.md` | 5 | 改写 |
| `plugins/sancai-loop-plugin/README.md` | 5 | 改写 |
| `plugins/sancai-loop-plugin/references/capability-table.md` | 5 | 改写 |
| `plugins/sancai-loop-plugin/CHANGELOG.md` | 5 | 新增版本 |
| `plugins/sancai-loop-plugin/.claude-plugin/plugin.json` | 5 | 版本 |
| `.claude-plugin/marketplace.json` | 5 | 版本/描述 |
| `docs/sancai/book/` | 5 | 版本脚注 + 章节 |
| `docs/sancai/design/advisory-harness.md` | 0 | 已完成 |
| `docs/sancai/design/advisory-harness-plan.md` | 0 | 已完成 |

---

## 7. 风险与回滚

| 风险 | 缓解 |
|---|---|
| 旧测试大量失败 | 按“默认 allow / strict deny”成对改写；不删除断言 |
| 放行后 Agent 误删文件 | `strong` 提醒 + 审计；建议在 README 中建议高风险仓库开启 strict |
| 审计文件膨胀 | `command` 截断；只写元数据；`sancai_graph.py` 分页 |
| HTML 泄露敏感信息 | 只渲染状态/计数；不嵌入完整文件内容；`command` 脱敏 |
| 用户忘记 strict mode | README、CHANGELOG、`/sancai status` 显示当前模式 |
| 版本脚注遗漏 | 用 `grep -R "0.12.0-rc.3" docs/sancai/book` 做最终检查 |

回滚：

- 行为回滚：`SANCAI_STRICT=1`。
- 代码回滚：revert 版本提交；数据结构未变。
- 审计保留：advisory 事件不影响旧读取方。

---

## 8. 完成定义

- [ ] 设计文档和本计划已合入。
- [ ] 默认模式下 hook 无 deny/ask/block。
- [ ] 所有旧阻断路径有对应的 advisory 测试。
- [ ] `SANCAI_STRICT=1` 回归通过。
- [ ] 默认人类输出无裸 JSON。
- [ ] 审计事件可统计、可回放。
- [ ] 文档、CHANGELOG、版本、book 脚注一致。
- [ ] 完整 `pytest`、`compileall`、插件校验、`git diff --check` 通过。
