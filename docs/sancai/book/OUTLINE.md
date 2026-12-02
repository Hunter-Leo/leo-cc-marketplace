# 《Sancai Loop 设计之书》章节大纲（G0）

- 对应实现：`main` 分支，插件 `0.13.0-rc.2`
- 对应目录：`docs/sancai/book/`
- 章节编号与 `assets/book.js` 的 `BOOK.chapters` 完全一致，不得增删或改号
- 状态：主编初稿，供结构编辑、资料编辑、视觉编辑与五位作者使用

> 本书只有一个中心命题：**Agent 的能力越强，瓶颈越不在“能不能做”，而在“做完凭什么算数”。**
> 每一章都必须为这个命题增加一块可检查的机制，而不是增加一个比喻。

---

## 1. 出版坐标

### 1.1 本书是什么

一本关于 **Agent-in-the-Loop（AITL）工程控制论** 的图解设计书。它拆解一个已经存在的插件实现：Sancai Loop。书的任务不是替插件写宣传材料，而是回答一个可迁移的问题：

> 当执行者是不可信的 Agent 时，人如何把权威收缩到少数边界，同时保留可验证的控制？

### 1.2 本书不做什么

- 不教提示词技巧，不比较模型能力。
- 不把 Sancai 描述成沙箱、通用项目管理工具或多 Agent 框架。
- 不承诺“防止一切越权”。当前实现是 MVP：单仓库、单写者、串行执行、当前 worktree，明确不是沙箱。
- 不把设计文档里的旧结构当作当前实现。凡涉及实现，以代码与 `references/` 为准。

### 1.3 三类陈述必须分开写

全书每一章都要能让读者区分以下三种句子。建议用固定措辞或 callout 标注：

| 标签 | 含义 | 写法要求 |
|---|---|---|
| **当前实现** | 本分支代码与 `references/` 中可验证的行为 | 给出路径；不写行号；不写“大概” |
| **设计意图** | 设计文档中的目标、取舍、未完全落地的约束 | 明确写“设计意图是……”；不得说成已实现 |
| **未来演进** | 作者推测或设计文档中的后续阶段 | 必须标注“尚未实现”；不得写成路线图承诺 |

---

## 2. 读者画像

### 2.1 画像 A：Agent 系统工程师

- **他们的问题**：如果我要自己实现一套可验证的 Agent 委托，最小内核是什么？状态放哪？证据怎么绑定？失败怎么停？
- **需要从书里拿走**：六契约、三平面、状态机、证据字段、门禁顺序、失败分支、真实文件坐标。
- **不需要**：产品叙事、组织变革建议。
- **建议路径**：02 → 04 → 05 → 06 → 07 → 08 → 09 → 10 → 14。
- **阅读方式**：可以先看图与代码坐标，再回读论证。

### 2.2 画像 B：技术负责人 / 评审者

- **他们的问题**：一次“绿色”的 Run 到底证明了什么？verifier 真的独立吗？人的时间花在哪？哪些结论不能信？
- **需要从书里拿走**：证据链的边界、独立性的条件、G0/G3/G0-R 的分工、残余风险、失败模式与不适用场景。
- **不需要**：完整命令手册（可查附录 C）。
- **建议路径**：00 → 01 → 03 → 08 → 10 → 11 → 16。
- **阅读方式**：重点读每章的“反例”和“本章边界”。

### 2.3 画像 C：AI 产品 / 运营负责人

- **他们的问题**：人还要做哪些决定？卡住了怎么办？成本怎么算？什么任务不该用这套流程？
- **需要从书里拿走**：人的三类边界、五个人类入口、暂停与恢复、closeout 的账本含义、不适用清单。
- **不需要**：schema 细节与脚本参数。
- **建议路径**：00 → 01 → 05 → 10 → 15 → 16 → 18。
- **阅读方式**：先读第 1、15、16 章，再按需回查机制章。

---

## 3. 全书论证链与叙事弧

```text
控制危机（01）
   │  为什么“人盯每一步”在速度差下失效
   ▼
第一性原理（02）──► 信任模型（03）
   │  最小内核是什么          什么才算证据
   ▼
运行机制（04–10）
   │  状态机 → Intent → WO → 执行 → 验证 → 测试治理 → 集成与收口
   ▼
控制与观察（11–14）
   │  预算与暂停 → 状态与卡片 → 角色与会话 → 安全边界
   ▼
运营与演化（15–18）
   │  怎么跑 → 哪里会坏 → 怎么扩展 → 怎么证明它真的更好
```

**一句话弧线**：先把“失败的形状”讲清楚，再推出最小契约，然后把契约落到一次 Run 的每个状态，最后回到运营、失败与评估。

**贯穿全书的三个问题**（每章至少回应一个）：

1. 这个机制在哪个状态、由谁、依据什么证据执行？
2. 如果这个机制缺失，最先出现的失败是什么？
3. 这个机制的边界在哪里，读者不应从中推出什么？

---

## 4. 章节依赖与概念归属

### 4.1 前置依赖

| 章节 | 必读前置 | 被谁依赖 |
|---|---|---|
| 00 | 无 | 全部 |
| 01 | 00 | 02、16 |
| 02 | 01 | 03、04、17 |
| 03 | 02 | 08、14、16 |
| 04 | 02 | 05–14、附录 B |
| 05 | 04、03 | 06、09、10 |
| 06 | 05 | 07、08、10 |
| 07 | 06 | 08、09 |
| 08 | 03、06、07 | 09、10、14 |
| 09 | 05、08 | 10、17 |
| 10 | 05、08、09 | 11、15 |
| 11 | 04、10 | 12、15、16 |
| 12 | 04、11 | 13、15 |
| 13 | 03、07、08 | 14、15 |
| 14 | 03、06、13 | 15、16 |
| 15 | 05–14 | 无（综合演练） |
| 16 | 01、08、11、14 | 17、18 |
| 17 | 02、09、10、13、14 | 18 |
| 18 | 16、17 | 无 |
| A–E | 对应正文章节 | 全部（查阅） |

### 4.2 概念唯一归属（避免重复解释）

| 概念 | 唯一详细展开处 | 其他章节只允许 |
|---|---|---|
| 九原则、六契约、九不变量 | 02 | 引用编号，不重讲 |
| 证据、独立性、capability 的定义 | 03 | 第 8、14 章讲执行细节 |
| Run/WO 状态机 | 04 | 其他章引用状态名 |
| Intent 字段与 H1 流程 | 05 | 第 15 章只给命令序列 |
| owned_files、claim、WO 边界 | 06 | 第 7 章讲边界内行为 |
| executor 的循环与自检 | 07 | 第 8 章讲判定 |
| G0/G3 检查项与 verdict | 08 | 第 9 章只讲 EC 分类 |
| EC、oracle、freeze | 09 | 第 10 章只讲基线接受 |
| G0-R、closeout、ledger | 10 | 第 11 章只讲暂停 |
| 三预算、fingerprint、paused | 11 | 第 12 章只讲如何观察 |
| SancaiStatus、next.action、卡片 | 12 | 第 13 章只讲谁在看 |
| 角色、lane、session freshness | 13 | 第 14 章只讲强制 |
| capability table、hook、token | 14 | 第 16 章只讲残余风险 |
| 失败分类与不适用场景 | 16 | 第 18 章只讲如何测 |
| 扩展点与兼容性 | 17 | 第 02 章只给不变量 |
| eval 结构与指标 | 18 | 第 16 章只给失败清单 |

