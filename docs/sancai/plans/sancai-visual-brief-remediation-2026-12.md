# Sancai Visual Brief 修复计划（2026-12）

> 状态：proposed（本文件只定计划，不改代码）
> 依据：`plugins/sancai-loop-plugin/commands/sancai.md`、`plugins/sancai-loop-plugin/scripts/sancai_card.py`、`plugins/sancai-loop-plugin/scripts/sancai_graph.py`、`plugins/sancai-loop-plugin/scripts/sancai_view.py`、`plugins/sancai-loop-plugin/scripts/sancai_check_ac.py`；以及 protein-studio run 115 的实际卡片
> 范围：`plugins/sancai-loop-plugin/` 的人类确认与状态汇报；不改 gate 判定、三层信任模型、agent 角色
> 非目标：不做通用 UI 框架、不引入前端依赖、不改 `closeout_sha` 语义、不把卡片变成授权替代品

## 1. 目标

把 sancai 的人类接触面收敛成两条可验证的约束：

1. **每个确认都有 Decision Brief**：H1 签 intent、H2 批准不可逆操作、H3 验收，都必须先给出位置、触发原因、已确认事实、选项与后果、确认授权范围、可检查路径。
2. **每次状态询问都有 Status Brief**：用户说“做到哪了 / 实现情况 / 请把需求实现情况图解说明给我”时，必须给出 AC 覆盖、REQ 覆盖、WO/gate/verdict、evidence 路径、findings、缺口和下一步，而不是一行 `verified/total`。

不变量保持不变：

- 卡片仍是绑定授权对象；`payload`、`card_hash`、`card_code`、`closeout_sha` 的语义不变。
- `sancai_state.accept_payload` 与 `sancai_card._accept_payload` 必须继续逐字段一致。
- H1 现有 intent card + intent map + `intent.html` 的行为不降级。
- 旧 run、旧卡片、旧 evidence 仍可读；缺字段时显示 `not recorded` / `not run`，不崩溃、不伪造。
- 默认 advisory 行为不变；本计划不新增阻断规则。

## 2. 修复地图

```text
G2 验收事实 ────────┐
G3 状态事实 ────────┼──> sancai_facts.py ──> accept card
G4 审批事实 ────────┘                     └─> status card / status.html

G1 统一 Brief 契约 ──> visual-briefs.md ──> SKILL / commands / references
                                              └─> 无 Brief，不得确认或汇报完成

G5 HTML 只覆盖 H1 ──> status.html（复用同一份 facts）
G6 兼容/测试/发布 ──> 最后一批，先锁旧卡片与旧 run 行为
```

依赖关系：

- **G2 和 G3 共用同一份只读 facts**。先做 `sancai_facts.py`，再分别喂给 accept card 和 status card，避免两套 AC 覆盖逻辑漂移。
- **G1 可以先合入**。它只改规则和文档，不依赖代码；但如果没有 G2/G3，规则会要求 PM 手工补事实，所以 G1 之后必须尽快接 G2/G3。
- **G4 独立**。审批卡的结构化字段是新增可选字段，不阻塞验收与状态。
- **G5 依赖 G3**。HTML 只是同一份 status facts 的另一种渲染，不另写一套查询。
- **G6 最后**。先证明旧卡片仍能 verify/consume，再谈发布。

## 3. 工作包总表

| WP | 优先级 | 对应问题 | 主要文件 | 退出条件 |
|---|---|---|---|---|
| WP-1 | P0 | G1 无统一 Brief 契约 | `references/visual-briefs.md`、`skills/sancai-loop/SKILL.md`、`commands/sancai.md`、`references/*.md`、`README.md` | 决策/状态各有固定字段和触发词；H3 不再写“when it helps” |
| WP-2 | P0 | G2 验收卡缺 AC/证据/发现/非目标 | `scripts/sancai_facts.py`（新）、`scripts/sancai_card.py`、`scripts/sancai_cards.py`、`tests/test_visual_brief.py`（新） | accept 卡逐条列出 AC、证据路径、findings、non-goals；binding payload 不变 |
| WP-3 | P0 | G3 status 太薄 | `scripts/sancai_facts.py`、`scripts/sancai_graph.py`、`scripts/sancai_view.py`、`scripts/sancai_card.py` | `status` 与 `status --json` 含 AC/REQ/WO/gate/evidence/findings/gaps/next |
| WP-4 | P1 | G4 审批卡缺结构化决策材料 | `scripts/sancai_escalate.py`、`scripts/sancai_card.py`、`tests/test_visual_brief.py` | 有字段则展示；缺字段明确警告，不伪造 |
| WP-5 | P1 | G5 HTML 只覆盖 H1 | `scripts/sancai_view.py`、`commands/sancai.md` | `status.html` 与 status brief 同源；HTML 正确转义 |
| WP-6 | P2 | G6 兼容/测试/发布 | 测试、CHANGELOG、`plugin.json`、marketplace 条目 | 旧卡片/旧 run 兼容；全量测试与插件校验通过 |

