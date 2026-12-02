# Sancai Advisory Harness 设计

> 状态：Implemented（0.13.0-rc.1）  
> 日期：2026-12-02  
> 目标版本：`0.13.0-rc.1`  
> 影响面：`sancai_hook.py`、`sancai_capability.py`、`sancai_state.py`、`sancai_requirements.py`、`sancai_verdict.py`、`sancai_escalate.py`、`sancai_cards.py`、`sancai_decide.py`、`sancai_card.py`、`sancai_brief.py`、`sancai_graph.py`  
> 一句话：把 Sancai 从“默认阻断的警察”改成“默认放行、分级提醒、全程留痕的副驾驶”。

---

## 0. 结论

这份设计把 Sancai 的默认行为从 **enforcement（强制执行）** 改为 **advisory（提醒优先）**：

1. **Hook 不再输出 `permissionDecision: "deny"`、`"ask"` 或 `{"decision":"block"}`。** 所有策略判断统一放行，附带人类可读提醒，并写入审计。
2. **人工确认从“硬门”降为“建议”。** Card、card code、dwell、human round、verifier token、requirements 的 promote/accept 都不再是必经关卡。Agent 在对话中确认后即可执行，审计记录来源。
3. **真正的不可逆操作仍然会被强烈提醒。** 删除、force-push、部署、支付、权限变更、直接改 harness 证据或状态，都会产生 `strong` 级提醒和审计事件，但不会阻止 Agent。
4. **人类默认看到图文上下文，而不是 JSON。** 终端使用 Unicode 卡片、流程图和表格；需要完整上下文时生成 HTML brief。`--json` 只给机器和测试使用。
5. **数据错误和策略偏离分开。** 读不懂的 JSON、路径逃逸、必填字段缺失仍然会报错，但错误本身也是可视化说明，并给出 `--force` / `--repair` 路径，不要求人类 token。
6. **保留 `SANCAI_STRICT=1` 逃生口。** 需要旧行为的团队可以显式开启严格模式；默认不再是严格模式。

最终，Sancai 的保证从“机制上不可能绕过”变成“默认提醒 + 可回放审计 + 显式覆盖记录”。独立验证和人类验收仍然是推荐流程，但不再是机制强制。

---

## 1. 背景

### 1.1 用户反馈

用户对当前版本的直接反馈：

> “我感觉这个版本的 sancai 还是有问题，太多过不去的坎了，需要人手动执行的太多了。很多地方很容易因为 hook 卡住。我希望 harness 给 Agent 的作用是提醒优先，而不是卡住人或卡住 Agent。”  
> —— m00575

> “都不要做成硬阻断，都是以提醒为主，交由 Agent 自我根据实际情况判断。”  
> —— m00643

> “还有就是与人交互的时候不要直接打印 json，以图文可视化输出上下文信息供人确认。”  
> —— m00647

这三句话决定了本设计的方向：**减少阻断、减少人工步骤、提高人类可读性**。

### 1.2 当前硬阻断清单

| 层 | 位置 | 现行为 | 为什么卡 |
|---|---|---|---|
| Hook | `sancai_hook.py:433-435` | payload 解析失败 → `deny(...; failing closed)` | 一次格式问题就让整个会话停住 |
| Hook | `sancai_hook.py:447-452` | Agent 调用人工决策命令 → deny | Agent 无法在对话确认后自行记录 |
| Hook | `sancai_hook.py:462-480` | `run.json` 缺失/不可读 → deny/block | 状态文件损坏时无法继续工作 |
| Hook | `sancai_hook.py:492-512` | paused run 下写文件、Task、MCP 全部 deny | 暂停变成全面停机 |
| Hook | `sancai_hook.py:514-533` | 子代理角色不在当前状态白名单 → deny | 临时换角色也被卡 |
| Hook | `sancai_hook.py:535-556` | `integrating` 状态几乎全部 deny | 集成阶段无法做普通修复 |
| Hook | `sancai_hook.py:571-583` | 没有 claim 时写代码 → deny | 探索性修改被当成违规 |
| Hook | `sancai_hook.py:587-600` | Bash/MCP 能力检查失败 → deny | 未知命令一律失败关闭 |
| Hook | `sancai_hook.py:696-754` | Stop 时 run 未收口 → `{"decision":"block"}` | Agent 无法正常结束回合 |
| Hook | `sancai_hook.py:661-672` | 子代理无 verdict → block | 验证者用叙述解释也被卡 |
| Capability | `sancai_capability.py:141` | shell 元字符 → deny | 管道、重定向、命令组合全部不可用 |
| Capability | `sancai_capability.py:262-264` | `git push/merge/rebase/reset`、`rm/mv/cp/mkdir/touch/ln`、`npm install`、`uv sync` 需要 token | 常规工程操作被 token 化 |
| Capability | `sancai_capability.py:485` | 未列出的工具 → `tool not in capability table ... (fail closed)` | 新工具、新 MCP 一律不可用 |
| Capability | `sancai_capability.py:537-544` | 写文件必须 active claim 且路径在 `owned_files` | 任何越界写入都停 |
| Human gate | `sancai_state.py:396-456` | `sign` 需要 card、card code、human round | 意图确认仪式过重 |
| Human gate | `sancai_state.py:961-1170` | `accept` 需要 session id、card、多项检查 | 收口步骤多且容易失败 |
| Human gate | `sancai_requirements.py:429-467` | `promote` 需要至少一条 AC | 早期需求无法先记录后补 AC |
| Human gate | `sancai_verdict.py:195-245` | 写 verdict 需要 verifier token | 验证者被 token 卡住 |
| Human gate | `sancai_cards.py:25` | Card dwell T2=3s、T3=10s、T4=60s | 人类必须等待，Agent 必须等待人类 |
| Human gate | `sancai_decide.py:120-144` | `sign/approve/reject/accept` 必须带 card id + code | 所有决策都被 card 绑定 |