---

## 5. 章节契约

> 每章必须按固定节奏写：**本章问题 → 设计推导 → 主图 → 机制 → 反例 → 代码坐标 → 本章边界**。
> 以下“主图”描述的是图必须承担的**论证**，不是画面元素清单。图不能只是把正文再画一遍。

### 00 · 为什么写这本书（`00-preface.html`）

- **本章问题**：一个团队已经能让 Agent 写代码，却说不清一次交付“凭什么算完成”。为什么还需要这本书？
- **核心论证**：Agent 时代的稀缺资源从“生成”转向“验证”。HITL 的逐步审批在速度差下会退化成橡皮图章，因为人看不到全部动作，也无法判断每一行。本书不提供更长的提示词，而是拆解一个把委托变成可授权、可执行、可验证、可回滚、可记账的系统。全书用一个插件作为可检查的样本，但结论面向任何 AITL 设计。读者应带走的是判断标准，不是产品名单。
- **主图**：**控制面迁移图**。左边是 HITL：人嵌在每一个执行步骤旁；右边是 AITL：人只出现在签意图、处理升级、做验收三个位置。图必须让读者看到“人的出现次数减少，但每次出现的信息量增加”，并标出被移走的控制由谁承接。
- **关键机制/状态/字段**：五性质（可授权、可执行、可验证、可回滚、可记账）；三类陈述标签；全书阅读路径。不展开字段。
- **反例**：把“Agent 自述完成 + 人扫一眼 diff”当作验收。失败点在于：自述不是证据，扫一眼无法覆盖未展示的路径。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/README.md`、`docs/sancai/book/EDITORIAL-TEAM.md`、`docs/sancai/book/index.html`、`docs/sancai/design/first-principles-design.md`。
- **本章边界**：不解释任何门禁字段、状态机或脚本；不重复第 1 章的失败案例细节。
- **预估字数**：2,000–3,000。

### 01 · Agent 工程的控制危机（`01-control-crisis.html`）

- **本章问题**：为什么 Agent 越自主，评审反而越容易失效？
- **核心论证**：自主性放大的是动作数量，不是判断质量。当 Agent 每秒能产生十步动作、人每分钟只能审一处时，逐审批必然变成抽样，抽样又缺少证据支撑。于是出现三类结构性缺口：速度差、证据缺失、责任漂移。更危险的是“假完成”：模型叙述完成、测试被改成绿色、范围悄悄扩大、不可逆动作顺带执行。这些不是模型性格问题，而是控制面缺位。把它们命名为失败模式，才能在第 2 章推导机制。
- **主图**：**双时间线 + 三个漏点**。一条线是 Agent 动作密度，一条线是人的审查带宽；在两条线分离处标出三个漏点：叙述即完成、测试同源、越界与不可逆。图必须显示“漏点发生在哪一步”，而不是渲染速度感。
- **关键机制/状态/字段**：失败模式清单（自述完成、假测试、越界写、不可逆泄漏、无限循环、范围蔓延）；每种失败对应的后续章节编号。
- **反例**：在系统提示词里加一句“请诚实报告你的工作”。失败点在于：诚实是意愿，证据是结构；没有 harness 采集，叙述无法被反驳。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/README.md`、`docs/sancai/design/first-principles-design.md`、`docs/sancai/design/observability-design.md`、`plugins/sancai-loop-plugin/tests/pokayoke_audit.py`。
- **本章边界**：不做行业综述，不比较其他框架；只命名问题，不提出解法。
- **预估字数**：3,000–4,000。

### 02 · 第一性原理：九原则、六契约（`02-first-principles.html`）

- **本章问题**：如果从零推导一个 AITL 内核，最小完备集是什么？
- **核心论证**：九条原则不是口号，每条都能映射到一个机制：不可信 worker 对应“executor 无审批权”，权威有界对应 Intent + token，独立验证对应 fresh verifier，不可逆优先对应人类 token。把这些机制压到最小，得到六个契约：Intent、Work Order、Capability、Evidence、Verdict、Decision。六个契约再由三个平面承载：L3 权威、L2 控制、L1 执行。九不变量是防呆骨架；任何新功能如果破坏其中一条，就不应进入内核。
- **主图**：**原则 → 机制 → 契约 → 平面**的四列收敛图。每一行让读者看到“删掉这条原则会打开哪个缺口”。图必须包含至少一条“被否决的候选”（例如多 Agent 并行、信任账本），说明它为什么不是内核。
- **关键机制/状态/字段**：P1–P9；六契约及各自产物；I1–I9；决策阶梯 L0–L5；MVP 内核与非内核清单。
- **反例**：把“多 Agent 并行”或“信任账本”当作第一性原理。失败点在于：它们优化吞吐或精度，却没有回答“谁授权、凭什么算完成”。
- **代码/文档坐标**：`docs/sancai/design/first-principles-design.md`、`plugins/sancai-loop-plugin/README.md`、`plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`、`plugins/sancai-loop-plugin/references/design-principles.md`、`plugins/sancai-loop-plugin/references/agent-onboarding.md`。
- **本章边界**：不展开生命周期与时序（第 4 章）；不展开证据字段与门禁顺序（第 3、8 章）。
- **预估字数**：3,500–4,500。

### 03 · 信任模型：证据、独立性、能力（`03-trust-model.html`）

