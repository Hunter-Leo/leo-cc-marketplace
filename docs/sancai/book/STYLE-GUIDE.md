# 《Sancai Loop 设计之书》写作与制作规范（G0）

- 适用对象：五位作者、视觉编辑、文字编辑、制作编辑
- 配套文件：`OUTLINE.md`（章节契约）、`SOURCE-NOTES.md`（事实 brief）、`VISUAL-GRAMMAR.md`（图形语法）
- 优先级：事实以 `SOURCE-NOTES.md` 与当前代码为准；结构以 `OUTLINE.md` 为准；本文件约束“怎么写、怎么排版”

---

## 1. 语气与立场

### 1.1 四个必须

1. **机制优先**：先回答“哪个状态、谁执行、依据什么证据、失败落到哪”，再给结论。
2. **具体优先**：能写字段名就不写“相关配置”，能写文件名就不写“系统里”，能写命令就不写“执行一下”。
3. **可反驳**：每个强主张都要能让读者追问“证据在哪”。作者应提前给出证据或明确标注不确定。
4. **诚实边界**：当前实现是 MVP：单仓库、单写者、串行、当前 worktree、不是沙箱。不得暗示它已是生产级多租户平台。

### 1.2 三类陈述，三种写法

| 类型 | 写法 | 示例 |
|---|---|---|
| 当前实现 | 直陈 + 路径/命令 | `G0` 在跑测试前冻结 EC 草稿，冻结清单由 harness 写入 `L2-harness/expected-changes/<WO>/manifest.json`。 |
| 设计意图 | “设计意图是……”/“目标是……” | 设计意图是让同一份 intent 在任何 host 上都能重放；当前实现只覆盖 Claude Code 插件形态。 |
| 未来演进 | “尚未实现”/“后续阶段” | 独立的 `budget_exhausted` 卡片尚未实现；当前恢复入口是 `budget-grant`。 |

**禁令**：不得把设计意图写成“已经”；不得把未来演进写成“将会”（除非引用明确的路线图，而本书没有路线图）。三者混写视为 P0。

### 1.3 语言风格

- 用中文写，技术名词保留英文原形或首次出现时括注。
- 句子可短，逻辑必须完整。允许插入语和轻微冷幽默，不允许用比喻替代机制。
- 一段只做一件事。段落平均 2–5 句，尽量不超过 120 字。
- 少用形容词，多用动词和名词。把“显著提升可靠性”改成“把未分类失败从 `success` 里排除”。
- 不用第一人称复数“我们认为”来代替证据；如果只是判断，写“本书的判断是”。

### 1.4 禁止词与慎用词

| 禁止/慎用 | 原因 | 替代写法 |
|---|---|---|
| 赋能、抓手、生态位、降本增效 | 空词，不指向机制 | 直接写改变了哪个状态/字段/门禁 |
| 闭环（泛用） | 容易变成口号 | 只有描述“有反馈边与状态迁移的控制环”时才可用，并画出边 |
| 全面提升、显著增强、业界领先 | 无证据的比较 | 给出具体指标或删掉 |
| 最佳实践 | 把设计取舍伪装成共识 | 写“在本实现里，这样做的理由是……” |
| 无缝、强大、智能 | 无法验证 | 写它具体做了什么、没做什么 |
| 防止一切/彻底杜绝 | 过度承诺 | 写“降低 X 的概率；残余风险是 Y” |

### 1.5 标题与编号

- 章标题用 `h1`，内含 `<span class="chapter-number">05</span>`；编号必须与 `assets/book.js` 的 `id` 一致。
- 小节用 `h2`，内含 `<span class="h2-num">5.1</span>`；编号用“章号.序号”，不使用“一、二、三”。
- `h3` 不再编号，用于机制、反例、边界等子块。
- 图号：`图 5.1`；表号写在 `<caption>` 里，如 `表 5.1 · H1 必填字段`。
- 图号、表号在章内连续；不要跨章共用编号。

---

## 2. 章节 HTML 骨架（可直接复制）

以下模板与 `assets/book.js`、`assets/book.css` 兼容。只替换 `data-chapter`、标题、正文与 SVG 内容；不要改结构顺序。