---

## 4. WP-1（P0）G1：建立统一的 Visual Brief 契约

### 问题

当前规则分散且强度不一致：

- H1 很强：`plugins/sancai-loop-plugin/commands/sancai.md:379-433` 要求 intent card、完整 intent map、`L3-intent/intent.html`。
- H2 要求 PM 自己补图：`commands/sancai.md:580-630` 要求 `operation → target → diff → irreversible effect → options` 的 ASCII 图。
- H3 却写“when it helps”：`commands/sancai.md:636`；同段 `:654-662` 又要求 AC coverage、evidence paths、open findings、non-goals，代码并不生成这些字段。
- 全局规则存在但不完整：`skills/sancai-loop/SKILL.md:173-187` 要求提问前补 ASCII，`:160-161` 和 `:279-280` 又说卡片是 optional explanation。
- 状态没有触发词：`commands/sancai.md:721-742` 只要求 Run/State/Layer/Progress、Trigger、Open escalations、WO 列表；没有“实现情况”Brief。
- `references/progress-updates.md` 面向 executor 的 `progress.md`/events，不是 PM 对用户的验收/状态汇报。
- `README.md:475` 声称每个 touchpoint 都有 position/trigger/what/why/impact/options；对 H3 和 status 只部分成立。

根因不是“没有规则”，而是**没有单一契约、没有固定字段、没有明确触发词**，导致 agent 可以合规地只给一行状态或一组选项。

### 改动

1. 新增 `plugins/sancai-loop-plugin/references/visual-briefs.md`，作为唯一契约。至少包含：
   - `## 1. The rule`：PM-only；每个确认和每次状态汇报先给 Brief；没有 Brief 不得请求确认，也不得声称完成。
   - `## 2. Decision Brief`：Position（run/state/stage/layer/progress + flow `▶`）、Trigger、Settled facts、Decision facts、Options（label/consequence/recommendation）、What confirmation authorizes / does not authorize、Inspect（路径/命令）、Reply。
   - `## 3. Status Brief`：Position、AC 覆盖表、REQ 覆盖、WO/gate/verdict 表、Evidence 路径、Findings、Gaps/debt、Next。
   - `## 4. Trigger phrases`：明确列出“做到哪了 / 实现情况 / 请把需求实现情况图解 / 可视化说明给我 / 现在什么状态 / 还差什么”；命中时必须给完整 Status Brief，不能只给位置。
   - `## 5. HTML escalation`：Brief 超过约 60 行、WO 数大于 3、用户明确要图、或 H3 验收时，生成 `status.html`。
   - `## 6. Anti-patterns`：裸选项列表；“tests pass”但不映射 AC；“see evidence”但不给路径；只有 card 没有 brief；只有 prose 没有位置图。
2. 更新 `skills/sancai-loop/SKILL.md`：
   - 在 invariants 增加一条与 leo-team R-12 等价的规则：**No Visual Brief, no human decision and no completion claim.**
   - 明确“card optional, brief mandatory”：卡片可以省略，但 Decision/Status Brief 不能省略。
   - 启动阅读顺序加入 `references/visual-briefs.md`。