- **本章问题**：什么样的证据才配叫证据？什么样的独立才够独立？
- **核心论证**：信任必须按动作类授予，不能按模型身份授予。证据要成立，必须由被委托方之外的 harness 采集，能哈希、能绑定到具体 intent、claim 与 diff，并且在收集后不可改。独立性不是密码学保证，而是上下文与信息隔离：fresh context、read-only、看不到 executor 的叙述。能力表把“允许”变成可执行分类；表外动作默认留下 info 提醒，`SANCAI_STRICT=1` 才拒绝。最后必须诚实列出残余风险：同用户 Agent 仍可能越权、插件不是沙箱、构建命令本身执行仓库代码。
- **主图**：**证据链与绑定物**。intent → claim → evidence → verdict → gate 五个节点，每条边标注绑定物（hash、token、context-id、policy_sha），图的下方用虚线标出“仍未证明的缝”。图必须证明“链条越完整，可争辩的空间越小”，而不是画一个闭环。
- **关键机制/状态/字段**：证据字段 `exit_code`/`output_sha`/`diff_sha`/`artifacts`；verifier 独立性四条件；capability 判定四条件；fail-closed；残余风险清单。
- **反例**：同一个会话里让 executor 自查，再让同一个模型“用审慎的语气”写一段 review。失败点在于：上下文相同、信息相同、激励相同，独立性为零。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/verification-standard.md`、`plugins/sancai-loop-plugin/references/capability-table.md`、`plugins/sancai-loop-plugin/scripts/sancai_cards.py`、`plugins/sancai-loop-plugin/scripts/sancai_verdict.py`、`plugins/sancai-loop-plugin/scripts/sancai_gate.py`、`plugins/sancai-loop-plugin/README.md`。
- **本章边界**：不讲 G0/G3 的逐步执行顺序（第 8 章）；不讲 hook 的具体拦截实现（第 14 章）。
- **预估字数**：3,000–4,000。

### 04 · 三平面、四环与 Run 生命周期（`04-architecture.html`）

- **本章问题**：一次 Run 到底经历哪些状态？为什么需要 `integrating` 和 `accepted` 这两个额外的点？
- **核心论证**：状态机是全书骨架。`planning` 是人写意图的窗口；`executing` 是唯一的写代码阶段；`integrating` 安放 Run 级证据；`reviewing` 是人做决定的窗口；`accepted` 是账本提交点。把 `integrating` 合并进 `reviewing`，会让“切片都过了、组合还没验”这件事无处安放；把 `accepted` 当成“reviewing 的自然结果”，会丢掉单次提交与崩溃恢复。没有 `integration_policy`、或 `integration_policy.required=false` 的 run 可以直接进入 `reviewing`；只有 `required=true` 才强制经过 `integrating`。这是兼容路径，不是推荐路径。`abandoned` 是一等终态。
- **主图**：**完整 Run 状态机**，包含 `planning → executing → integrating → reviewing → accepted`、两条回退边（G0-R 失败回 `executing`、H3 拒绝回 `executing`）、以及 `abandoned`。每条边标注“进入条件/所需证据”。图必须让读者看出“多出来的两个状态各自解决了哪个失败”。
- **关键机制/状态/字段**：run 状态与 WO 状态；四个环（Intent、Execution、Verification、Escalation）；三平面在状态机上的位置；active 指针；`WO-INT-*` 的位置。
- **反例**：把所有 WO 都 verified 后直接 `accept`，跳过 Run 级检查。失败点在于：单模块测试全绿，跨模块接口仍可能断裂，而 H3 看到的只是切片证据。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/README.md`、`plugins/sancai-loop-plugin/scripts/sancai_state.py`、`plugins/sancai-loop-plugin/scripts/sancai_paths.py`、`docs/sancai/design/first-principles-design.md`、`docs/sancai/design/run-closeout-design.md`、`plugins/sancai-loop-plugin/references/integration-gate.md`。
- **本章边界**：不展开 Intent、WO、证据契约的内部字段（第 5–10 章）；不重复第 2 章的原则推导。
- **预估字数**：3,000–4,000。

### 05 · H1 Intent：把意图变成合同（`05-intent.html`）

- **本章问题**：一份“意图”要写到什么程度，才配被人签署？
- **核心论证**：Intent 不是愿望清单，而是可执行合同。它必须写明目标、非目标、可执行的验收条件、风险与不可逆动作、预算，以及测试、变更、集成三类策略。H1 是澄清循环：先评估仓库与需求，再提出候选方案，用人类问题解决歧义，最后才生成卡片请求签署。歧义要么被解决，要么被显式延期；不能让 Agent 自问自答把它标成 resolved。签署前必须确认工作区干净并建立分支，因为人签的是快照，不是浮动意图。
- **主图**：**H1 流水线**：`assess → candidates → AskUserQuestion → resolutions → intent draft → card → record-intent → sign → branch`，并画出 fail-closed 分支（歧义未解、风险未知、工作区脏）。图必须证明“签署发生在一串可检查的前置条件之后”，而不是一个确认弹窗。
- **关键机制/状态/字段**：intent 字段组（goal、non_goals、acceptance、hidden_checks、risk_tier、irreversible_actions、budget、test_policy、change_policy、integration_policy、science、requirements）；AC 类型与 manual 比例上限；intent revision 与快照；clean tree 检查。
- **反例**：把验收条件写成“系统稳定运行”。失败点在于：G0 无法执行、G3 无法映射、H3 无法判断，整条证据链从第一行就断了。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/commands/sancai.md`、`plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`、`plugins/sancai-loop-plugin/references/intent-alignment.md`、`plugins/sancai-loop-plugin/references/pm-role.md`、`plugins/sancai-loop-plugin/scripts/sancai_intent.py`、`plugins/sancai-loop-plugin/scripts/sancai_cards.py`、`plugins/sancai-loop-plugin/scripts/sancai_state.py`。
- **本章边界**：需求账本只讲到“选中 REQ 并快照进 intent”，冻结与发布归第 10 章；测试与变更策略只讲字段含义，分类与冻结归第 9 章。
- **预估字数**：4,000–5,000。

### 06 · Work Order：最小授权单元（`06-work-order.html`）

- **本章问题**：为什么一个 Work Order 必须是可授权的最小单元，而不是一个任务标题？
- **核心论证**：WO 是范围的载体。`owned_files` 决定可写边界；`req` 把工作绑定到需求；`kind` 区分实现与集成返工；顺序由串行 claim 与 `owned_files` 不重叠保证，而不是 `depends_on`。串行 claim 保证单写者，避免两个 Agent 同时改同一片代码。`add-wo` 会提醒越界路径与重叠写域，默认允许继续，strict 才拒绝。Claim 是授权事实，不是礼貌通知：没有 claim 时写入会留下 caution 提醒，strict 下立即失去写权限。MVP 不使用 worktree，这是明确的取舍，不是遗漏。
- **主图**：**WO 生命周期 + 写作用域**。上半部分是 `pending → in_progress → for_review → verified / changes_requested / blocked`；下半部分用一块“owned_files 区域”与周围“只读区域”显示写边界。图必须让读者看到“claim 转移的是所有权，不是任务状态标签”。
- **关键机制/状态/字段**：WO 字段（id、req、kind、owned_files、reversible、blast_radius）；当前没有 `depends_on`、也没有 WO 级 `acceptance`，验收由 `intent.acceptance[]` 承担；claim 与 attempt 消耗；`add-wo` 校验；`WO-INT-*` 的 `req: null` 语义。
- **反例**：开一个 `owned_files: ["src/**"]` 的巨型 WO，或者让两个 WO 的写域重叠。失败点在于：评审无法定位、回滚无法切片、claim 的互斥失去意义。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/scripts/sancai_state.py`、`plugins/sancai-loop-plugin/README.md`、`plugins/sancai-loop-plugin/references/execution-discipline.md`、`plugins/sancai-loop-plugin/references/agent-onboarding.md`、`plugins/sancai-loop-plugin/references/capability-table.md`、`plugins/sancai-loop-plugin/references/integration-gate.md`。
- **本章边界**：不讲 executor 如何读、改、测（第 7 章）；不讲 G0/G3 如何判定（第 8 章）。
- **预估字数**：3,000–4,000。

### 07 · L1 执行：在护栏内迭代（`07-execution.html`）