```html
<!doctype html>
<html lang="zh-CN" data-theme="light">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>第 5 章 · H1 Intent：把意图变成合同 · Sancai Loop 设计之书</title>
<meta name="description" content="H1 如何把模糊意图变成可签署、可执行、可验证的合同。">
<link rel="stylesheet" href="assets/book.css">
</head>
<body data-chapter="05" id="top">
<div class="progress" aria-hidden="true"><span></span></div>
<button class="menu-toggle" type="button" aria-label="打开目录" aria-expanded="false">☰</button>

<div class="layout">
  <aside class="sidebar" id="sidebar" aria-label="全书目录"></aside>

  <main class="main">
    <header class="chapter-header">
      <p class="eyebrow">II · 运行机制 · 05</p>
      <h1><span class="chapter-number">05</span>H1 Intent：把意图变成合同</h1>
      <p class="lead">一句话给出本章的问题与结论：Intent 不是愿望清单，而是一份可被门禁执行的合同。</p>
    </header>

    <article>
      <h2><span class="h2-num">5.1</span>本章问题</h2>
      <p>用一个具体失败场景开场：谁在什么状态下，因为缺了哪条信息而无法判断。</p>

      <h2><span class="h2-num">5.2</span>设计推导</h2>
      <p>从约束推出机制，不要直接宣布机制。</p>

      <figure class="figure">
        <span class="figure-label">图 5.1 · H1 流水线</span>
        <svg viewBox="0 0 920 420" role="img" aria-labelledby="fig5-1-title fig5-1-desc">
          <title id="fig5-1-title">H1 从评估到签署的七个步骤</title>
          <desc id="fig5-1-desc">评估仓库、提出候选方案、用人类问题解决歧义、生成 intent、绑定卡片、记录并签署；任一前置条件失败则停在此处。</desc>
          <defs>
            <marker id="fig5-1-arrow" viewBox="0 0 10 10" refX="9" refY="5"
                    markerWidth="7" markerHeight="7" orient="auto-start-reverse">
              <path d="M 0 0 L 10 5 L 0 10 z" fill="var(--accent)"/>
            </marker>
          </defs>

          <rect x="40" y="120" width="150" height="64" rx="12" class="svg-box"/>
          <text x="115" y="148" text-anchor="middle" class="svg-label">assess</text>
          <text x="115" y="168" text-anchor="middle" class="svg-small">仓库 / 需求 / 风险</text>

          <line x1="190" y1="152" x2="240" y2="152" class="svg-accent" marker-end="url(#fig5-1-arrow)"/>

          <rect x="240" y="120" width="150" height="64" rx="12" class="svg-box"/>
          <text x="315" y="148" text-anchor="middle" class="svg-label">candidates</text>
          <text x="315" y="168" text-anchor="middle" class="svg-small">2–3 个方案</text>

          <line x1="390" y1="152" x2="440" y2="152" class="svg-accent" marker-end="url(#fig5-1-arrow)"/>

          <rect x="440" y="120" width="150" height="64" rx="12" class="svg-box-accent"/>
          <text x="515" y="148" text-anchor="middle" class="svg-label">AskUserQuestion</text>
          <text x="515" y="168" text-anchor="middle" class="svg-small">歧义必须被解决或延期</text>

          <line x1="590" y1="152" x2="640" y2="152" class="svg-accent" marker-end="url(#fig5-1-arrow)"/>

          <rect x="640" y="120" width="150" height="64" rx="12" class="svg-box-teal"/>
          <text x="715" y="148" text-anchor="middle" class="svg-label">intent → sign</text>
          <text x="715" y="168" text-anchor="middle" class="svg-small">人签的是快照</text>

          <path d="M 515 184 L 515 250" class="svg-line svg-dash"/>
          <text x="525" y="222" class="svg-small">任一前置条件失败</text>
          <rect x="440" y="250" width="150" height="52" rx="10" class="svg-box-danger"/>
          <text x="515" y="272" text-anchor="middle" class="svg-label">fail closed</text>
          <text x="515" y="290" text-anchor="middle" class="svg-small">不签署，不进入 executing</text>
        </svg>
        <figcaption><strong>读法：</strong>签署不是流程末尾的确认框，而是一串前置条件全部成立后的结果；虚线表示任一条不成立就退回。</figcaption>
      </figure>

      <h2><span class="h2-num">5.3</span>机制</h2>
      <p>给出字段、状态、动作、门禁与失败分支。</p>

      <div class="callout principle">
        <p class="callout-title">设计意图</p>
        <p>这里写这条机制的取舍，以及它在当前实现里覆盖到什么程度。</p>
      </div>

      <h2><span class="h2-num">5.4</span>反例</h2>
      <p>写一个“看起来合理但会失败”的做法，并指出失败发生在哪一步。</p>

      <div class="callout warning">
        <p class="callout-title">常见误读</p>
        <p>把“状态行里的 allowed”当成权限，是本章最常见的误读；真正的强制在 capability 与 gate。</p>
      </div>

      <h2><span class="h2-num">5.5</span>代码坐标</h2>
      <table>
        <caption>表 5.1 · 本章涉及的真实文件</caption>
        <thead>
          <tr><th>概念</th><th>路径</th><th>读什么</th></tr>
        </thead>
        <tbody>
          <tr><td>H1 流程</td><td><code>plugins/sancai-loop-plugin/commands/sancai.md</code></td><td>人类入口与阶段顺序</td></tr>
          <tr><td>Intent 校验</td><td><code>plugins/sancai-loop-plugin/scripts/sancai_intent.py</code></td><td>字段与失败条件</td></tr>
        </tbody>
      </table>

      <h2><span class="h2-num">5.6</span>本章边界</h2>
      <p>这一章不解决什么；下一章从哪里接手。</p>
    </article>

    <nav class="chapter-nav" id="chapter-nav"></nav>

    <footer class="book-footer">
      <p>Sancai Loop 设计之书 · 第 05 章 · 对应实现 v0.13.0-rc.2</p>
    </footer>
  </main>
</div>

<script src="assets/book.js"></script>
</body>
</html>
```