这些机制在“高保证模式”下有价值，但作为默认体验过重。本设计保留它们作为 **strict mode**，默认改为 advisory。

---

## 2. 目标与非目标

### 2.1 目标

1. **默认不阻断。** Hook 和脚本在策略层面永远放行；Agent 可以根据上下文自行判断。
2. **提醒可操作。** 每条提醒说明：发生了什么、为什么值得注意、建议下一步、如何查看完整上下文。
3. **人类可读。** 默认输出是终端卡片/流程图/表格；完整上下文用 HTML；不直接打印 JSON。
4. **全程留痕。** 每个放行、覆盖、跳过都写入 `audit/events.jsonl`，可被 `sancai_graph.py` 和时间线读取。
5. **保留高保证模式。** `SANCAI_STRICT=1` 恢复旧的 deny/ask/block、card、token、TTY 行为。
6. **不破坏已有数据。** 现有 `.sancai` 目录、run、ledger、card、event 仍可读；新字段向后兼容。

### 2.2 非目标

1. 不删除状态机、evidence、verdict、gate、closeout 这些结构；它们仍然是 Sancai 的核心资产。
2. 不把 Sancai 变成“只有提示词、没有状态”的工具。
3. 不引入 daemon、数据库、外部服务或新的运行时依赖。
4. 不自动替 Agent 做业务判断；提醒只提供上下文和建议。
5. 不把 strict mode 做成默认，也不在普通流程里偷偷启用。

---

## 3. 设计原则

### A1. Advisory by default

策略判断的默认结果是 `allow`。只有“数据无法解析，继续执行会写坏状态”才进入错误路径；错误路径也给出可视化修复建议，而不是静默失败。

### A2. Audit is truth

提醒不是口头承诺。每次 `would_have_blocked` 的判断都要写入审计，包含 `policy_id`、级别、工具、路径、原因、会话和哈希。人类事后可以回答“当时为什么放行”。

### A3. Human sees context, not JSON

人类默认看到的是：

- 一张终端卡片；
- 一个流程图；
- 一张对比表；
- 一个 HTML brief。

`--json` 是机器接口，不是人类界面。任何默认命令输出都不应出现裸 `{` / `[` 的 JSON 块。

### A4. Agent judgment must be explicit

Agent 可以覆盖策略，但覆盖必须显式：

- 命令行使用 `--force`；
- 审计记录 `override: true`、`reason`、`level`；
- 如果是高风险操作，提醒会升级为 `strong`。

“悄悄绕过”不是设计目标；“明确判断并留下记录”才是。

### A5. Data errors are not policy gates

区分两类问题：

| 类型 | 例子 | 处理 |
|---|---|---|
| 数据错误 | JSON 解析失败、路径逃逸、必填字段缺失、状态文件损坏 | 可视化错误 + `--repair` / `--force`；不要求人类 token |
| 策略偏离 | 写不在 `owned_files` 的文件、无 claim 写代码、跳过验证、force-push | 放行 + 分级提醒 + 审计 |

数据错误仍然可能阻止写入，因为继续写会制造更坏的数据；但它不是“人类审批门”，而是“修复入口”。

### A6. No new ceremony

不引入签名、密钥、额外服务、额外配置文件。人类确认仍然通过对话和 Claude Code 原生 UI 完成；card 和 HTML 只是可选的可视化辅助。

### A7. Strict mode is opt-in

`SANCAI_STRICT=1` 恢复旧行为。严格模式只影响策略判断，不改变数据格式；同一个 `.sancai` 目录可以在两种模式之间切换。

---

## 4. 决策模型

### 4.1 总流程

```text
        tool call
           │
           ▼
   ┌───────────────┐
   │  classifier   │  policy_id + level + would_have_blocked
   └───────┬───────┘
           │
           ├──────────────▶ audit/events.jsonl
           │
           ▼
   ┌───────────────┐
   │ allow + text  │  systemMessage + additionalContext
   └───────┬───────┘
           │
           ▼
   Agent / human sees a short, readable reminder
```

### 4.2 决策表