- **本章问题**：在一个已经限定写域和预算的 WO 里，executor 应如何迭代而不越界？
- **核心论证**：executor 的循环是读、计划、修改、测试、修复。护栏有三层：写域（只能碰 `owned_files`）、工具（capability 表）、证据（只能由 harness 写）。它可以在同一个 WO 内复用会话，因为实现与测试上下文需要连续；但不能跨 WO 复用，否则上一个任务的假设会污染下一个。进度更新是给人看的运行信号，不是完成声明；是否完成由 G0/G3 决定。遇到失败要先分类，不能直接改期望。
- **主图**：**执行环 + 三面墙**。环形箭头表示迭代；三面墙分别标“写域”“工具”“证据所有权”。图必须显示 executor 能看见证据但不能改，能跑测试但不能改判定。
- **关键机制/状态/字段**：executor 步骤；session 复用规则；G0 前自检；失败分类入口；progress-updates 协议；handoff 产物。
- **反例**：测试失败后直接把断言改宽，或把 golden 文件更新成当前输出。失败点在于：测试从“行为约束”退化为“当前实现的快照”，回归被永久隐藏。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/agents/sancai-executor.md`、`plugins/sancai-loop-plugin/references/execution-discipline.md`、`plugins/sancai-loop-plugin/references/progress-updates.md`、`plugins/sancai-loop-plugin/references/coding-standards.md`、`plugins/sancai-loop-plugin/references/agent-onboarding.md`、`plugins/sancai-loop-plugin/scripts/sancai_hook.py`。
- **本章边界**：不解释 G0/G3 的具体检查项（第 8 章）；不展开 EC/oracle 的完整协议（第 9 章）。
- **预估字数**：3,000–4,000。

### 08 · G0/G3：让证据先于结论（`08-verification.html`）

- **本章问题**：为什么“证据先于结论”需要两道门，而不是一次 review？
- **核心论证**：G0 是提交前的检查与证据采集门，所有权在 harness；G3 是独立判断门，所有权在一个全新的 verifier。两道门回答不同问题：G0 问“该采的证据齐了吗、测试真的跑了吗”，G3 问“这些证据真的满足 AC 吗、有没有被削弱”。verifier 只拿到 evidence、AC、diff 与标准，不读 executor 的报告；它用 verdict 记录判断，可选地附 token 作为审计凭据，gate 再把 evidence 与 verdict 合成状态。缺证据不是“待补”，而是 `G0` 的 fail closed；默认 advisory 模式只把门禁之外的角色与流程偏离降为提醒。Gate 是状态写入口，不是第三个评审意见。
- **主图**：**两门流水线 + 绑定关系**。G0 与 G3 之间画 evidence 的哈希与 frozen manifest；G3 侧画 fresh context、verifier token、attestation；末尾画 gate 的三种结果与三条失败分支。图必须证明“判定权与执行权分离”发生在哪一步。
- **关键机制/状态/字段**：G0 检查清单；evidence schema；G3 检查项（AC 映射、exit code、negative invariant、hash、test weakening、`owned_files`）；verdict schema/token/attestation；gate 优先级。
- **反例**：verifier 复用 executor 的会话，或读 executor 的总结再写 verdict。失败点在于：它看到的是被解释过的事实，而不是事实本身。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/verification-standard.md`、`plugins/sancai-loop-plugin/agents/sancai-verifier.md`、`plugins/sancai-loop-plugin/scripts/sancai_check_ac.py`、`plugins/sancai-loop-plugin/scripts/sancai_verdict.py`、`plugins/sancai-loop-plugin/scripts/sancai_gate.py`、`plugins/sancai-loop-plugin/scripts/sancai_capability.py`。
- **本章边界**：Expected Change 的分类与冻结归第 9 章；Run 级集成与 H3 归第 10 章。
- **预估字数**：4,000–5,000。

### 09 · 测试治理：Expected Change 与 Oracle（`09-test-governance.html`）

- **本章问题**：当一条历史测试失败时，怎么判断是代码错了、测试错了，还是行为本来就该变？
- **核心论证**：失败是问题，不是指令。必须先分类：代码错就改代码；oracle 错也要提交 `oracle_fix` EC（第三种 EC type，与 `behavior_change`、`corpus_rebaseline` 并列），并在 EC 中给出正确性证明；行为有意改变就提交 `behavior_change`；语料/标签改变就做 `corpus_rebaseline` 并触发科学审计；未知就阻断。EC 必须在跑测试前冻结，G3 比对 live draft 与 frozen manifest，防止“先跑再补”。`affected_cases` 是计算出来的，不是自报的。oracle 类型（exact/semantic/property/statistical/human）决定证据强度。最终由 H3 接受新基线，executor 无权批准自己的 EC。
- **主图**：**失败分类决策树 + 冻结时间轴**。树的分支对应五种处置；时间轴标出 `propose → freeze → run → classify → G3 → H3`，用一条竖线表示“冻结之后不能改”。图必须让读者看到“改期望”只是其中一条分支，而且是最受约束的一条。
- **关键机制/状态/字段**：`test_policy`/`change_policy`；EC schema；freeze manifest；G0 分类表（integrity violation、stale expectation、regression、coverage failure）；science 路由。
- **反例**：测试失败后直接更新 golden，然后说“行为变了”。失败点在于：没有 oracle 依据、没有影响范围、没有独立判断，等同于删除回归保护。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/expected-change.md`、`docs/sancai/design/test-governance-design.md`、`plugins/sancai-loop-plugin/scripts/sancai_change.py`、`plugins/sancai-loop-plugin/scripts/sancai_tests.py`、`plugins/sancai-loop-plugin/scripts/sancai_check_ac.py`、`plugins/sancai-loop-plugin/scripts/sancai_gate.py`。
- **本章边界**：不讲 Run 级集成（第 10 章）；不写通用测试写作教程，只讲治理。
- **预估字数**：4,000–5,000。

### 10 · G0-R 与 H3 Closeout（`10-integration-closeout.html`）

- **本章问题**：每个 WO 都过了 G3，为什么整个 Run 仍可能不可接受？
- **核心论证**：切片正确不等于组合正确。G0-R 用 Run 级命令与 worktree 不变性证明组合仍然工作：命令必须退出 0、不能超时、执行前后 worktree 哈希必须一致。`integration_policy` 可选；没有 policy 或 `required=false` 都直接进入 `reviewing`，只有 `required=true` 才强制 `integrating`。一旦声明，证据就与 policy 哈希、intent revision、WO 状态、HEAD、worktree 内容绑定，不能靠一句“我跑过了”通过。H3 是全部项目状态唯一的提交点：需求状态、TODO、blueprint 只在 accept 卡被消费后发布。Closeout 是一个带 journal 的事务，崩溃后按 journal 恢复，而不是重跑 accept。
- **主图**：**收口时间线 + 事务阶段**。从最后一个 WO verified 开始，分叉到“无 policy 的 legacy reviewing”与“有 policy 的 integrating”；G0-R 失败回 executing 并开 `WO-INT-*`；成功后进入 reviewing、accept、closeout journal 的各阶段。图必须显示“账本只在这里写一次”。
- **关键机制/状态/字段**：`integration_policy` 字段；G0-R evidence（`policy_sha`、`pre/post_worktree_sha`、`exit_code`、`freshness`）；`WO-INT-*`；ledger freeze 表；staging；accept 序列；resume 规则；H3 dispositions（defer/waive/ack）。
- **反例**：手写 integration evidence，或在 closeout 崩溃后重新跑 accept。失败点在于：前者让 Run 级证据失去 harness 所有权；后者可能重新分配 TODO id，破坏幂等。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/integration-gate.md`、`plugins/sancai-loop-plugin/references/closeout.md`、`plugins/sancai-loop-plugin/references/requirements-management.md`、`plugins/sancai-loop-plugin/scripts/sancai_integration.py`、`plugins/sancai-loop-plugin/scripts/sancai_closeout.py`、`plugins/sancai-loop-plugin/scripts/sancai_state.py`、`docs/sancai/design/run-closeout-design.md`。
- **本章边界**：预算与暂停归第 11 章；卡片渲染与状态对象归第 12 章。
- **预估字数**：4,000–5,000。

### 11 · Loop Control：三个参数（`11-loop-control.html`）