### 2.1 骨架约束

- `body[data-chapter]` 必须等于 `BOOK.chapters[].id`：`00`…`18`、`A`…`E`。写错会导致侧栏高亮与上一章/下一章错误。
- `<aside class="sidebar" id="sidebar">` 必须为空，由 `book.js` 注入；不要手写目录。
- `<nav class="chapter-nav" id="chapter-nav">` 必须为空，由 `book.js` 生成；不要手写上/下章链接。
- `.progress > span`、`.menu-toggle`、`#sidebar`、`#chapter-nav` 是 `book.js` 的挂载点，缺一不可。
- 脚本只在末尾引入一次 `assets/book.js`；不要引入其他 JS 或外部字体。
- 章节文件放在 `docs/sancai/book/` 根目录，`assets/` 用相对路径。
- 不要修改 `index.html`、`assets/book.css`、`assets/book.js`；需要新组件时先找主编与制作编辑。

---

## 3. HTML/CSS 组件用法

| 组件 | 用途 | 什么时候用 | 什么时候不用 |
|---|---|---|---|
| `.callout.principle` | 中心命题、设计意图、本章判断 | 一段需要被记住的结论 | 长解释；超过 3 段 |
| `.callout.warning` | 反例、风险、常见误读、边界 | 读者很可能做错的地方 | 普通补充说明 |
| `.callout.note` | 版本说明、术语约定、阅读提示 | 元信息 | 机制论证 |
| `.figure` + inline SVG | 主图与辅助图 | 表达结构、流程、状态、取舍 | 装饰、截图、把正文原样重画 |
| `.grid-2` / `.grid-3` / `.grid-4` + `.card` | 并列比较、角色清单、失败模式分组 | 3–6 个同层级项 | 有先后顺序的步骤（用 `ol` 或流程图） |
| `table` | 字段、状态转移、检查项、对比 | 需要逐行查阅 | 叙事段落；超过 7 列 |
| `.pill` | 表格内的状态标签 | `verified` / `changes_requested` / `blocked` 等 | 正文句子里的强调 |
| `blockquote` | 一句需要停顿的强主张 | 引用或本章题眼 | 长段引用 |
| `pre > code` | 命令、JSON、状态机片段 | 可复制的输入 | 大段源码；超过 30 行要节选 |
| `ol` / `ul` | 步骤、检查清单 | 顺序或并列项 | 超过 7 项（改用表格或分节） |