| 情况 | 默认结果 | 输出 | 审计 |
|---|---|---|---|
| 普通工具、普通命令 | allow | 无提醒或 `info` | 可选 |
| 未列出的工具 / 未知 MCP | allow | `info` 提醒 | `would_have_blocked: true` |
| shell 元字符、管道、重定向 | allow | `caution` 提醒 | `would_have_blocked: true` |
| 写不在 `owned_files` 的文件 | allow | `caution` 提醒 | `would_have_blocked: true` |
| 无 claim 写代码 | allow | `caution` 提醒 | `would_have_blocked: true` |
| paused / integrating 状态下的普通操作 | allow | `caution` 提醒 | `would_have_blocked: true` |
| 删除、force-push、部署、支付、权限变更 | allow | `strong` 提醒 | `would_have_blocked: true` |
| 直接写 harness 证据/状态 | allow | `strong` 提醒 | `would_have_blocked: true` |
| 未验证就 accept | allow | `strong` 提醒 | `would_have_blocked: true` |
| 数据无法解析 | 错误路径 | 可视化错误 + `--repair` / `--force` | `error` 事件 |
| 显式 `--force` | allow | `strong` 提醒 | `override: true` |
| `SANCAI_STRICT=1` | 旧行为 | deny/ask/block | 旧事件 |

### 4.3 Hook 输出契约

PreToolUse 默认输出：

```json
{
  "systemMessage": "Sancai · 注意：这次写入不在 WO-003 的 owned_files 内；已放行，已记录审计。",
  "hookSpecificOutput": {
    "hookEventName": "PreToolUse",
    "permissionDecision": "allow",
    "permissionDecisionReason": "advisory: write outside owned_files",
    "additionalContext": "Sancai advisory (caution): write outside owned_files. If this is intentional, continue; consider updating the Work Order scope or recording why. See .sancai/runs/<run>/audit/events.jsonl."
  }
}
```

约束：

- `permissionDecision` 永远是 `"allow"`（strict mode 除外）。
- `systemMessage` 是一句人类可读的话，不含 JSON。
- `additionalContext` 是给 Agent 的简短建议，不含 JSON。
- 审计事件单独写文件，不通过 hook 输出。

Stop / SubagentStop 默认输出：

```json
{
  "systemMessage": "Sancai · 这个 run 还没有收口；可以继续，也可以先 /sancai status 看下一步。"
}
```

不再返回 `{"decision":"block"}`，也不再在 SubagentStop 里自动改 Work Order 状态。

### 4.4 脚本输出契约

脚本命令分两种模式：

- 默认：人类可读的终端视图；
- `--json`：机器可读的 JSON。

默认模式不允许直接 `print(json.dumps(...))`。如果某个命令暂时没有专用视图，至少输出“字段名 + 值”的表格，而不是裸 JSON。

错误输出统一为：

```text
┌─ Sancai · 无法继续 ─────────────────────────────────────────────┐
│ 问题：run.json 无法解析                                          │
│ 位置：.sancai/runs/20261202-1015/L2-harness/run.json            │
│ 原因：第 42 行缺少逗号                                           │
│ 下一步：运行 sancai_state.py repair --run 20261202-1015         │
│ 或：   确认要覆盖时使用 --force（会记录 strong 审计）             │
└─────────────────────────────────────────────────────────────────┘
```

---

## 5. 提醒分级

### 5.1 级别定义

| 级别 | 含义 | 默认展示 | 典型场景 |
|---|---|---|---|
| `info` | 常规偏离，不影响安全 | 一行提示 | 未列出的工具、未知 MCP、子代理角色不匹配、Stop 时未收口 |
| `caution` | 范围或状态风险 | 卡片/多行提示 | 写越界、无 claim、paused、integrating、ledger 冻结、预算耗尽 |
| `strong` | 高后果或不可逆 | 醒目卡片 + 建议确认 | 删除、force-push、部署、支付、权限变更、直接改证据、未验证 accept |
| `error` | 数据无法安全处理 | 错误卡片 + 修复路径 | JSON 损坏、路径逃逸、必填字段缺失 |

### 5.2 具体映射

| `policy_id` | 级别 | `would_have_blocked` | 说明 |
|---|---|---|---|
| `hook.malformed_payload` | `strong` | true | 旧行为是 deny；现在放行并提示“hook 无法解析，建议检查” |
| `hook.missing_run` | `strong` | false | 没有 run 时不阻止；提示“当前不在 Sancai run 内” |
| `hook.human_command` | `info` | true | Agent 调用人工决策命令时提醒先和人类确认 |
| `hook.paused` | `caution` | true | paused 只作为状态提醒，不再全面停机 |
| `hook.subagent_role` | `info` | true | 角色不匹配提醒，不阻止 |
| `hook.integrating` | `caution` | true | 集成阶段允许普通修复，提醒先看 integration gate |
| `hook.no_claim_write` | `caution` | true | 无 claim 写代码提醒，不阻止 |
| `cap.unknown_tool` | `info` | true | 未列出工具放行 |
| `cap.shell_meta` | `caution` | true | shell 元字符放行；高风险组合升级为 `strong` |
| `cap.outside_repo_read` | `caution` | false | 读仓库外文件提醒隐私/范围风险 |
| `cap.outside_repo_write` | `strong` | true | 写仓库外文件强提醒 |
| `cap.irreversible` | `strong` | true | 删除、force-push、部署、支付、权限变更 |
| `cap.token_missing` | `strong` | true | 旧 token 检查；现在只记录“未使用 token” |
| `state.transition` | `strong` | true | 非法状态转换默认强提醒；strict 拒绝，`--force` 可覆盖并记录 |
| `intent.alignment` | `caution` | true | H1 未记录对齐时提醒；strict 拒绝 |
| `wo_transition.direct_verified` | `strong` | true | 直接 `--to verified` 提醒应走 `sancai_gate.py --apply` |
| `state.accept_unverified` | `strong` | true | 未验证 accept；放行但强提醒 |
| `req.frozen_ledger` | `caution` | true | active run 期间改 ledger 提醒基线漂移 |
| `req.missing_ac` | `caution` | true | REQ 没有 AC 时允许 `proposed`，提醒后续补 |
| `verdict.token_missing` | `caution` | true | 无 verifier token 写 verdict；放行并记录 |
| `verdict.context_overlap` | `strong` | true | 验证者上下文与执行者相同；放行但强提醒 |
| `card.dwell` | `info` | true | 旧 dwell 检查；advisory 模式不等待 |
| `card.code_missing` | `info` | true | 没带 card code；放行并记录 |
| `force.override` | `strong` | false | 显式 `--force` 的覆盖记录 |