- **本章问题**：一个会自我修复的循环，靠什么停下来？
- **核心论证**：任何自动循环都需要硬边界，否则“再试一次”会变成无限重试。三个字段覆盖全部自动循环：`max_attempts` 限制整个 Run 的 claim→G3 次数，`max_human_rounds` 限制需要人拍板的轮次，`deadline_seconds` 给墙钟上限。per-WO 不单独分配预算，避免“每个 WO 都很努力”把总预算吃光。无进展检测用状态指纹，而不是重复次数；相同指纹累积到阈值就暂停。预算耗尽不是异常，而是 `paused` 状态：默认模式写入仍可继续但记录 caution，strict 下写操作被拒绝；`budget-grant`、`abandon`、`accept` 与只读 `status`/`card`/`timeline` 在两种模式下都可用；没有 `report` 动作。恢复只追加 grant，不改已签 intent。
- **主图**：**四层嵌套循环 + 三个预算闸门**。Run、WO attempt、human、subagent/stop lease 四层，各自标出消耗哪个预算、耗尽后落到哪个状态。图必须证明“暂停是一个受控状态，不是崩溃”。
- **关键机制/状态/字段**：三字段与默认值；派生规则（per-WO cap、no-progress cap）；fingerprint 组成；paused 判定；`budget-grant`。
- **反例**：新增第四个预算字段却不接入 gate；或者预算耗尽后让 Agent 自己执行 `budget-grant`。失败点在于：前者是装饰性配置，后者把刹车交给被约束者。
- **代码/文档坐标**：`docs/sancai/design/loop-control-design.md`、`plugins/sancai-loop-plugin/scripts/sancai_control.py`、`plugins/sancai-loop-plugin/scripts/sancai_state.py`、`plugins/sancai-loop-plugin/scripts/sancai_gate.py`、`plugins/sancai-loop-plugin/scripts/sancai_hook.py`、`plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`。
- **本章边界**：状态如何被观察归第 12 章；失败模式分类归第 16 章。
- **预估字数**：3,000–4,000。

### 12 · 可观测性：状态、动作、卡片（`12-observability.html`）

- **本章问题**：人和 Agent 如何在任何时候都知道“现在在哪、下一步是什么、谁能做什么”？
- **核心论证**：状态必须由脚本生成，不能由模型叙述。`SancaiStatus` 是唯一状态对象，`state` 来自 `run.json`，`next` 由状态机、claim 与 escalation 计算，`allowed/forbidden` 是观察层提示而非授权。三种模式覆盖三类观察者：push 把一行状态推给 Agent，pull 让人和 Agent 主动查询，post-hoc 让审计者读事件时间线。`next.action` 让 `wait` 变得可执行：它必须带 `reason` 与 `check`。卡片是人的唯一决策界面，必须绑定 run、动作与快照。`graph.json` 是读模型，永远不授权状态。
- **主图**：**三类观察者 × 三种模式矩阵 + 状态对象解剖**。矩阵说明谁在什么时机看什么；解剖图说明字段来源与“不可由模型写”的字段。图必须证明“状态行不是授权，卡片不是第二事实源”。
- **关键机制/状态/字段**：`SancaiStatus` 字段；`next.action` 至少十值（start/approve/accept/dispatch/wait/none/budget-grant/integration/integration-failed/review）；`allowed/forbidden` 矩阵；`active` 由 `status_object()` 注入（不是 `position()` 字段）；`progress_detail.verified`；卡片类型与绑定；timeline。
- **反例**：模型凭对话记忆说“已经完成 3/5”，或把状态行里的 `allowed` 当成权限。失败点在于：前者是叙述，后者是提示；真正的强制在 capability 与 gate。
- **代码/文档坐标**：`docs/sancai/design/observability-design.md`、`plugins/sancai-loop-plugin/scripts/sancai_graph.py`、`plugins/sancai-loop-plugin/scripts/sancai_card.py`、`plugins/sancai-loop-plugin/scripts/sancai_cards.py`、`plugins/sancai-loop-plugin/scripts/sancai_hook.py`、`plugins/sancai-loop-plugin/README.md`。
- **本章边界**：角色拓扑与会话策略归第 13 章；hook 的强制逻辑归第 14 章。
- **预估字数**：3,500–4,500。

### 13 · 角色与协作：星形拓扑（`13-roles.html`）

- **本章问题**：多个角色协作时，如何避免“多 Agent 互相背书”？
- **核心论证**：Sancai 采用星形拓扑：PM 是主会话与协调者，负责意图、派发、门禁编排与升级，但不写业务代码、不写证据、不替人验收。每个角色有唯一 lane 与产物：explorer 给事实，design-critic 给取舍，researcher 给外部证据，executor 写代码，verifier 判证据，science-auditor 判科学主张。协作的第一原则是“文件胜于上下文”：上游结论必须落盘，下游读文件，不读 PM 的记忆。第二原则是会话新鲜度：verifier 与 auditor 每次全新，executor 只在同一 WO 内复用，研究角色只在一个 H1 任务内复用。子代理不递归派生。
- **主图**：**星形拓扑 + 会话生命周期**。中心是 PM，外围六个角色；每个角色旁标 lane、产物、session 策略（复用/全新）。图必须让读者一眼看出“谁的判断不能被复用污染”。
- **关键机制/状态/字段**：六角色职责；PM 的 owns / must-not；session policy 表；spawn prompt 必含字段；输出契约（verdict/artifacts/findings/open_questions/next_action）。
- **反例**：把 verifier 作为 teammate 复用会话，或让 executor 会话直接转去验证。失败点在于：上下文里已经含有实现者的假设与辩解，独立性名存实亡。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/pm-role.md`、`plugins/sancai-loop-plugin/references/agent-onboarding.md`、`plugins/sancai-loop-plugin/agents/sancai-executor.md`、`plugins/sancai-loop-plugin/agents/sancai-verifier.md`、`plugins/sancai-loop-plugin/agents/sancai-explorer.md`、`plugins/sancai-loop-plugin/agents/sancai-design-critic.md`、`plugins/sancai-loop-plugin/agents/sancai-researcher.md`、`plugins/sancai-loop-plugin/agents/sancai-science-auditor.md`。
- **本章边界**：能力表与 hook 强制归第 14 章；science 检测的算法细节只讲到角色路由。
- **预估字数**：3,000–4,000。

### 14 · 安全边界：Hooks 与能力表（`14-security.html`）

- **本章问题**：当 Agent 不遵守规则时，什么在真正阻止它？
- **核心论证**：架构大于提示。规则写在 `CLAUDE.md` 里只是建议；写在 hook 与 capability table 里，默认是可见的提醒，`SANCAI_STRICT=1` 才是执行。每一次工具调用先经过 hook，再经过 capability 分类：表外工具默认 info，`Write`/`Edit` 越界默认 caution，`Bash` 元字符按风险给 caution/strong，不可逆动作给 strong 并可附可选 token。strict 模式下才恢复“表外工具拒绝、`Write` 必须落在 active claim 的 `owned_files`、`Bash` 必须通过 argv 级允许策略、不可逆动作必须一次性令牌”。最后必须写明边界：插件不是沙箱；同一用户下的 Agent 仍可能绕过未包装的行为；构建与测试命令本身执行仓库代码；hook 异常在默认模式下是可见缺口，在 strict 模式下是已知的 fail-open 风险。
- **主图**：**一次工具调用的判定路径**。从请求进入 hook，到 capability 判定，到 deny/ask/allow，再到不可逆动作的 token 与人类提示；图底部画一条“沙箱边界”，标出哪些风险在插件之外。图必须证明“允许是一个谓词，不是一个身份”。
- **关键机制/状态/字段**：capability 判定四条件；`allowed_commands`；token 绑定与单次使用；hook 五类事件；fail-closed；已知绕过与残余风险。
- **反例**：只写一条“不要修改测试”的提示词；或者把 `bash -c` 加进允许策略。失败点在于：前者没有执行点，后者把整个命令语言重新打开。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/capability-table.md`、`plugins/sancai-loop-plugin/scripts/sancai_capability.py`、`plugins/sancai-loop-plugin/scripts/sancai_hook.py`、`plugins/sancai-loop-plugin/hooks/hooks.json`、`plugins/sancai-loop-plugin/scripts/sancai_decide.py`、`plugins/sancai-loop-plugin/scripts/sancai_cards.py`、`plugins/sancai-loop-plugin/README.md`。
- **本章边界**：不是渗透测试指南；不提供 OS 沙箱配置教程，只给出边界声明与残余风险。
- **预估字数**：3,500–4,500。