### 3.1 使用细节

- **表格必须有 `<caption>`**，写“表 X.Y · 主题”。表头用 `<th>`，不要用加粗 `<td>` 冒充表头。
- **状态标签**：
  - `<span class="pill ok">verified</span>`
  - `<span class="pill warn">changes_requested</span>`
  - `<span class="pill bad">blocked</span>`
  - `<span class="pill info">paused</span>`
  - 颜色不是唯一信号，标签文字必须自解释。
- **卡片**：`<span class="card-kicker">` 写短标签（如 `Q1 · 控制`、`角色 · verifier`），不要写整句。
- **代码块**：只放可执行命令、JSON、状态机或短片段；路径与字段名用行内 `<code>`。代码块内的中文注释可以保留，但不要用代码块承载论证。
- **强调**：`<strong>` 只用于关键结论；一页不超过 8 处。不要用 `<em>` 表示术语。
- **链接**：正文内链接必须有描述性文字，不写“点击这里”。

### 3.2 状态与语义的视觉约定

| 语义 | 颜色类 | 用法 |
|---|---|---|
| 人类权威 / 意图 / 签名 | `svg-box-accent`、`.callout.principle` | H1、H3、intent、accept |
| 控制面 / harness / 证据 | `svg-box-teal`、`.callout.note` | L2、G0、证据、状态对象 |
| 执行 / 代码 | `svg-box-blue` | L1、executor、diff |
| 失败 / 阻断 / 不可逆 | `svg-box-danger`、`.callout.warning` | blocked、fail closed、残余风险 |
| 中性结构 | `svg-box`、`svg-line` | 容器、背景、非强调节点 |

同一章内颜色语义必须稳定；不要用 `svg-box-danger` 表示“重要”。

---

## 4. 内联 SVG 规范

### 4.1 基本要求

- 每章至少一张主图；主图放在“设计推导”之后、“机制”之前，承担结构/流程/状态/取舍中的至少一项论证。
- 使用内联 `<svg>`，禁止外部图片、图标字体、远程资源。
- 统一 `viewBox="0 0 920 H"`；`H` 按内容取 320–560。不要写死 `width`/`height`。
- 必须包含：
  - `role="img"`
  - `aria-labelledby="<fig-id>-title <fig-id>-desc"`
  - `<title id="<fig-id>-title">`：一句话说明图在证明什么
  - `<desc id="<fig-id>-desc">`：3–5 句，能让看不到图的读者理解论证
- `figcaption` 必须写“读法”，而不是重复图题。它要说明“图里的哪条边/哪个分区是结论”。

### 4.2 视觉语法

- 颜色只用 CSS 变量类：`svg-box`、`svg-box-accent`、`svg-box-teal`、`svg-box-blue`、`svg-box-danger`、`svg-line`、`svg-accent`、`svg-teal`、`svg-danger`、`svg-dash`。不要写死十六进制颜色，否则暗色主题与打印会失真。
- 文字类：`svg-label`（13px，节点标题）、`svg-small`（10.5px，次要说明）、`svg-tiny`（9px，仅非关键注释）、`svg-mono`（10px，字段/命令）。
- **最小字号**：关键标签不小于 12px（在 920 宽的 viewBox 内）；`svg-tiny` 只放“看不到也不影响论证”的注释。移动端图会整体缩放，主图的关键信息必须同时出现在 `figcaption` 里。
- 箭头语义固定：
  - 实线箭头 = 状态迁移或数据流；
  - 虚线 = 可选路径、失败回退或“未证明的缝”；
  - 无箭头连线 = 结构归属或绑定关系。
- 每条箭头尽量带标签（`H1 意图`、`证据回流`、`fail`），不要让读者猜方向。
- 一张图不超过 9 个主节点；超过时拆成两张，或把细节下放到表格。
- 不要用 `foreignObject`；不要用动画；不要依赖 hover。
- 打印时颜色可能变灰：关键区分必须同时靠形状、线型或文字标签。

### 4.3 图的论证检查