3. 更新 `commands/sancai.md`：
   - H1：说明 intent card + intent map 就是 H1 的 Decision Brief；保留现有禁令。
   - H2：引用 Decision Brief；要求 operation/target/diff/irreversible effect/rollback；escalation 缺字段时贴 raw executor report，不得猜。
   - H3：删除“when it helps”的弱化表述；改为“render the accept card; if the card cannot be produced, produce the same fields as an ASCII Decision Brief”；保留 AC/evidence/findings/non-goals 要求。
   - status：引用 Status Brief；明确触发词；禁止只输出 `verified/total`。
4. 更新 `references/intent-alignment.md:45-52`：保留 intent card + ASCII intent diagram 要求，并链接 `visual-briefs.md`。
5. 更新 `references/progress-updates.md`：开头区分“executor progress log”和“PM Status Brief”；后者面向人，必须含 AC/evidence/findings/gaps。
6. 更新 `references/pm-role.md`：PM 对 Brief 的完整性负责；不能把“卡片已生成”当作“上下文已给足”。
7. 更新 `README.md:475`：把“每个 touchpoint 都有完整上下文”改成可核实的分项：H1/H2/H3/status 各自由哪个 Brief 覆盖。

不在本 WP 加 hook：H2/H3 已有卡片绑定；status 是只读，没有可靠的“是否展示过 Brief”信号。先用单一契约 + 卡片输出解决，避免误阻断。

### 测试

- 静态检查：`visual-briefs.md` 存在；`SKILL.md`、`commands/sancai.md`、`intent-alignment.md`、`pm-role.md` 都引用它。
- 静态检查：H3 段落不再出现“when it helps”；status 段落包含四个触发词中的至少两个。
- 手工检查：用 run 115 分别问 H3 和“做到哪了”，输出必须包含 Brief 的必需段落。

### 验收

- 新 run 的 H1/H2/H3 都能在命令文档中找到对应 Brief 字段。
- 用户只说“做到哪了”时，PM 不再只给 `verified/total`。
- 没有新增授权语义；卡片绑定行为不变。

---

## 5. WP-2（P0）G2：让 accept card 自带验收事实

### 问题

`plugins/sancai-loop-plugin/scripts/sancai_card.py:232-272` 的 accept card 只生成：

- `WO verified/total`
- gate 文本
- findings 数量
- rework / escalations
- REQ coverage
- captured TODOs

它没有：

- 每个 AC 的 PASS/FAIL、命令、期望、证据
- evidence 文件路径
- findings 的 severity/file/summary
- non-goals / 未做事项

而 `commands/sancai.md:654-662` 明确要求展示 AC coverage、requirement coverage、captured backlog、evidence paths、open findings、non-goals。结果是：**命令要求 PM 手工补，代码不生成，也没有校验**。验收是最高风险决策，却最依赖 PM 临场发挥。

### 改动

1. 新增 `plugins/sancai-loop-plugin/scripts/sancai_facts.py`，只读，不导入 `sancai_graph`，避免循环依赖。核心函数：
   - `evidence_by_wo(root, run)`：读取 `paths.evidence_dir(root, run)/<wo>.json`，返回 `{wo: {"path": relpath, "file_sha": ..., "data": evidence}}`。
   - `findings(root, run)`：读取 `paths.verdicts_dir(root, run)/<wo>.json`，返回带 `wo` 的 finding 列表；保留 `severity/file/summary/line` 等原字段。
   - `acceptance_rows(root, run, graph)`：以 `graph["intent"]["acceptance"]` 为骨架，从 evidence 的 `checks[]` 匹配 `id`；优先 verified/merged WO，其次最新 `collected_at`。每行：
     ```python
     {
         "id": "AC-1",
         "status": "passed" | "failed" | "not_run",
         "wo": "WO-001",
         "command": "...",
         "expected": "...",
         "exit_code": 0,
         "detail": "...",
         "evidence": ".sancai/runs/<run>/L2-harness/evidence/WO-001.json",
         "collected_at": "...",
     }
     ```
   - `requirement_rows(graph)`：`REQ -> [WO...]`，状态 `covered` / `uncovered`。
   - `work_order_rows(graph)`：`WO / state / gate / verdict / evidence path / evidence sha 短值`。
   - `gap_rows(...)`：missing evidence、gate not verified、verdict not pass、blocking findings、open escalations、captured TODOs。
   - `non_goals(graph)`：从 `graph["intent"]["non_goals"]` 读取。
   - 所有路径用 repo-relative，不输出绝对路径；不输出完整 `output_head` 或 diff。