### 15 · 运行一个 Run（`15-operations.html`）

- **本章问题**：一个操作者实际要敲哪些命令？遇到卡点怎么处理？
- **核心论证**：人只需要五个入口：`start`、`approve`、`accept`、`status`、`abandon`。H1 之后，内部循环（add-wo、claim、executor、G0、G3、gate）由 PM 与 harness 自动推进，人不需要手敲 `run` 或 `check`。卡点只有三类：意图歧义、不可逆动作、验收决定；其余都是状态查询。操作者的第一原则是“先读状态，再猜原因”：`status` 给出 state、claim、progress 与 next action。异常路径也要写清：预算耗尽用 `budget-grant`，closeout 崩溃用 `closeout status/resume`，放弃用 `abandon`。任何情况下都不要手改 `run.json`。
- **主图**：**操作者旅程图**。五个命令、三个决策点、两条异常路径（paused、closeout crash）。图必须让读者看出“人只在决策点出现，其余时间是读状态”。
- **关键机制/状态/字段**：命令序列；每步的成功/失败信号；常见错误与修复；不得手改状态文件；恢复入口。
- **反例**：人手动执行内部 `run`/`check`，或者在崩溃后重跑 `accept`。失败点在于：前者绕过 harness 的证据所有权，后者破坏 closeout 的幂等。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/commands/sancai.md`、`plugins/sancai-loop-plugin/README.md`、`plugins/sancai-loop-plugin/scripts/sancai_card.py`、`plugins/sancai-loop-plugin/scripts/sancai_closeout.py`、`plugins/sancai-loop-plugin/scripts/sancai_decide.py`、`plugins/sancai-loop-plugin/evals/`。
- **本章边界**：不重复机制论证；每个机制只给一句回指，详细内容链接到对应章节。
- **预估字数**：3,500–4,500。

### 16 · 失败模式、反模式与限制（`16-failure-modes.html`）

- **本章问题**：这套系统会在哪里失效？哪些任务根本不该用它？
- **核心论证**：每个失败模式都应映射到一个机制和一个残余缺口。机制降低概率，不等于消除风险：假完成被证据链压缩，但证据本身仍可能被伪造；越界写被 `owned_files` 限制，但同用户进程仍可能绕过工具；无限循环被三预算截断，但预算耗尽后仍需人恢复。诚实的边界比承诺更有用。还要列出不适用场景：探索性研究、一次性脚本、需要毫秒级反馈的任务、没有可执行 AC 的任务、执行敌对代码。最后区分“MVP 限制”与“设计缺陷”，避免把未实现说成不可能。
- **主图**：**失败模式矩阵**。列为“失败 → 对应机制 → 残余风险 → 检测信号”；用三档标记覆盖程度（已覆盖/部分覆盖/不覆盖）。图必须让读者看到“绿色不是零风险”。
- **关键机制/状态/字段**：失败分类（假完成、证据伪造、越界、无限循环、范围蔓延、账本漂移）；不适用清单；残余信任边界；MVP 限制。
- **反例**：宣称“Sancai 能防止 Agent 越权”。失败点在于：它只能约束被工具包装的行为，且默认同一用户信任边界。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/README.md`、`docs/sancai/design/first-principles-design.md`、`docs/sancai/design/observability-design.md`、`plugins/sancai-loop-plugin/tests/pokayoke_audit.py`、`plugins/sancai-loop-plugin/references/capability-table.md`、`plugins/sancai-loop-plugin/evals/`。
- **本章边界**：不讲如何扩展（第 17 章）；不讲 eval 设计（第 18 章）。
- **预估字数**：3,500–4,500。

### 17 · 演进：扩展 Policy、Role、Gate（`17-evolution.html`）

- **本章问题**：想加一个新 policy、新角色或新门禁时，怎样不破坏已有契约？
- **核心论证**：扩展点是契约，不是功能列表。新增 policy 必须回答三个问题：G0 采什么证据、G3 检查什么、H3 接受什么；并且必须定义 legacy 行为，保证旧 intent 不被改义。新增角色必须有唯一 lane、明确产物、session 策略与输出契约，否则它会变成第二个 PM。新增 gate 必须有证据 schema、失败分支与回退路径，否则它只是一个更长的检查清单。兼容性优先于新能力：旧字段不重解释，旧证据哈希不因新字段而变化。所有“未来”必须标注为设计意图。
- **主图**：**扩展决策树**。三条分支（policy / role / gate），每条带兼容性检查项与失败回退。图必须证明“扩展的第一步是找落点，不是写代码”。
- **关键机制/状态/字段**：legacy intent 字节兼容；policy 的三个落点；role 卡模板；gate 证据要求；schema version 与迁移。
- **反例**：新增字段后改变了旧 run 的 evidence hash；或新增一个“第二 verifier”但复用原会话。失败点在于：前者破坏历史可重放，后者破坏独立性。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/expected-change.md`、`plugins/sancai-loop-plugin/references/integration-gate.md`、`plugins/sancai-loop-plugin/references/closeout.md`、`plugins/sancai-loop-plugin/references/agent-onboarding.md`、`plugins/sancai-loop-plugin/references/data-model-standard.md`、`plugins/sancai-loop-plugin/references/documentation-standard.md`、`plugins/sancai-loop-plugin/references/git-workflow.md`。
- **本章边界**：不承诺路线图；所有未实现内容必须标注“设计意图/未来演进”。
- **预估字数**：3,000–4,000。

### 18 · 评估：没有 Eval 就没有自治（`18-evaluation.html`）

- **本章问题**：怎样证明这套循环真的比“人盯着 Agent”更好，而不是一次成功演示？
- **核心论证**：单元测试证明代码，行为 eval 证明循环。Eval 必须固定模型与预算、可重复、有明确失败判据，否则它只是 demo。评测对象不是“Agent 聪明不聪明”，而是循环的合同是否成立：假完成率、越界率、证据完整率、人类轮次、恢复成功率。每次真实失败都应固化成用例；每次新增 policy 或 gate 都应先有回归用例。最后要区分“能力提升”与“流程可靠”：前者可能来自模型，后者只能来自控制面。没有 eval，自治就只是信心。
- **主图**：**三层证据金字塔**。底层 unit，中层 adversarial audit，顶层 behavior eval；每层标注“能证明什么/不能证明什么”。图必须证明“越往上越接近真实循环，但越贵、越难重复”。
- **关键机制/状态/字段**：eval 结构；固定模型与 max turns；grader 类型；指标（成功率、人类轮次、假完成率、恢复率）；回归门禁。
- **反例**：用一次顺利的 demo 证明“可以放心自治”；或换模型后不重跑 eval。失败点在于：样本量为一，且变量未控制。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/evals/`、`docs/sancai/eval/phase-minus-1-eval.md`、`plugins/sancai-loop-plugin/tests/pokayoke_audit.py`、`plugins/sancai-loop-plugin/README.md`、`plugins/sancai-loop-plugin/references/verification-standard.md`。
- **本章边界**：不做模型排行榜；不声称统计显著性；不替代第 16 章的失败分类。
- **预估字数**：3,000–4,000。