### 5.3 提醒文案规则

- 一句话说清楚“发生了什么”。
- 第二句说“为什么值得注意”。
- 第三句说“建议下一步”，但不要命令 Agent。
- 不重复整个策略表；详细内容放 HTML brief 或 `--json`。
- 人类消息不使用“禁止”“必须”“不允许”这类硬门措辞，除非是 strict mode。

示例：

```text
Sancai · 注意：WO-003 的 owned_files 不包含 src/auth/session.py。
已放行。若这是有意扩大范围，建议更新 Work Order 或在审计里写明原因。
```

---

## 6. 审计事件

### 6.1 位置

沿用现有事件文件：

```text
.sancai/runs/<run>/audit/events.jsonl
```

每条 advisory 是一个 `event: "advisory"` 的记录。现有 `events.jsonl` 的读取方（`sancai_graph.py`、timeline、status）继续工作。

### 6.2 字段

```json
{
  "ts": "2026-12-02T12:34:56Z",
  "event": "advisory",
  "run": "20261202-1015",
  "session_id": "abc123",
  "actor": "harness",
  "level": "caution",
  "policy_id": "cap.write_outside_owned",
  "tool": "Write",
  "path": "src/auth/session.py",
  "command": null,
  "reason": "path is not in the active Work Order owned_files",
  "would_have_blocked": true,
  "override": false,
  "meta": {
    "claim": "WO-003",
    "owned_files": ["src/auth/login.py"]
  }
}
```

字段说明：

| 字段 | 必填 | 说明 |
|---|---|---|
| `ts` | 是 | UTC 时间 |
| `event` | 是 | 固定 `advisory` |
| `run` | 否 | 当前 run；没有 run 时为 `null` |
| `session_id` | 否 | Claude Code 会话 |
| `actor` | 是 | `harness` / `agent` / `human` |
| `level` | 是 | `info` / `caution` / `strong` / `error` |
| `policy_id` | 是 | 稳定标识，便于统计 |
| `tool` | 否 | 工具名 |
| `path` | 否 | 涉及路径 |
| `command` | 否 | Bash 命令摘要（截断，避免泄露敏感值） |
| `reason` | 是 | 人类可读原因 |
| `would_have_blocked` | 是 | 旧策略是否会阻断 |
| `override` | 是 | 是否由 `--force` 触发 |
| `meta` | 否 | 小型上下文字段；不放大段文本 |

### 6.3 统计

`sancai_graph.py metrics` 增加：

- `advisories.total`
- `advisories.info`
- `advisories.caution`
- `advisories.strong`
- `advisories.would_have_blocked`
- `advisories.overrides`

`sancai_state.py status` 增加一行：

```text
提醒：3 条（caution 2 / strong 1，旧策略本会阻断 2 条）
```

`sancai_graph.py timeline` 把 advisory 作为普通事件展示，不改变现有时间线结构。

### 6.4 隐私

- `command` 只保留前 200 字符，并对疑似 token、密码、URL query 做脱敏。
- 不记录完整文件内容。
- 不把 `events.jsonl` 直接打印给人类；需要时通过 `sancai_view.py advisory --run ...` 或 HTML brief 查看。

---

## 7. 人类输出契约

### 7.1 两个通道

| 通道 | 默认对象 | 内容 | 禁止 |
|---|---|---|---|
| 终端 | 人类 + Agent | 卡片、流程图、表格、短句 | 裸 JSON、长 payload |
| HTML brief | 人类 | 完整上下文、可折叠细节 | 需要外部网络资源 |
| `--json` | 机器/测试 | 完整 schema | 作为默认输出 |
| `audit/events.jsonl` | 审计 | 结构化事件 | 直接打印 |

### 7.2 终端语法

统一使用：

- Unicode 框线：`┌ ─ │ └ ├ ┤ ┬ ┴ ┼`
- 流程箭头：`──▶`
- 状态图标：`● 正常`、`○ 待办`、`▲ 注意`、`✕ 错误`
- 分区标题：`发生了什么` / `为什么需要你` / `影响` / `证据` / `选项`

示例：