2. 修改 `plugins/sancai-loop-plugin/scripts/sancai_card.py`：
   - `build_card(kind="accept")` 保留现有 `what` 摘要，新增：
     - `card["acceptance"] = facts.acceptance_rows(...)`
     - `card["requirements"] = facts.requirement_rows(...)`
     - `card["work_orders"] = facts.work_order_rows(...)`
     - `card["findings_detail"] = facts.findings(...)[:10]`（其余显示 `and N more`）
     - `card["non_goals"] = facts.non_goals(...)`
     - `card["gaps"] = facts.gap_rows(...)`
   - `render(card)` 在 `What happened` 之后增加只读段落：`Acceptance`、`Requirements`、`Work Orders`、`Findings`、`Non-goals`、`Gaps`。每段没有数据时显示 `—` 或 `not recorded`，不要省略到让人误以为已覆盖。
   - `cmd_progress_card` 复用 `sancai_facts`，不另写查询。
3. 修改 `plugins/sancai-loop-plugin/scripts/sancai_cards.py`：
   - `make_card(..., display=None)` 增加**不参与签名**的 `display` 字段，写入卡片 JSON；`_signed_object` 不包含 `display`。
   - `sancai_card.main` 把上述 facts 作为 `display` 传入 `make_card`，这样归档卡片本身也能看到验收事实。
   - `verify_card`、`consume_card` 不检查 `display`；`card_hash` 与 `card_code` 不因 `display` 改变。
4. **不要改** `sancai_card._accept_payload`（`:366-395`）和 `sancai_state.accept_payload`（`:979-1004`）。这两个函数必须继续逐字段一致；本次新增的验收事实只是展示层，不进入绑定 payload，避免 `closeout_sha` 和既有卡片失效。
5. 兼容旧数据：`checks` 缺失、evidence 缺失、finding 缺 `summary` 时都要降级显示，不抛异常。

### 测试

新增 `plugins/sancai-loop-plugin/tests/test_visual_brief.py`，复用 `test_governance.py` 的 run 构造方式，至少覆盖：

| 场景 | 断言 |
|---|---|
| intent 有 AC-1/AC-2，evidence 中 AC-1 pass、AC-2 fail | accept 卡文本含两行；状态分别为 `passed` / `failed`；含 evidence 路径 |
| evidence 缺失 | 对应 AC 显示 `not_run`；不崩溃 |
| verdict 有 `minor` finding | `Findings` 段含 severity、file、summary |
| intent 有 `non_goals` | `Non-goals` 段逐条展示 |
| `--json` | `acceptance`、`requirements`、`work_orders`、`findings_detail`、`non_goals`、`gaps` 存在 |
| 新旧 `_accept_payload` | `payload` 键集合与 `closeout_sha` 不变 |
| `display` 不参与签名 | 改变 `display` 后 `card_hash` 不变，`verify_card` 仍 ok |
| 旧卡片无 `display` | `verify_card` / `consume_card` 仍正常 |

再补一个端到端测试：完整走 `start_execution -> propose -> G0 -> verdict -> gate -> accept`，断言 accept 卡在确认前已含 AC/evidence/findings/non-goals，且 accept 仍成功。

### 验收

- run 115 的 accept 卡能看到 4 个 AC、每个 AC 的命令与 PASS、`WO-001` 的 evidence 路径、gate/verdict、findings、non-goals。
- 即使 PM 不额外写 ASCII，accept 卡本身也能回答“验收了什么、证据在哪、还有什么没做”。
- 旧 run 的 accept 流程不因新增字段失败。

---

## 6. WP-3（P0）G3：Status Brief 覆盖 AC、证据、发现与缺口

### 问题

状态是当前最明显的同类问题：