写完图后，作者自问：

1. 去掉这张图，本章的论证会缺哪一步？如果答不出，图是装饰。
2. 图里的箭头方向与正文一致吗？
3. 图是否显示了失败分支或边界？只画成功路径的图通常不承担论证。
4. `figcaption` 是否说出了“所以呢”，而不只是“图中有 A、B、C”？

---

## 5. 术语表（全书统一）

### 5.1 使用规则

- 首次出现：中文（English，缩写）；之后统一用中文或缩写，不混用同义词。
- 不翻译产品名、脚本名、字段名、状态名；它们始终用行内 `<code>`。
- 同一概念不得出现两种中文译名。发现冲突时，以本表为准并通知文字编辑。

### 5.2 核心术语

| 中文 | English / 缩写 | 定义 | 首次出现 |
|---|---|---|---|
| Agent-in-the-Loop | AITL | 人不在执行环里逐步审批，而在意图、升级、验收三个边界上保留权威的委托模式 | 00 |
| 人在环中 | HITL | 人嵌入每一步执行的模式；本书用作对照，不作为目标 | 00 |
| 三平面 | L3 / L2 / L1 | L3 人类权威、L2 控制面（harness）、L1 执行与验证 | 02 |
| 控制面 | harness / L2 | 确定性脚本、状态机、门禁、证据与账本的集合；不是另一个 Agent | 02 |
| 意图 | Intent | 人签署的合同，包含目标、AC、风险、预算与三类策略 | 05 |
| H1 | H1 | 意图构建与签署阶段 | 05 |
| H2 | H2 | 升级处理阶段：人批准、拒绝或修改方案 | 11 |
| H3 | H3 | 验收阶段：人接受或拒绝 Run 的结果 | 10 |
| 工作单 | Work Order，WO | 最小授权单元，绑定需求、写域与依赖 | 06 |
| 写域 | `owned_files` | 一个 WO 允许修改的路径集合 | 06 |
| 认领 | claim | 执行者取得某个 WO 写权限的事实；不是锁的同义词 | 06 |
| 能力表 | capability table | 工具与动作的允许谓词表；表外默认拒绝 | 14 |
| 能力令牌 | capability token | 绑定动作、diff、nonce 与过期时间的一次性人类授权 | 14 |
| 证据 | evidence | harness 采集的退出码、输出哈希、diff 哈希、产物等；执行者不能改写 | 03 |
| 判定 | verdict | 独立 verifier 对证据是否满足 AC 的结论 | 08 |
| 发现项 | finding | verifier 或 auditor 给出的问题，带严重度与修复建议 | 08 |
| 门禁 | gate | 把证据与判定合成状态写入的检查点；G0、G3、G0-R 是具体门禁 | 08 |
| G0 | G0 | 提交前的检查与证据采集门，所有权在 harness | 08 |
| G3 | G3 | 独立验证门，由 fresh verifier 判定 | 08 |
| G0-R | G0-R | Run 级集成门，证明切片组合后仍工作 | 10 |
| 预期变更 | Expected Change，EC | 对“行为/基线有意改变”的显式声明，必须冻结并独立判定 | 09 |
| 判定基准 | oracle | 判断测试期望是否正确的依据：exact / semantic / property / statistical / human | 09 |
| 冻结 | freeze | 在跑测试前固定 EC 草稿与清单，之后修改即视为篡改 | 09 |
| 基线 | baseline | 被接受的期望、语料或账本状态 | 09 |
| 收口 | closeout | H3 接受后一次性发布项目状态的事务 | 10 |
| 暂存 | staging | Run 期间把发现写入 run-local，不发布到项目账本 | 10 |
| 账本 | ledger | `requirements.json`、`backlog.json`、`blueprint.md` 组成的项目状态 | 10 |
| 升级 | escalation | 需要人类决定的阻塞点；当前实现有三类触发 | 11 |
| 不可逆 | irreversible | 无法用 `git revert` 完全撤销或有外部副作用的动作 | 03 |
| 失败即拒绝 | fail closed | 未知动作、缺证据、缺批准时默认阻断 | 03 |
| 独立性 | independence | 判定者与执行者在上下文、信息与激励上的隔离 | 03 |
| 会话新鲜度 | session freshness | verifier/auditor 每次验证使用全新会话的规则 | 13 |
| 活动指针 | active pointer | `.sancai/active`，指向当前非终态 Run | 12 |
| 状态对象 | `SancaiStatus` | 由脚本生成的统一状态视图 | 12 |
| 下一步动作 | `next.action` | 状态机允许的下一步：start / approve / accept / dispatch / wait / none | 12 |
| 预算 | budget | `max_attempts`、`max_human_rounds`、`deadline_seconds` 三个硬边界 | 11 |
| 暂停 | paused | 预算或无进展触发的受控状态；写操作被拒，恢复需人类 grant | 11 |
| 残余风险 | residual risk | 机制无法消除、必须显式声明的风险 | 16 |
| 旧版意图 | legacy intent | 没有新 policy 字段的 intent；必须保持字节兼容 | 17 |