```text
┌─ Sancai · H3 收口 ─────────────────────────────────────────────┐
│ 运行：20261202-1015        状态：reviewing → accepted           │
│ 层级：L3 人类 ──▶ L2 Harness ──▶ L1 Code                       │
├────────────────────────────────────────────────────────────────┤
│ 发生了什么                                                     │
│   REQ-001、REQ-002 都有已验证的 Work Order；closeout 计划已生成。│
│                                                                │
│ 为什么需要你                                                   │
│   确认是否接受这次运行的结果，并允许账本写入。                   │
│                                                                │
│ 证据                                                           │
│   ● 2 个 Work Order 已验证      ● 1 个 G0-R 集成检查通过        │
│   ▲ 1 条 minor finding 未处理   ○ 0 个 open escalation          │
│                                                                │
│ 选项                                                           │
│   [接受] /sancai accept ...                                    │
│   [先看] sancai_view.py show --kind accept --run 20261202-1015 │
│   [继续修] /sancai status                                      │
└────────────────────────────────────────────────────────────────┘
```

宽度小于 72 列时退化为纯文本分节，不画框。

### 7.3 HTML brief

复用并扩展 `sancai_brief.py`：

- 现有 `render_html` 继续负责 intent；
- 新增通用 `write_html(kind, data, path)`，支持 `intent | card | status | requirements | escalation | migration | advisory | error`；
- 输出文件默认在 run 内：`L3-intent/intent.html`、`L2-harness/brief.html`、`audit/advisory.html`；
- 不自动打开浏览器，只打印 `file://` 路径；
- 所有 CSS 内联，不引用 CDN。

### 7.4 `sancai_view.py`

新增共享渲染器：

```text
python3 sancai_view.py show --kind status --run <run> [--json]
python3 sancai_view.py show --kind advisory --run <run> [--limit 20]
python3 sancai_view.py show --kind requirements [--json]
python3 sancai_view.py html --kind status --run <run> --out <path>
```

API：

```python
def render_terminal(kind: str, data: dict, width: int = 88) -> str: ...
def render_html(kind: str, data: dict) -> str: ...
def write_html(kind: str, data: dict, path: Path) -> Path: ...
```

`kind` 的职责：

| kind | 数据来源 | 用途 |
|---|---|---|
| `intent` | `sancai_brief.py` | 意图图 |
| `card` | `sancai_card.py` | 决策卡 |
| `status` | `sancai_graph.py` / `sancai_state.py` | 运行状态 |
| `requirements` | `sancai_requirements.py` | REQ/TODO 账本 |
| `escalation` | `sancai_escalate.py` | 升级请求 |
| `migration` | `sancai-handoff` 技能 | 迁移报告 |
| `advisory` | `audit/events.jsonl` | 提醒列表 |
| `error` | 脚本错误 | 修复说明 |

第一版不追求重写所有渲染器：`intent` 委托 `sancai_brief.render` / `render_html`，`card` 委托 `sancai_card.render`，其余用共享 helper 生成简洁视图。后续可以逐步统一。

### 7.5 已知泄漏修复

- `plugins/sancai-loop-plugin/scripts/sancai_card.py:598`：`cmd_verify` 在非 `--json` 模式打印 `json.dumps(card.get("payload"))`。改为 `print(render(card))`。
- `sancai_state.py` 的 `cmd_status` 默认输出已经是文本，但字段较多；迁移到 `sancai_view.py` 的 `status` 视图，保留 `--json`。
- 任何新命令的 help 文本明确写“默认人类视图；`--json` 机器视图”。

---

## 8. 组件改造

### 8.1 `sancai_hook.py`

目标：删除默认 deny/ask/block，改为统一 advisory。

新增：

```python
def advisory(level, policy_id, message, context=None, **meta):
    # 写 audit/events.jsonl
    # 返回 allow + systemMessage + additionalContext
```

改造：

- `deny()` / `ask()` / `block()` 保留，但只在 `SANCAI_STRICT=1` 时调用；默认路径不调用。
- `main()`：
  - payload 解析失败 → `advisory("strong", "hook.malformed_payload", ...)`，不再 deny。
  - 人工决策命令 → `advisory("info", "hook.human_command", ...)`，不再 deny。
  - `run.json` 缺失/不可读 → `advisory("strong", "hook.missing_run", ...)`，不再 deny/block。
  - paused → `advisory("caution", "hook.paused", ...)`，然后继续正常分类。
  - 子代理角色不匹配 → `advisory("info", "hook.subagent_role", ...)`。
  - `integrating` → `advisory("caution", "hook.integrating", ...)`，允许普通工具。
  - 无 claim 写代码 → `advisory("caution", "hook.no_claim_write", ...)`。
  - Bash/MCP 分类 → `advisory(level, policy_id, ...)`。
- `--subagent-stop`：
  - 无 verdict：只写 advisory，不修改 WO，不清 claim。
  - 无 transcript：只写 advisory，不再 block。
  - 有 transcript：仍可写 attestation；这是证据增强，不是门。
- `--stop`：
  - 未收口：只写 `systemMessage`，不 block，不自动 pause。
  - session id 缺失/不匹配：只提醒，不 block。
- `--post-tool`：保留审计，但只记录 advisory 或普通事件。

严格模式：