- `plugins/sancai-loop-plugin/scripts/sancai_card.py:565-601` 的 progress card 只打印 state/stage/layer/flow/progress/claim/next/open escalations/最近 5 条事件。
- `plugins/sancai-loop-plugin/scripts/sancai_graph.py:661-693` 的 `position` 只有 `verified/total`；`status_object`（`:696-733`）只追加 work_orders/acceptance/outcome/advisories。
- `plugins/sancai-loop-plugin/scripts/sancai_view.py:100-126` 的 `_status_lines` 也只有这些行；`:244-247` 的 status HTML 只是把同样几行包成 `<li>`。
- `commands/sancai.md:721-742` 的 `status` 段甚至没有调用 `sancai_card.py status`，只输出 Run/State/Layer/Progress、Trigger、Open escalations 和 WO 列表。
- 没有“实现情况”触发词；用户必须额外说“请把需求实现情况图解说明给我”。

根因与 leo-team 修之前相同：**状态汇报没有固定模板，也没有把已有 evidence/gate/verdict 数据接进来**。

### 改动

1. 在 `sancai_facts.py` 增加 `status_brief(root, run, graph)`，返回：
   ```python
   {
       "acceptance": [...],       # 同 WP-2 的 acceptance_rows
       "requirements": [...],     # REQ -> WOs / state
       "work_orders": [...],      # WO / state / gate / verdict / evidence
       "findings": [...],         # 最多 10 条 + total
       "gaps": [...],             # 未验证/缺证据/阻塞 findings/open escalation
       "captured": [...],         # out-of-scope TODO
       "non_goals": [...],
       "next": "...",
   }
   ```
2. 在 `plugins/sancai-loop-plugin/scripts/sancai_graph.py::status_object` 增加：
   ```python
   status["brief"] = sancai_facts.status_brief(root, run, graph)
   ```
   `sancai.status.v1` 不变；`brief` 是新增嵌套字段，旧调用方忽略即可。`sancai_facts` 不反向导入 `sancai_graph`，避免循环。
3. 修改 `plugins/sancai-loop-plugin/scripts/sancai_view.py`：
   - `_status_lines` 读取 `status["brief"]`，输出 `Acceptance`、`Requirements`、`Work Orders`、`Findings`、`Gaps`、`Captured`、`Next`。
   - `render_html("status")` 用 `<table>` 渲染 AC/REQ/WO/findings；所有值走 `html.escape`。
   - 保留现有 `box()` 风格；没有 brief（旧 status 对象）时退回旧行为。
4. 修改 `plugins/sancai-loop-plugin/scripts/sancai_card.py::cmd_progress_card`：
   - 使用 `status_object` 返回的 `brief`，打印同样的段落；`--json` 输出完整 `brief`。
   - 保留 `timeline_entries(root, run, 5)` 作为最后的“Recent events”，但不再是唯一内容。
5. 修改 `commands/sancai.md` 的 `status` 段：
   - 主命令改为 `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_state.py" status`（现在是 rich status），需要机器输出时加 `--json`。
   - `sancai_graph.py position/show` 保留为辅助；不再作为唯一状态来源。
   - 明确：用户说“做到哪了 / 实现情况 / 图解说明”时，必须输出完整 Status Brief，而不是 `state/progress` 两行。
   - 增加 HTML 命令（WP-5）：
     ```bash
     python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_view.py" html \
       --kind status --run <run> \
       --out .sancai/runs/<run>/L2-harness/status.html
     ```

### 测试

在 `tests/test_visual_brief.py` 增加：

| 场景 | 断言 |
|---|---|
| 2 个 WO，1 个 verified、1 个 in_progress | status 含两个 WO 行；AC 覆盖显示 passed/not_run |
| evidence 有 `checks` | AC 表含 command、exit code、evidence 路径 |
| verdict 有 minor/major findings | Findings 段含 severity/file/summary；blocking 进 Gaps |
| 缺 evidence/gate | 显示 `missing`，不崩溃 |
| `status --json` | `brief.acceptance`、`brief.requirements`、`brief.work_orders`、`brief.gaps` 存在 |
| 旧 status 对象无 `brief` | `sancai_view.render_terminal("status", old)` 仍返回旧行，不抛异常 |

### 验收

- run 115 的 `status` 显示 4/4 AC、`WO-001 verified`、gate verified、evidence 路径、findings、non-goals、next。
- 用户只说“做到哪了”，输出已经足够判断“还差什么”，不需要再追问“请把实现情况图解”。
- `status --json` 与终端输出来自同一份 facts，不出现两套数字。