### 5.3 易混词对

| 不要混用 | 区别 |
|---|---|
| gate / verdict | gate 写状态；verdict 是判定结论。verifier 不写 gate，gate 不改 verdict。 |
| claim / lock | claim 是授权事实；锁是实现互斥的手段。本书不用“锁”指代 claim。 |
| evidence / report | evidence 是 harness 采集的事实；report 是 executor 的叙述。verifier 不读后者。 |
| EC / test fix | EC 是显式基线变更；修测试 oracle 是另一条分支，不一定需要 EC。 |
| paused / blocked | paused 是预算/无进展；blocked 是门禁或升级阻断。两者恢复路径不同。 |
| reviewing / accepted | reviewing 是人还在决定；accepted 是账本已提交。 |
| 设计意图 / 当前实现 | 前者是目标与取舍；后者是本分支可验证行为。不得互相替代。 |

---

## 6. 交叉链接与代码坐标

### 6.1 章节链接

- 链接到章节用真实文件名：`<a href="08-verification.html">第 8 章</a>`。
- 不用 `#` 锚点跨章链接，除非该锚点确实存在；本书不承诺锚点稳定。
- 不写“见上文”“如前所述”而不给章节号；第一次回指要给文件名，第二次可只写“第 8 章”。
- 不在正文里复制其他章节的整段论证；给一句结论 + 链接。

### 6.2 仓库文件坐标

- 用行内 `<code>`，路径从仓库根开始，例如 `plugins/sancai-loop-plugin/scripts/sancai_gate.py`。
- **禁止编造行号**。默认只写路径；如确需定位，写 `file:function` 或 `file:常量名`，并在交稿时确认该符号存在。
- 不写绝对路径、不写本机路径、不写“大约在第 200 行”。
- 命令必须可复制执行；如果命令依赖环境变量，写明前置条件。
- 文档坐标同样给仓库相对路径；历史文档必须标注状态（见附录 E）。

### 6.3 外部链接

- 只链接稳定的官方文档或规范；不链接博客、社交媒体、短链。
- 外部链接文字必须说明目标，例如“Claude Code hooks 文档”，不写“这里”。
- `book.js` 会为 `http(s)` 链接补 `rel`，作者不需要手写。

---

## 7. 长度、节奏与段落示范

### 7.1 长度

- 正文单章 2,500–5,000 字；机制章 4,000–5,000；序章 2,000–3,000；附录 2,500–5,000（参考密度）。
- 单个 `h2` 小节 300–800 字；少于 150 字合并，多于 1,000 字拆分。
- 单个段落 2–5 句；连续 5 段后必须出现图、表、清单或 callout。
- 代码块不超过 30 行；表格不超过 7 列；列表不超过 7 项。

### 7.2 节奏模板

每章建议按以下比例分配：

```text
问题与失败场景        15%
设计推导              25%
主图与读法            10%
机制（状态/字段/门禁） 30%
反例与边界            15%
代码坐标与回指         5%
```

### 7.3 坏段落与好段落

**坏段落（空词、无机制、不可反驳）**：

> Sancai 通过完善的闭环体系和强大的赋能能力，全面提升了 Agent 工程的可信度，是当前 AITL 领域的最佳实践。它让人类与 Agent 无缝协作，显著降低了评审成本。