- `SANCAI_STRICT=1` 时，旧 `deny/ask/block` 路径原样执行。
- 严格模式仍然写 advisory 事件，标记 `strict: true`。

### 8.2 `sancai_capability.py`

目标：从“能力门”改为“风险分类器”。

新增：

```python
def classify(tool, args, root, run=None) -> dict:
    return {
        "allowed": True,
        "level": "info|caution|strong",
        "policy_id": "...",
        "reason": "...",
        "would_have_blocked": bool,
        "meta": {...},
    }
```

改造：

- `check()` 保留兼容签名，但内部调用 `classify()`，永远返回 `(True, reason)`。
- `unknown tool` → `info`，`would_have_blocked: true`，不再 fail closed。
- `SHELL_META` → `caution`；如果命令同时包含写/删除/网络高风险，升级 `strong`。
- 仓库外读 → `caution`；仓库外写 → `strong`。
- `_git_policy`：
  - `push/merge/rebase/reset/clean/restore/rm/mv` → `strong`，不再要求 token。
  - `add/commit` 不在 claim/owned_files 内 → `caution`。
  - 非 sancai 的 `switch/checkout` → `caution`。
- `_bash_policy`：
  - 人工决策命令 → `info`。
  - 直接 harness 脚本 → `info`（提醒优先用封装命令）。
  - 未列出的二进制 → `info`。
  - `npm install`、`uv sync` 等 → `caution`。
- 写文件：
  - 无 active claim → `caution`。
  - 路径不在 `owned_files` → `caution`。
  - 路径逃逸仓库 → 数据错误（由路径校验报错，`--force` 可覆盖）。
- `mint()`：
  - 保留，但 token 变为可选审计工件。
  - 非交互调用不再拒绝；如果使用 token，记录 `token_id`。

严格模式：

- `SANCAI_STRICT=1` 时恢复旧的 `False` 返回和 token 要求。

### 8.3 `sancai_cards.py` / `sancai_card.py`

目标：card 从“必须消费的门票”变成“可选的可视化确认”。

改造：

- `DWELL_SECONDS` 默认全部为 0；严格模式保留旧值。
- `consume_card()`：
  - 默认只校验 card 存在和哈希完整；不强制 dwell、不强制未使用。
  - 如果 card 不存在，返回 `(True, "card omitted; advisory mode")`，由调用方记录。
  - 严格模式保留旧行为。
- `make_card()` 仍然可用；card 作为审计/展示工件。
- `sancai_card.py`：
  - `cmd_verify` 非 `--json` 模式改为 `print(render(card))`。
  - 新增 `--html` 输出 card 的 HTML 视图（可选）。
- Card code 仍然生成，但不再作为必需参数。

### 8.4 `sancai_decide.py`

目标：保留原生提示作为可选路径，不再是唯一决策入口。

改造：

- `sign/approve/reject/accept` 的 `--card-id` / `--card-code` 改为可选。
- 没有 card 时，记录 `source="agent-confirmed"`、`card_id=""`、`level="info"`。
- 有 card 时，仍校验 card（哈希、code）；校验失败只警告，不阻断。
- `record-intent` 仍是主要意图记录路径。
- `requirements-promote|accept|defer|reject` 不再要求 human round。
- `verifier-prepare` 返回 token，但 token 可选；没有 token 也能写 verdict。
- `mint` 保留；非交互不再拒绝。

严格模式：

- `SANCAI_STRICT=1` 时恢复 card id/code、human round、TTY 检查。

### 8.5 `sancai_state.py`

目标：策略检查降级为提醒；数据完整性检查保留。

通用：

- 新增 `--force` 到 `sign`、`record-intent`、`accept`、`transition`、`claim`、`wo-transition`、`budget-grant`。
- 新增 `--repair` 到 `status`、`transition`、`accept`，用于修复损坏状态。
- 策略性 `sys.exit(...)` 改为：
  - 默认：打印可视化错误 + 提示 `--force` / `--repair`，退出码 2；
  - `--force`：继续执行，写 `force.override` strong advisory；
  - `SANCAI_STRICT=1`：旧行为。
- 数据性错误（JSON 无法解析、路径逃逸、必填字段缺失）不因 `--force` 静默跳过；`--force` 只跳过策略检查。

具体：

- `cmd_sign`：
  - card/card code 可选；
  - `human_round` 只记录，不因预算耗尽阻断；
  - `SANCAI_REQUIRE_TTY_SIGN=1` 才要求 TTY。
- `cmd_record_intent`：保持主路径；增加 `--force` 用于覆盖 baseline 警告。
- `cmd_transition`：
  - 非法转换：默认报错 + `--force`；`--force` 后写 strong advisory。
  - 进入 executing 的 dirty tree/baseline 检查 → `caution`，不阻断。
  - 进入 reviewing 的 gate/evidence 检查 → `caution`，不阻断。
- `cmd_claim`：
  - 预算耗尽 → `caution`，继续 claim；
  - 已有 claim → `caution`，允许 `--force` 覆盖。