---

## 7. WP-4（P1）G4：审批卡补齐不可逆决策材料

### 问题

`plugins/sancai-loop-plugin/scripts/sancai_card.py:68-74` 的 `_what_from_escalation` 只展示 `what_i_tried` 和 `evidence`；`scripts/sancai_escalate.py:122-124` 的 escalation payload 也只有 `what_tried/evidence/options`。H2 命令却要求 PM 展示 raw operation、target、diff、irreversible effect（`commands/sancai.md:580-630`）。数据不保证在 escalation 里，PM 只能从会话或 git diff 里拼。

### 改动

1. `plugins/sancai-loop-plugin/scripts/sancai_escalate.py` 的 create 命令增加可选参数：
   - `--action`：要执行的操作
   - `--target`：目标文件/服务/资源
   - `--diff-sha`：将要应用的 diff 的 sha，或 `pending`
   - `--irreversible-effect`：不可逆影响
   - `--rollback`：回滚方式，或 `none`
   写入 escalation JSON；旧字段保持不变。
2. `sancai_card._escalation_payload`（`:354-363`）增加上述字段（存在才写入），并保持 `card_payload` 的绑定子集可验证。
3. `build_card` 的 approve/out-of-scope/ambiguous 分支展示：
   ```text
   Operation: ...
   Target: ...
   Diff: ...
   Irreversible effect: ...
   Rollback: ...
   Tried: ...
   Evidence: ...
   ```
   缺字段时显示 `Missing: operation/diff — paste the raw executor report before approving`；**不推断、不补写**。
4. `references/visual-briefs.md` 的 H2 部分要求 PM 在卡片缺字段时贴 raw executor report，而不是只给选项。
5. 旧 escalation 没有新字段时仍可展示和批准；不强制迁移。

### 测试

- 新建带 `action/target/diff_sha/irreversible_effect/rollback` 的 escalation，卡片包含全部字段，payload 含这些字段，`verify_card` 通过。
- 旧 escalation 无新字段，卡片显示 `Missing` 警告，不崩溃，仍可 approve。
- `--json` 输出包含结构化字段。

### 验收

- H2 卡片在数据齐全时能独立回答“要做什么、动哪里、diff 是什么、不可逆影响、怎么回滚”。
- 数据不齐时，用户能明确看到缺什么，而不是看到一组没有上下文的选项。

---

## 8. WP-5（P1）G5：status.html 复用同一份 Status Brief

### 问题

HTML 只覆盖 H1：`sancai_brief.py:316-652` 生成 `intent.html`。status 虽然支持 `sancai_view.py html --kind status`，但 `sancai_view.py:244-247` 只把稀疏 status 行包成 `<li>`，不是可读报告。

### 改动

1. `sancai_view.render_html("status")` 改为使用 `status["brief"]` 生成：
   - 顶部：run/state/stage/layer/progress/next
   - AC 表：ID / Status / WO / Command / Evidence
   - REQ 表：REQ / WOs / Coverage
   - WO 表：WO / State / Gate / Verdict / Evidence
   - Findings：severity / file / summary
   - Gaps / Captured / Non-goals
2. 复用现有自包含 HTML 风格（`render_html` 内的 CSS），不引入 JS 或外部资源；所有动态值 `html.escape`。
3. `commands/sancai.md` 的 status 段加入 HTML 命令；触发条件写入 `visual-briefs.md`：
   - Brief 超过约 60 行
   - WO 数大于 3
   - 用户明确说“图解 / 可视化 / HTML”
   - H3 验收
4. 输出位置：`.sancai/runs/<run>/L2-harness/status.html`；命令打印 `file://` 路径。
5. accept 的丰富 HTML 不在本 WP；如需要，P2 单独加 `--kind card` 的表格化渲染，避免本批范围膨胀。

### 测试

- `sancai_view.py html --kind status --run <run> --out <tmp>` 生成文件；包含 `<table>`、AC id、evidence 路径、finding severity。
- finding summary 含 `<script>` 时被转义，页面不出现可执行标签。
- 旧 status 对象无 `brief` 时仍生成最小页面，不崩溃。
- `test_advisory.py` 现有 status HTML 测试保持通过。

### 验收