问题：没有状态、没有字段、没有失败分支；“闭环”“赋能”“最佳实践”都无法验证；“显著降低”没有指标。

**好段落（具体、可检查、有边界）**：

> G3 的 verifier 只拿到 evidence、AC、diff 和相关标准，不读 executor 的报告。因此 executor 写“已完成”不会影响判定；判定只能来自退出码、AC 映射和证据哈希。这个隔离降低的是“叙述污染”，不是“证据伪造”：如果 harness 本身被绕过，verifier 仍可能对一份假证据给出 pass。

优点：说清了谁读什么、什么被阻断、边界在哪里；读者可以据此追问 harness 的信任边界。

### 7.4 开场与收尾

- 每章开头用一个具体失败场景或一个可回答的问题，不用“随着 AI 的发展”。
- 每章结尾的“本章边界”要写两件事：本章不解决什么；下一章从哪接手。
- 不要在章末写“总之，Sancai 非常优秀”。总结只允许回收机制，不允许升级承诺。

---

## 8. 交稿前自检清单

作者提交前逐项勾选；任何一项为“否”，不得交给审校。

### 8.1 内容

- [ ] 本章问题是一个可回答的具体问题，不是主题词。
- [ ] 设计推导从约束推出机制，没有“直接宣布”。
- [ ] 至少一张主图，且图承担了结构/流程/状态/取舍中的一项论证。
- [ ] 机制部分给出状态、字段、动作、门禁、失败分支中的至少三项。
- [ ] 有一个真实反例，并指出失败发生在哪一步。
- [ ] 有“本章边界”，说明不覆盖什么、下一章接什么。
- [ ] 当前实现 / 设计意图 / 未来演进三类陈述标注清楚。
- [ ] 没有“防止一切”“彻底杜绝”“最佳实践”等过度承诺。

### 8.2 事实与坐标

- [ ] 所有代码坐标真实存在；没有编造行号。
- [ ] 命令可复制执行；前置条件已写明。
- [ ] 引用的状态名、字段名、脚本名与当前实现一致。
- [ ] 历史设计文档已标注状态，未当作当前实现。
- [ ] 不确定的事实已标注“需资料编辑确认”，没有猜。

### 8.3 结构与链接

- [ ] `body[data-chapter]` 与文件名、`book.js` 的 `id` 一致。
- [ ] `#sidebar` 与 `#chapter-nav` 为空，未手写目录或上下章。
- [ ] 所有跨章链接使用真实文件名。
- [ ] 标题层级正确：一个 `h1`，`h2` 带 `h2-num`，不跳级。
- [ ] 图号、表号在章内连续；表格有 `<caption>`。

### 8.4 视觉与制作

- [ ] SVG 有 `role="img"`、`aria-labelledby`、`title`、`desc`。
- [ ] SVG 只用 CSS 变量类，没有写死颜色。
- [ ] 关键标签不小于 12px；`svg-tiny` 不含关键信息。
- [ ] 箭头有语义、有标签；失败分支可见。
- [ ] 在 375px 宽度下查看：无横向滚动、图不截断、正文可读。
- [ ] 打印预览：侧栏/菜单/进度条隐藏，图与表不跨页断裂，链接不发黑。
- [ ] 无外部字体、脚本、图片依赖；离线可直接打开。

### 8.5 语言

- [ ] 术语与第 5 节一致；同一概念没有两种译名。
- [ ] 段落平均 2–5 句；没有超过 1,000 字的小节。
- [ ] 没有空词、口号、无法验证的形容词。
- [ ] 中文标点正确；中英文之间按项目惯例留空格（代码与路径除外）。

---

## 9. 审校接口

- 作者交稿时附一段 5 行以内的“本章主张 → 证据”清单，方便事实审校定位。
- 审校报告只写“位置 + 问题 + 证据 + 建议”，不写“感觉不对”。
- 技术编辑核对代码坐标与状态机；视觉编辑核对图的论证与可读性；文字编辑只改表达，不改技术结论；事实审校默认怀疑无坐标主张。
- 任何 P0（事实错误、坐标错误、状态机错误、链接断裂、误导性安全声明）未关闭，不得进入制作验收。