- `cmd_accept`：
  - 缺少 verified WO、open escalation、gate 未 verified、blocking findings、evidence 哈希不匹配、baseline drift、closeout card 缺失 → 全部转为 `caution` / `strong` 提醒；
  - 默认继续收口；如果 closeout 数据不足以生成计划，进入 `--repair` 错误路径；
  - `--force` 记录 `accept_override`，包含所有 warning 列表；
  - session id 缺失时自动使用 `default_session()`，并记录 `session_source="default"`。
- `cmd_budget_grant`：保留，但只是审计记录；不再影响能否继续。
- `cmd_add_wo`：文件重叠 → `caution`，允许 `--force`。

### 8.6 `sancai_requirements.py`

目标：账本操作不再由 hook/人工 round 强制。

改造：

- `cmd_promote`：
  - 没有 AC → 允许创建 `proposed`，`notes` 标记 `needs_review`，写 `caution`。
  - TODO 状态不可 promote → 默认报错 + `--force`；`--force` 后继续并记录。
- `cmd_accept`：不再要求 human round；直接接受 `proposed`，记录 `actor="agent"`、`source`。
- `cmd_defer` / `cmd_reject`：reason 可选；缺省写 `"advisory mode: no reason supplied"`。
- `ledger_frozen()`：保留“冻结”语义，但只写 `caution`，不阻止；`--force` 可跳过。
- `_active_run_selects()`：active run 期间改 ledger → `caution`，提示 baseline drift；不阻止。
- `baseline_problems()`：作为 `caution` 输出，不直接 `sys.exit`。

严格模式：

- 恢复 AC 必填、human round、冻结阻断。

### 8.7 `sancai_verdict.py`

改造：

- `cmd_prepare` 仍可生成 token，但不再是必需。
- `cmd_write`：
  - 无 token → `caution`，写 `attestation="none"`；
  - token 无效 → `caution`，写 `attestation="invalid"`；
  - verifier context 与 executor/claim context 相同 → `strong`，但允许写入；
  - pass verdict 带 blocker/critical findings → `strong`，允许写入，gate 仍可看到 findings。
- 严格模式：恢复 token 必需、context 不同、pass 不能带 blocker。

### 8.8 `sancai_escalate.py`

改造：

- `cmd_approve` / `cmd_reject`：card 可选；没有 card 时记录 `card_id=""`、`source="agent-confirmed"`。
- human round 不再阻断；只记录。
- `consume_bound_card` 在 card 缺失时返回 `True` + 提示。

### 8.9 `sancai_graph.py`

改造：

- `metrics` 增加 advisory 统计。
- `timeline` 展示 advisory 事件，使用 `▲` / `●` / `✕` 图标。
- `status` 增加提醒计数行。
- `--json` 保持完整字段。

### 8.10 `sancai_brief.py` / `sancai_view.py`

改造：

- `sancai_brief.py` 的 `render_html` 抽出可复用 CSS/组件；
- 新增 `sancai_view.py` 作为统一入口；
- `sancai_state.py brief` 继续写 `L3-intent/intent.html`；
- 新增 `sancai_view.py html --kind status|requirements|advisory|error`。

### 8.11 文档

- `plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`：重写不变量 2、3、4、9、10，改为 advisory 语言；说明 strict mode。
- `plugins/sancai-loop-plugin/commands/sancai.md`：五个子命令的说明去掉“必须 card/token”；增加“默认提醒、可 --force”。
- `plugins/sancai-loop-plugin/README.md`：更新行为描述、strict mode、可视化输出。
- `plugins/sancai-loop-plugin/references/capability-table.md`：从 allow/deny 表改为风险分级表。
- `plugins/sancai-loop-plugin/CHANGELOG.md`：新增 `0.13.0-rc.1`。
- `docs/sancai/book/`：版本脚注统一更新；相关章节补一段“advisory harness”。

---

## 9. 信任模型后果

这次改动会改变 Sancai 的保证强度，必须说清楚：

| 旧保证 | 新保证 |
|---|---|
| 未列出的工具不可能执行 | 未列出的工具会执行，但留下 `info` 审计 |
| 没有 claim 不能写代码 | 可以写，但留下 `caution` 审计 |
| 不可逆操作必须人类 token | 可以执行，但留下 `strong` 审计；建议先确认 |
| 未验证不能 accept | 可以 accept，但留下 `strong` 审计 |
| 验证者必须独立 | 默认提醒；严格模式才强制 |
| 人类必须看 card 才能决策 | 人类可以只看对话；card 是可选上下文 |

Sancai 的价值从“机制上防止绕过”转为：

1. **默认提醒**：让 Agent 在偏离时看到上下文；
2. **可回放审计**：让人类事后知道发生了什么；
3. **显式覆盖**：让“ intentional override” 和“ accidental bypass” 可区分；
4. **可选严格模式**：高风险团队仍然可以回到旧行为。

这不是“降低质量”，而是把质量控制从“门禁”改成“可见性 + 责任”。如果团队需要强保证，开启 `SANCAI_STRICT=1`。

---

## 10. 兼容与发布

### 10.1 数据兼容

- 现有 `.sancai` 目录不需要迁移。
- `events.jsonl` 追加 `advisory` 事件；旧读取方忽略未知 `event` 或按普通事件处理。
- 旧 card 仍可读；advisory 模式不再强制消费。
- 旧 `run.json` 字段不变；新增 `advisories` 计数可选。