- run 115 可生成 `status.html`，打开后能直接看到 AC、WO、gate、evidence、findings、gaps。
- HTML 与终端 Status Brief 的数字一致。

---

## 9. WP-6（P2）G6：兼容、回归与发布

### 问题

本次改动触及卡片展示、status schema 附加字段和 HTML；需要证明不破坏绑定授权、旧 run 和旧卡片。

### 改动

1. 回归测试补齐：
   - 旧卡片无 `display`：`verify_card` / `consume_card` 正常。
   - `display` 变化不影响 `card_hash` / `card_code`。
   - 旧 evidence 无 `checks`：accept/status 显示 `not_run`。
   - 旧 status 无 `brief`：终端/HTML 退回旧行为。
   - accept 全流程仍通过。
2. 文档同步：
   - `README.md` 的 human touchpoints 表按 H1/H2/H3/status 分项。
   - `CHANGELOG.md` 增加 `## [Unreleased]` 条目：Visual Brief、accept facts、status brief、status.html、approval fields。
   - `plugins/sancai-loop-plugin/.claude-plugin/plugin.json` 与 `.claude-plugin/marketplace.json` 升到 `0.13.0-rc.4`（若本批发布）。
3. 验证命令：
   - `python3 -m pytest plugins/sancai-loop-plugin/tests -q`
   - `claude plugin validate ./plugins/sancai-loop-plugin`
   - `claude plugin validate .`
4. 不修改 gate 判定、`closeout_sha`、`accept_payload`；如测试发现必须改，回到计划评审，不在本批顺手改。

### 验收

- 全量测试通过。
- 插件与 marketplace 校验通过。
- run 115 的旧卡片仍能 verify；新生成的 accept card 仍能 consume。
- CHANGELOG 与版本一致。

---

## 10. 验收剧本（run-115-shaped）

1. 用临时 run 造 2 个 WO：`WO-001` verified，`WO-002` in_progress；intent 有 `AC-1/AC-2/AC-3`、`non_goals`、2 个 REQ。
2. 为 `WO-001` 写 evidence：`AC-1` pass、`AC-2` fail；写 verdict：1 个 `minor` finding；gate verified。
3. 运行 `sancai_card.py accept --run <run>`：文本必须含 3 个 AC、PASS/FAIL、`WO-001` 证据路径、finding、non-goals、gaps。
4. 运行 `sancai_card.py accept --run <run> --json`：上述字段存在；`payload` 仍只有 `run/state/wos/gate_results/findings_hash/findings_count/closeout_sha`。
5. 用该卡片执行 accept：必须成功；若 `display` 改变，`card_hash` 不变。
6. 运行 `sancai_state.py status --run <run>`：含 AC 表、REQ 覆盖、WO/gate/verdict、evidence、findings、gaps、next。
7. 运行 `sancai_state.py status --run <run> --json`：`brief` 字段完整；终端与 JSON 数字一致。
8. 运行 `sancai_view.py html --kind status --run <run> --out <tmp>/status.html`：页面含表格和 evidence 路径。
9. 在 protein-studio run 115 上重复 3–8：accept 卡应显示 4 个 AC、`WO-001` evidence、gate verified、findings、non-goals。
10. 跑全量测试与两次 plugin validate。

## 11. 实施顺序

- **Batch 0 基线**：先跑 `python3 -m pytest plugins/sancai-loop-plugin/tests -q`，记录当前通过数；确认工作树状态。
- **Batch 1（WP-1）**：只改 `visual-briefs.md` 与文档引用；不碰代码。
- **Batch 2（WP-2 + WP-3）**：先写 `sancai_facts.py`，再接 accept card 和 status；同一批测试覆盖 AC/证据/findings/旧数据降级。WP-2 与 WP-3 可以分成两个 commit，但共享 facts 必须先落地。
- **Batch 3（WP-4 + WP-5）**：审批字段、status.html；这两个不阻塞核心验收。
- **Batch 4（WP-6）**：兼容测试、CHANGELOG、版本、校验。
- 每个 Batch 结束都跑相关测试；Batch 4 跑全量。没有用户要求不提交。

## 12. 回归与验收

必跑：