### 附录 A · Schema 速查（`appendix-a-schema.html`）

- **本章问题**：读者要查一个字段时，去哪里看？
- **核心论证**：Schema 是契约的可检查形态。每个对象给出最小必填、关键可选、谁写、谁读、版本策略。附录以表格为主，不重复正文论证；每个对象后用一句话指出“这个字段防的是哪种失败”。
- **主图**：**对象关系图**：intent → run → WO → evidence → verdict → gate → closeout → project ledger，标注每个对象的写入者。
- **关键机制/状态/字段**：intent、run、WO、evidence、verdict、EC、integration evidence、closeout plan/journal、project ledger。`executor_context_id` 仅由 `init` 写入；`reversible`/`blast_radius` 只是 WO 声明字段，不参与 capability 的写入判定。
- **反例**：把示例 JSON 当 schema；漏掉可选字段的兼容语义。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/scripts/sancai_intent.py`、`plugins/sancai-loop-plugin/scripts/sancai_state.py`、`plugins/sancai-loop-plugin/scripts/sancai_verdict.py`、`plugins/sancai-loop-plugin/scripts/sancai_change.py`、`plugins/sancai-loop-plugin/scripts/sancai_integration.py`、`plugins/sancai-loop-plugin/scripts/sancai_closeout.py`、`plugins/sancai-loop-plugin/references/`。
- **本章边界**：不解释字段背后的论证；指向对应章节。
- **预估字数**：3,000–5,000（参考密度）。

### 附录 B · 状态机与目录（`appendix-b-states.html`）

- **本章问题**：状态和目录到底长什么样？
- **核心论证**：状态机是行为的索引；目录是权限的物理边界。给出 run 与 WO 的转移表、禁止转移、终态语义，以及 `.sancai` 目录树中每个区域的读写者。读者应能用这张表判断“某条命令在当前状态是否合法”。
- **主图**：**Run + WO 状态机合并图**，配一张带读写者标注的目录树。
- **关键机制/状态/字段**：转移表；终态；active 指针；`.sancai/runs/<run>/{L3-intent,L2-harness,L1-code,audit}`；文件所有权。
- **反例**：手改 `run.json` 越过转移；把 L1 当成可写证据区。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/scripts/sancai_paths.py`、`plugins/sancai-loop-plugin/scripts/sancai_state.py`、`plugins/sancai-loop-plugin/scripts/sancai_control.py`、`plugins/sancai-loop-plugin/references/closeout.md`。
- **本章边界**：不重复章节论证；只做索引与速查。
- **预估字数**：3,000–4,500。

### 附录 C · 命令与脚本（`appendix-c-commands.html`）