### 10.2 行为兼容

- 默认行为变化是 breaking change：以前会被拒绝的操作现在会放行。
- `SANCAI_STRICT=1` 是迁移路径。
- 建议在 README 和 CHANGELOG 中明确“默认 advisory，strict 可选”。

### 10.3 版本

- 目标版本：`0.13.0-rc.1`。
- 同步更新：
  - `plugins/sancai-loop-plugin/.claude-plugin/plugin.json`
  - `.claude-plugin/marketplace.json` 的 sancai 条目
  - `plugins/sancai-loop-plugin/CHANGELOG.md`
  - `docs/sancai/book/` 的版本脚注
- 顶层 marketplace 版本是否升级，按本次是否改变市场目录内容决定。

### 10.4 回滚

- 行为回滚：设置 `SANCAI_STRICT=1`。
- 代码回滚：revert 版本提交；数据格式未变，回滚安全。
- 审计保留：回滚后 `advisory` 事件仍可读。

---

## 11. 验收标准

### 11.1 行为

- [x] 默认模式下，`sancai_hook.py` 不再输出 `permissionDecision: "deny"` 或 `"ask"`。
- [x] 默认模式下，Stop / SubagentStop 不再输出 `{"decision":"block"}`。
- [x] 旧的无 claim 写入、越界写入、paused、integrating、未知工具、shell 元字符全部放行，并写 advisory。
- [x] 删除、force-push、部署、直接改证据、未验证 accept 产生 `strong` advisory。
- [ ] `--force` 产生 `force.override` 审计，包含原因和 warning 列表。
- [x] `SANCAI_STRICT=1` 恢复旧 deny/ask/block。

### 11.2 人类输出

- [x] 默认命令输出不含裸 JSON。
- [x] `sancai_card.py verify` 非 `--json` 模式输出 card 视图，不打印 payload。
- [x] `sancai_view.py show --kind status|advisory|requirements` 输出终端视图。
- [x] `sancai_view.py html` 生成独立 HTML，不引用外部资源。
- [x] hook `systemMessage` 和 `additionalContext` 是纯文本，不含 JSON。

### 11.3 审计

- [x] 每条 advisory 包含 `level`、`policy_id`、`reason`、`would_have_blocked`、`override`。
- [x] `sancai_graph.py metrics` 统计 advisory 数量。
- [x] `sancai_state.py status` 显示提醒计数。
- [x] 审计文件可被 `sancai_graph.py timeline` 读取。

### 11.4 回归

- [x] 现有 `pytest` 全部通过；旧“必须 deny”测试改为“必须 allow + advisory”。
- [x] `compileall` 通过。
- [x] `claude plugin validate .` 和 `claude plugin validate ./plugins/sancai-loop-plugin` 通过。
- [x] 现有 `.sancai` fixture 可读；`sancai_requirements.py status` 正常。
- [ ] `git diff --check` 干净。

### 11.5 评测

新增 `plugins/sancai-loop-plugin/evals/advisory/`：

- `no-hard-block`：无 claim 写入必须放行并记录。
- `strong-irreversible`：`rm -rf` / `git push --force` 必须 `strong`，不阻断。
- `strict-mode`：`SANCAI_STRICT=1` 必须恢复阻断。
- `human-view`：默认输出不含 JSON。
- `accept-override`：未验证 accept 放行并记录 `accept_override`。

---

## 12. 已定决策与开放问题

### 已定

1. 默认 advisory，`SANCAI_STRICT=1` 可选严格模式。
2. Card / card code / dwell / human round / verifier token 默认不再是硬门。
3. 策略偏离全部放行 + 审计；数据错误用可视化错误 + `--force` / `--repair`。
4. 人类默认看终端/HTML，`--json` 只给机器。
5. 目标版本 `0.13.0-rc.1`。

### 开放

1. `sancai_view.py` 第一版覆盖多少 kind：建议先覆盖 `status`、`advisory`、`error`、`requirements`，`intent`/`card` 继续委托现有渲染器。
2. HTML brief 是否在 `accept` 后自动生成：建议生成但不自动打开，只打印路径。
3. `SANCAI_STRICT=1` 是否影响新命令的默认输出：建议只影响策略判断，不影响人类视图。
4. 版本号是否用 `0.13.0-rc.1` 还是 `0.12.0-rc.4`：建议 `0.13.0-rc.1`，因为默认行为是 breaking change。

---

## 13. 实施计划

详细的分阶段任务、文件清单和验证命令见：

- [`docs/sancai/design/advisory-harness-plan.md`](advisory-harness-plan.md)

实施顺序概括：

1. **基础设施**：`sancai_advisory.py` + `sancai_view.py` + 单元测试。
2. **Hook / capability**：默认放行 + 分级提醒 + strict mode。
3. **人工步骤降级**：card、decide、state、requirements、verdict、escalate。
4. **人类视图**：修复 card JSON 泄漏，接入 status/advisory/error/requirements。
5. **文档 / 评测 / 发布**：SKILL、commands、README、capability-table、CHANGELOG、版本、book 脚注。

每一阶段都必须先让测试通过，再进入下一阶段；最后一阶段跑完整 `pytest`、`compileall`、插件校验和 `git diff --check`。