```bash
python3 -m pytest plugins/sancai-loop-plugin/tests -q
claude plugin validate ./plugins/sancai-loop-plugin
claude plugin validate .
```

手工验收：

- H1：intent card 仍含 goal/non-goals/AC/scope；`intent.html` 仍生成。
- H2：approve card 含 operation/target/diff/irreversible/rollback，或明确 `Missing`。
- H3：accept card 含 AC 表、evidence 路径、findings、non-goals、gaps；accept 仍成功。
- Status：`status` 与 `status --json` 同源；“做到哪了”触发完整 Brief。
- HTML：`status.html` 可打开，内容与终端一致。
- 兼容：旧卡片 verify/consume；旧 run 缺 evidence 时显示 `not_run`。

DoD：

- [ ] `visual-briefs.md` 存在并被 SKILL/commands/references 引用。
- [ ] H3 不再使用“when it helps”弱化 Brief。
- [ ] accept card 有 AC/evidence/findings/non-goals/gaps。
- [ ] status 有 AC/REQ/WO/gate/evidence/findings/gaps/next。
- [ ] `status.html` 使用同一份 facts。
- [ ] `_accept_payload` / `accept_payload` 未变；`closeout_sha` 未变。
- [ ] `display` 不参与签名；旧卡片兼容。
- [ ] 全量测试与 plugin validate 通过。
- [ ] CHANGELOG/版本一致（若发布）。

## 13. 风险与回滚

| 风险 | 影响 | 缓解 |
|---|---|---|
| accept 卡太长 | 用户不读 | AC 一行一个；findings 最多 10 条 + `and N more`；不打印完整 output/diff |
| 新增 display 影响签名 | accept 失败 | `display` 不进入 `_signed_object`；测试 `card_hash` 不变；payload 不变 |
| `status_object` 增加 facts 变慢 | 状态命令延迟 | 只读少量 JSON；不跑测试、不读大文件；必要时在调用处缓存 |
| 循环导入 | 脚本启动失败 | `sancai_facts` 不导入 `sancai_graph`；`sancai_graph` 单向导入 facts |
| 旧 run 缺 evidence/checks | 崩溃或误导 | 统一 `not_run` / `missing`；测试旧数据 |
| HTML 注入 | XSS/页面破坏 | 所有动态值 `html.escape`；测试 `<script>` |
| 规则仍被忽略 | 用户还要追问 | 卡片绑定 H2/H3；status 输出本身已含事实；文档加触发词和 anti-patterns |
| 两套 AC 逻辑漂移 | 数字不一致 | accept 与 status 共用 `sancai_facts.acceptance_rows` |
| `closeout_sha` 变化 | 旧卡片失效 | 本批不改 closeout payload；测试 effect_sha 稳定 |

回滚：

- WP-1 文档可单独回滚，不影响运行。
- WP-2/3 的 facts 是只读展示；回滚 `sancai_card.py` / `sancai_view.py` / `sancai_graph.py` 的展示接线即可，不涉及运行状态。
- WP-4 新字段可选；回滚不影响旧 escalation。
- WP-5 HTML 是独立输出；删除 `status.html` 不影响状态。
- 若 `display` 字段引起任何卡片校验问题，优先回滚 `make_card` 的 `display` 持久化，保留终端展示。

## 14. 待确认

1. **`status["brief"]` 的放置**：建议作为 `status_object` 的新增嵌套字段，保持 `sancai.status.v1` 不变；如果希望严格 schema 版本化，可升 `sancai.status.v2`，但会增加调用方迁移。
2. **accept facts 是否持久化**：建议用不参与签名的 `display` 写入卡片 JSON，便于事后审计；如果只想影响终端输出，可只放在 `build_card` 返回值，不落盘。
3. **H2 新字段是否强制**：建议新 escalation 可选提供，旧 escalation 允许缺失但卡片显式警告；不强制迁移，避免破坏现有流程。
4. **status.html 输出位置**：建议 `.sancai/runs/<run>/L2-harness/status.html`；如果希望和 `intent.html` 放在一起，可改 `L3-intent/status.html`，但语义上 status 属于 harness。
5. **accept HTML 是否同批**：建议 P2 单独做；本批先把 accept 终端卡片做完整，避免范围膨胀。