- **本章问题**：我现在该敲哪条命令？
- **核心论证**：命令按角色与阶段分组，并标注 agent-allowed / human-only / internal。每条命令给出前置状态、关键参数、成功信号与常见失败。读者不需要读脚本就能判断“这一步该谁做”。
- **主图**：**命令地图**（阶段 × 角色），标出人类入口与内部命令的分界。
- **关键机制/状态/字段**：命令表；参数；前置条件；常用组合；禁止手改的文件。
- **反例**：让 Agent 跑 human-only 命令；在错误状态跑 `accept`。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/commands/sancai.md`、`plugins/sancai-loop-plugin/scripts/`、`plugins/sancai-loop-plugin/README.md`。
- **本章边界**：不解释机制；机制指向正文。
- **预估字数**：3,000–5,000（参考密度）。

### 附录 D · 术语表（`appendix-d-glossary.html`）

- **本章问题**：同一个词在书里到底指什么？
- **核心论证**：术语表是全书一致性的锚。每个词给中文、英文、一句话定义、首次出现章节、常见误用。术语按四簇组织：契约、门禁与证据、状态与循环、角色与安全。
- **主图**：**术语关系图**，四簇之间用边表示“依赖/判定/授权”关系。
- **关键机制/状态/字段**：40–60 个核心术语，以 `STYLE-GUIDE.md` 的术语表为基线。
- **反例**：把 gate 与 verdict 混用；把 claim 当锁；把 evidence 当总结。
- **代码/文档坐标**：`plugins/sancai-loop-plugin/references/`、`plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md`、各章节文件。
- **本章边界**：不写成长篇解释；每个词最多三句。
- **预估字数**：2,500–4,000。

### 附录 E · 设计文档考古（`appendix-e-archaeology.html`）

- **本章问题**：`docs/sancai/design/` 下哪些文档还能信，哪些只是历史层？
- **核心论证**：设计文档有地层。必须标注每份文档的状态：解释当前实现、设计意图、已被取代、仅历史参考。冲突时以当前代码与 `references/` 为准。附录给出阅读顺序、已知冲突清单与考古方法，防止作者把旧结构写进正文。
- **主图**：**文档地层图**：时间轴 + 状态标签 + 与当前实现的差异箭头。
- **关键机制/状态/字段**：文档清单与状态；已知冲突（如旧文档的 G0–G4 与当前 G0/G3；v0.11 设计中未落地的字段；“四触发器”措辞与当前 escalation 类型的差异）；裁决规则“current code wins”。
- **反例**：拿 `loop-design.md` 里的 G0–G4 当当前实现；把 `v0.11-reliability-design.md` 的字段当成已实现。
- **代码/文档坐标**：`docs/sancai/design/loop-design.md`、`docs/sancai/design/first-principles-design.md`、`docs/sancai/design/v0.11-reliability-design.md`、`docs/sancai/design/loop-control-design.md`、`docs/sancai/design/observability-design.md`、`docs/sancai/design/test-governance-design.md`、`docs/sancai/design/run-closeout-design.md`、`docs/sancai/eval/phase-minus-1-eval.md`。
- **本章边界**：不重写设计文档；只做索引、状态标注与冲突裁决。
- **预估字数**：2,500–4,000。

---

## 6. 重叠风险与仲裁

| 风险对 | 风险描述 | 仲裁规则 |
|---|---|---|
| 04 / 05–10 | 第 4 章讲状态机时容易把每个状态的内部机制讲完 | 04 只讲“状态之间怎么走、每条边要什么证据”；05–10 讲“状态内部发生什么” |
| 05 / 10 | 需求账本在 H1 被选中，在 closeout 被发布，容易两边都讲 | 05 只讲“选中 REQ 并快照进 intent”；冻结、staging、发布全部归 10 |
| 05 / 09 | H1 声明 `test_policy`/`change_policy`，第 9 章又讲这两个字段 | 05 只讲字段含义与签署责任；09 讲分类、冻结与判定 |
| 06 / 07 | WO 的写域与 executor 的写行为容易混 | 06 讲“授权边界如何划定”；07 讲“边界内如何迭代” |
| 07 / 08 | executor 自检与 G0 检查项高度相似 | 07 讲“提交前自检为什么存在”；08 讲“harness 如何采集与判定”；07 不复述检查清单 |
| 08 / 09 | G0 会分类测试失败，第 9 章也讲分类 | 08 只给分类结果如何进入 evidence；09 给分类决策树与 EC 协议 |
| 08 / 10 | G3 与 G0-R 都是“门”，容易写成同一层 | 08 讲 WO 级证据与判定；10 讲 Run 级组合证据与账本提交 |
| 09 / 10 | EC 的新基线由 H3 接受，closeout 也由 H3 执行 | 09 讲“EC 如何被判定”；10 讲“H3 如何一次性接受并发布” |
| 10 / 11 | closeout 与 paused 都可能中止 Run | 10 讲正常收口与崩溃恢复；11 讲预算耗尽导致的 paused 与 grant |
| 11 / 12 | 预算状态需要被观察，状态对象也包含预算 | 11 讲“何时暂停、如何恢复”；12 讲“如何看见、next 是什么”；12 不重复派生规则 |
| 12 / 13 | 卡片由人看，角色也涉及人 | 12 讲“状态对象与卡片长什么样”；13 讲“谁有资格产生/消费哪类卡片” |
| 13 / 14 | 角色 lane 与 capability 限制都在讲“谁能做什么” | 13 讲组织与 session 策略；14 讲执行点的强制与 fail-closed |
| 14 / 16 | 安全边界与失败模式都讲“防不住什么” | 14 讲“边界在哪里、为什么”；16 讲“失效后表现是什么、如何检测” |
| 15 / 全部 | 操作章容易把机制再讲一遍 | 15 只给命令序列与异常路径；每个机制一句回指 + 链接 |
| 16 / 17 | 失败模式与演进都在讲“不完美” | 16 讲现状与残余风险；17 讲扩展时如何不破坏契约 |
| 17 / 02 | 扩展会触碰不变量 | 02 定义不变量；17 只给“扩展前检查表”，不重推原则 |
| 18 / 16 | 评估与失败分类都列失败 | 16 给失败分类；18 给“如何把失败变成可重复的 eval” |
| A–E / 正文 | 附录容易变成正文的复制 | 附录只做索引、表格、冲突裁决；论证留在正文 |

**统一规则**：一个概念只在“概念唯一归属”表指定的章节详细展开；其他章节第一次提到时给一句定义 + 链接，之后只用术语。

---

## 7. 字数与节奏预算

| 类型 | 单章字数 | 说明 |
|---|---|---|
| 序章 00 | 2,000–3,000 | 短，建立命题与读法 |
| 机制章 04–10 | 4,000–5,000 | 全书重心；每章至少 2 个机制小节 |
| 原理章 01–03 | 3,000–4,500 | 论证密度高，例子少而准 |
| 控制章 11–14 | 3,000–4,500 | 每章一个主机制 + 一个边界 |
| 运营章 15–18 | 3,000–4,500 | 操作与判断并重 |
| 附录 A–E | 2,500–5,000 | 参考密度，允许表格与短条目 |

全书正文目标 70,000–85,000 字（不含代码块与 SVG 文本）。任何一章超过 5,000 字，优先拆小节或删例子，不扩章。

**节奏要求**：

- 每个 `h2` 小节 300–800 字；少于 150 字的节合并。
- 连续段落不超过 5 段；第 5 段后必须出现图、表、清单或 callout。
- 每章至少 1 个反例、1 个“本章边界”、1 张主图。
- 代码块单块不超过 30 行；超过则节选并注明“节选”。

---

## 8. 写作前必须由资料编辑确认的事实

以下条目在正文中不得凭印象写。资料编辑应在 `SOURCE-NOTES.md` 中给出当前代码/文档证据；未确认前，作者必须标注“需资料编辑确认”。

1. **版本一致性**：`docs/sancai/book/index.html` 与 `assets/book.js` 写的是 `v0.13.0-rc.2`；需确认 `plugins/sancai-loop-plugin/.claude-plugin/plugin.json` 与根 `.claude-plugin/marketplace.json` 是否一致。
2. **人类判断的类型数**：设计文档使用“四类判断/四触发器”的措辞，而当前 `references/` 与命令层出现的是三类 escalation 类型（`irreversible`、`out_of_scope`、`spec_ambiguous`）。书里必须区分“四类人类判断”与“三类 escalation trigger”，不得混写。
3. **`reviewing → executing` 是否存在**：`references/integration-gate.md` 提到该转移需要失败尝试，但 README 的 run 状态机图未画出。作者在确认前不得画这条边。
4. **状态行格式与 schema 名**：设计文档写 `AITL {run} | ...` 与 `aitl.status.v1`，产品已更名 Sancai。需确认当前脚本实际输出的前缀与 `schema_version` 字符串。
5. **角色清单与 PM 身份**：当前有 6 个可派生子代理（executor、verifier、explorer、design-critic、researcher、science-auditor），PM 是主会话而非子代理。书里不得写成“七个 Agent 并行”。
6. **session 策略的强制程度**：verifier/auditor 的“fresh”是流程约束还是代码强制？teammate 模式是否允许？需给出当前 hook/脚本证据。
7. **脚本清单**：`scripts/` 下存在 `sancai_integration.py`、`sancai_closeout.py`、`sancai_tests.py`、`sancai_change.py` 等；README 的脚本表可能未完全同步。附录 C 必须以实际文件为准。
8. **`max_human_rounds` 的计数范围**：设计文档写“H2/H3/verifier-prepare”，需确认当前实现是否包含 verifier-prepare。
9. **`science` 字段与检测信号**：`intent.science` 的键名、默认值、`required` 的 fail-closed 行为，以及 `sancai_science.py detect` 的信号清单，需以代码为准。
10. **closeout 的幂等细节**：`closeout_sha` 覆盖哪些内容、accept 卡消费后的 resume 规则、TODO id 分配时机，需逐条对照 `references/closeout.md` 与 `sancai_closeout.py`。
11. **能力表的实际允许项**：`allowed_commands` 的默认前缀、哪些 harness 脚本 agent 可运行、哪些命令必须人类 token，需以 `sancai_capability.py` 为准。
12. **测试状态**：写作时仓库测试是否全绿、`pokayoke_audit.py` 的结果，需在 SOURCE-NOTES 中记录时间与命令。

---

## 9. 章节交稿验收

作者交稿前，按 `STYLE-GUIDE.md` 的“交稿前自检清单”逐项检查。主编只接受同时满足以下条件的章节：

- 七件套齐全：本章问题、设计推导、主图、机制、反例、代码坐标、本章边界。
- 主图承担论证，不是装饰；图与正文结论一致。
- 所有代码坐标真实存在；无编造行号。
- 当前实现 / 设计意图 / 未来演进三者标注清楚。
- 术语与 `STYLE-GUIDE.md` 一致；跨章链接使用真实文件名。
- 字数在预算内；移动端与打印预览无截断。

