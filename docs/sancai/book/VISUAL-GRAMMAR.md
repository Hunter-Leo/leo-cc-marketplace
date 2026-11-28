# 视觉语法 · VISUAL-GRAMMAR

《Sancai Loop 设计之书：Agent-in-the-Loop 的工程控制论》图表规范。

- 所有者：`book-visual`（视觉编辑）。章节作者按本文件作图，视觉编辑按本文件审图。
- 适用对象：18 章正文、5 个附录、`index.html` 的封面图与全书地图。
- 与 `STYLE-GUIDE.md` 的分工：风格指南管文字语气与章节结构；本文件只管“图怎么画、怎么审”。
- 优先级：本文件的 MUST 是章节过 G 审的硬条件；SHOULD 是默认做法，偏离需在图注或 PR 说明里写理由。

---

## 0. 使用方式

每张图按四步做：

1. **先写一句 claim**。例如“证据必须由被验证方之外的角色收集”。这句话就是 `<title>`，也是图注第一句。
2. **选一个原型**。第 4 节列了 10 个原型；能套用就不要自创。需要新原型时先在本文件登记。
3. **填节点与边**。只用第 3 节的词汇；每个节点写清“谁 + 做什么 + 产物”，每条边写清“方向 + 动词/条件”。
4. **过第 7 节清单**。作者自检一遍，视觉编辑再审一遍；P0 未清零不得进入 G5。

三条硬规则，先记住：

- **一图一论点**。图里出现第二个并列主张，就拆成两张。
- **颜色不是唯一载体**。任何用颜色表达的信息，必须同时由文字、形状或线型重复一遍。
- **图是 read model**。图只能解释状态，不能比代码、状态机、`run.json` 多出任何事实。

---

## 1. 设计原则

| # | 原则 | 具体判据 | 常见违反 |
|---|---|---|---|
| P1 | 视觉先行 | 遮住正文，读者仍能从图 + 图注读出 claim | 图只是正文的装饰插图 |
| P2 | 一图一论点 | `<title>` 是一个可判断真假的句子，不是“架构示意” | 一张图同时讲分层、生命周期和权限 |
| P3 | 层级克制 | 主路径 2px、次要 1.5px、注释 1.5px；视觉层级不超过 3 级 | 所有线一样粗，读者不知道先看哪 |
| P4 | 真实 | 节点数、箭头方向、状态名与代码/状态机逐字一致 | 图画了 H2，正文说“三个位置”；标题说四个环，图里三个 |
| P5 | 冗余编码 | 颜色 + 形状 + 文字 + 线型，至少两路承载同一语义 | 只靠红/绿区分通过与否 |
| P6 | 可访问 | `role="img"` + `<title>` + `<desc>`；对比度达标；不用纯颜色 | `desc` 写“示意图”，或与图不符 |
| P7 | 可打印、可缩放 | 正文 ≥15 units；无外部字体/图片；无 `foreignObject` | 9px 中文、白色字压在深色块上 |
| P8 | 信息密度上限 | 一张图 ≤9 个节点、≤12 条边 | 把整个 `.sancai/` 目录画进一张图 |
| P9 | 术语一致 | L1/L2/L3、H1/H2/H3、G0/G3/G0-R、WO、REQ、claim、capability token、evidence、verdict 与术语表一致；代码标识符用等宽字体 | 图里写“任务单”，正文写 Work Order |

补充两条本书特有的约束：

- **不画“未来架构”**。当前实现、设计意图、未来演进必须在图注里区分；未来能力用虚线框 + “规划中”标签，不得与已实现节点同样式。
- **不画“智能”**。不要用大脑、机器人、魔法棒等隐喻；用契约、工件、门禁、证据这些可检查的对象。

---

## 2. 色彩语义

### 2.1 五个语义色

色值来自 `assets/book.css` 的 CSS 变量；图中只允许引用变量，不允许写死十六进制。

| 语义 | 变量 | 浅色 | 深色 | 表示 | 不得表示 |
|---|---|---|---|---|---|
| 人类权威 | `--accent` | `#b45309` | `#f0a35e` | L3、H1/H2/H3、人签署的合同、向下委托 | 成功、警告、L2、普通强调 |
| Harness | `--teal` | `#0f766e` | `#5ec8bb` | L2、门禁、证据、账本、策略 | “已通过”（pass 由文字 + 形状承担）、人 |
| 执行 | `--blue` | `#1d4ed8` | `#8bb0ff` | L1、executor、diff、测试输出、反馈重试 | 泛化的“链接/信息”、外部系统 |
| 危险 | `--danger` | `#b42318` | `#ff8a7d` | 禁止、阻断、伪造点、失败分支、不可逆风险 | “重要”、“人类”、“删除” |
| 结构与注释 | `--ink` / `--ink-soft` / `--muted` | 见 CSS | 见 CSS | 中性容器、文字、次要注释 | 承载业务语义 |

**绿色不进入图表调色板。** `book.css` 没有 `.svg-box-ok` 类；而且“通过/失败”如果靠绿/红，在灰度打印和色觉障碍下都会失效。verdict 的结果一律写成 `pass` / `fail` / `blocked` 文字，配 `✓` / `×` 形状，颜色最多做辅助。

### 2.2 颜色只用于“语义”，不用于“层”

层身份由**位置 + 层标签**承担：L3 在上、L2 居中、L1 在下，标签写 `L3 · Human`。层容器可以用对应的浅色底，但**边（箭头）的颜色必须跟随边的语义**，不能跟随它碰到的层。

| 边类型 | 颜色 | 与层色的冲突处理 |
|---|---|---|
| 委托 / 授权 | accent | 从 L3 出发，天然一致 |
| 证据返回 | teal | 由 L2/Harness 收集，天然一致 |
| 反馈 / 重试 | blue | 由 L1 产生，天然一致 |
| 升级 | danger | 与层无关，永远 danger |
| 数据依赖 | ink-soft | 中性 |

反例：`index.html` 的 H3 验收箭头用了 teal（Harness 色），读起来像“Harness 批准了验收”，但 H3 是人的决定。按本规范应改为 accent。详见第 8 节 P1-3。

### 2.3 文字与底色

| 文字色 | 底色 | 对比度（约） | 结论 |
|---|---|---|---|
| `--ink` | `--paper-raised` | 13.6:1 | 通过，正文首选 |
| `--ink-soft` | `--paper-sunken` | 7.4:1 | 通过 |
| `--ink-soft` | `--teal-soft` | 6.6:1 | 通过，彩色底上的正文用它 |
| `--muted` | `--paper-raised` | 4.5:1 | 压线；只用于非关键注释，且 ≥14 units |
| `--muted` | `--teal-soft` | 3.7:1 | **不通过**；彩色底上禁止用 muted 写正文 |
| `--accent` | `--accent-soft` | 3.9:1 | 图形（描边）通过 3:1；**不可**用来写字 |
| `--danger` | `--danger-soft` | 5.1:1 | 通过 |
| 白色 | 任意实色填充 | — | **禁止**；打印会变成浅灰或消失 |

结论：彩色框里的正文用 `class="svg-ink"` 或 `class="svg-soft"`，不要用 `.svg-small` / `.svg-tiny`（它们的 `fill` 是 muted）。`--muted` 只用于坐标刻度、单位、非关键注释。

### 2.4 冗余编码的最低要求

每个语义至少两路：

- 人类决策：accent + 圆角框 + `H1/H2/H3` 前缀 + 决策动词。
- 门禁：teal + **六边形** + `G0/G3/G0-R` + 通过条件。
- 证据：teal + **虚线边框** + 等宽工件名 + 产出者。
- 禁止/阻断：danger + **×** + 被违反的规则名。
- 终态：中性框 + **2.5px 边框** + 状态名。

灰度打印后，如果两张不同语义的图看起来一样，说明冗余不够。

---

## 3. 节点与边词汇

### 3.1 节点

| 节点类型 | class | 形状 | 必备标签 | 示例 |
|---|---|---|---|---|
| 人类决策 | `.svg-box-accent` | 圆角矩形 `rx=14` | `H1/H2/H3` + 决策动词 + 选项 | `H3 接受 / 拒绝` |
| Harness 工件 | `.svg-box-teal` | 圆角矩形 `rx=10` | 等宽文件名 + 写入者 | `intent.json（人）` |
| Agent 动作 | `.svg-box-blue` | 圆角矩形 `rx=10` | 动词 + 工具/目标 + 层 | `写 owned_files（L1）` |
| 证据 | `.svg-box-teal svg-dash` | 虚线圆角矩形 | 工件名 + 退出码/哈希 + 收集者 | `evidence/WO-003.json` |
| 门禁 | `.svg-box-teal` + `stroke-width="2.5"` | **六边形** | `G0/G3/G0-R` + 通过条件 | `G3 独立判定` |
| 外部系统 | `.svg-box` + 虚线描边 | 直角或小圆角 | `外部` + 系统名 + 信任边界 | `外部 CI` |
| 禁止/阻断 | `.svg-box-danger` | 圆角矩形 | `×` + 规则名 + 触发条件 | `× capability deny` |
| 账本/终态 | `.svg-box` + `stroke-width="2.5"` | 圆角矩形 | 账本名 + 发布时机 | `project ledger` |

尺寸约定（920 宽画布）：

- 决策/工件/动作框：高 56–72；单行 ≤10 个中文字符，超出换行。
- 门禁：高 64，宽 120–140；内部最多两行。
- 证据框：高 64–80；工件名用等宽 13 units。
- 同一行节点高度必须一致；不同行可以不同。

### 3.2 边

| 边类型 | 样式 | 箭头 | 必备标签 | 用在哪 |
|---|---|---|---|---|
| 委托 | `.svg-accent`，2px 实线 | 终点箭头 | 动词：签 / 派发 / 授权 | L3→L2、L2→L1 |
| 证据返回 | `.svg-teal`，2px 实线 | 终点箭头 | 工件名：diff / evidence / verdict | L1→L2、L2→L3 |
| 控制/反馈 | `.svg-blue svg-dash`，2px | 终点箭头 | 条件：`changes_requested` / 重试 | G3→claim、门禁→executor |
| 升级 | `.svg-danger svg-dash`，2px | 终点箭头 | 触发器原名：`irreversible` / `out_of_scope` / `spec_ambiguous` | 任意层→H2 |
| 数据依赖 | `.svg-line`，1.5px | **无箭头** | 被读取的字段名 | 工件之间、账本读取 |
| 时序 | `.svg-line`，1.5px | 终点箭头 + 步骤号 | `1…n` + 事件名 | 时间线、流水线 |
| 双向契约 | 2px 实线 | `marker-start` + `marker-end` | 通道内容 | 只用于持续通道（PM ↔ Harness） |
| 阻断 | `.svg-danger svg-dash`，2px | **×，无箭头** | 规则名 + 触发条件 | 出界、禁止写入 |

箭头语义只有四种：**指向 = 流向；虚线 = 条件性/可回退；双箭头 = 持续通道；× = 在此点被拒绝**。不要发明“粗箭头表示重要”“灰色表示弱”这类用法。

### 3.3 × 的语义

`×` 只表示“在这个点上，规则拒绝了它”，并且必须紧邻一个规则名：

- `× capability deny`
- `× G3 blocked`
- `× 越出 owned_files`
- `× replay token`

`×` 不表示删除、关闭、失败统计或“不要这样做”的泛化警告。图中的 × 必须能对应到正文里的一条机制。

### 3.4 图例

- 每章**第一张图**必须自带图例，或在图注里用一句话定义编码（最多 4 项）。
- 同一章后续图可以省略图例，但样式必须与第一张一致。
- 全书只允许一套颜色/线型语义；章节不得自行改含义。

---

## 4. 图形原型目录

10 个原型覆盖本书绝大多数论证。每个原型给出：用途、何时用、何时不用、必备标签、可复制的内嵌 SVG。

复制 snippet 后必须改三处：`figure-label` 的图号、所有 `id` 的 `gN-` 前缀、`<title>` / `<desc>` 的文字。

### 原型 1 · 三平面堆叠（three-plane stack）

- **用途**：一次讲清 L3/L2/L1 的职责与两条主方向（委托向下、证据向上）。
- **何时用**：全书总览、第 4 章架构、任何需要“谁负责什么”的开篇。
- **何时不用**：要讲状态变化时（改用生命周期）；要讲角色关系时（改用星型图）。
- **必备标签**：三个层名、每层“拥有什么”、向下动词、向上工件名。

```html
<figure class="figure">
  <span class="figure-label">图 4.1 · 三个平面</span>
  <svg viewBox="0 0 920 480" role="img" aria-labelledby="g1-title g1-desc">
    <title id="g1-title">人类定意图，Harness 管证据，代码只执行</title>
    <desc id="g1-desc">L3 人类签署 intent 并做 H2/H3 决策；L2 Harness 派发 Work Order、运行 G0/G3、保存证据；L1 executor 在 owned_files 内写代码。向下箭头是委托，向上箭头是证据与验收材料。</desc>
    <defs>
      <marker id="g1-m-accent" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--accent)"/>
      </marker>
      <marker id="g1-m-teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--teal)"/>
      </marker>
    </defs>

    <rect x="20" y="20" width="860" height="440" rx="22" class="svg-box"/>

    <rect x="100" y="50" width="720" height="112" rx="18" class="svg-box-accent"/>
    <text x="124" y="86" class="svg-label" style="font-size:18px">L3 · Human｜意图</text>
    <text x="124" y="112" class="svg-ink" font-size="14">目标 · 非目标 · 验收条件 · 风险政策 · 预算</text>
    <rect x="400" y="122" width="160" height="30" rx="9" class="svg-box"/>
    <text x="480" y="142" text-anchor="middle" class="svg-ink" font-size="12">签 intent.json</text>
    <rect x="575" y="122" width="110" height="30" rx="9" class="svg-box"/>
    <text x="630" y="142" text-anchor="middle" class="svg-ink" font-size="12">H2 升级</text>
    <rect x="700" y="122" width="110" height="30" rx="9" class="svg-box"/>
    <text x="755" y="142" text-anchor="middle" class="svg-ink" font-size="12">H3 验收</text>

    <rect x="100" y="205" width="720" height="150" rx="18" class="svg-box-teal"/>
    <text x="124" y="241" class="svg-label" style="font-size:18px">L2 · Harness｜控制</text>
    <text x="124" y="267" class="svg-ink" font-size="14">Work Order · claim · 门禁 · 证据 · 令牌 · 账本</text>
    <rect x="124" y="282" width="150" height="58" rx="10" class="svg-box"/>
    <text x="199" y="305" text-anchor="middle" class="svg-ink" font-size="13">授权</text>
    <text x="199" y="325" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">claim</text>
    <rect x="294" y="282" width="150" height="58" rx="10" class="svg-box"/>
    <text x="369" y="305" text-anchor="middle" class="svg-ink" font-size="13">收集</text>
    <text x="369" y="325" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">G0 evidence</text>
    <rect x="464" y="282" width="150" height="58" rx="10" class="svg-box"/>
    <text x="539" y="305" text-anchor="middle" class="svg-ink" font-size="13">判定</text>
    <text x="539" y="325" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">G3 verdict</text>
    <rect x="634" y="282" width="150" height="58" rx="10" class="svg-box"/>
    <text x="709" y="305" text-anchor="middle" class="svg-ink" font-size="13">记账</text>
    <text x="709" y="325" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">audit · ledger</text>

    <rect x="100" y="398" width="720" height="70" rx="18" class="svg-box-blue"/>
    <text x="124" y="428" class="svg-label" style="font-size:18px">L1 · Code｜执行</text>
    <text x="124" y="452" class="svg-ink" font-size="14">executor 在 owned_files 内写代码，交 diff 与测试输出</text>

    <line x1="250" y1="162" x2="250" y2="205" class="svg-accent" stroke-width="2" marker-end="url(#g1-m-accent)"/>
    <text x="262" y="188" class="svg-ink" font-size="12">委托 / 授权</text>
    <line x1="600" y1="398" x2="600" y2="355" class="svg-teal" stroke-width="2" marker-end="url(#g1-m-teal)"/>
    <text x="612" y="380" class="svg-ink" font-size="12">diff + 证据</text>
    <line x1="600" y1="205" x2="600" y2="162" class="svg-teal" stroke-width="2" marker-end="url(#g1-m-teal)"/>
    <text x="612" y="188" class="svg-ink" font-size="12">验收材料</text>
  </svg>
  <figcaption><strong>读法：</strong>向下只发生委托，向上只发生证据；L2 不写业务代码，L1 不写证据。</figcaption>
</figure>
```

### 原型 2 · 生命周期 / 状态机（lifecycle）

- **用途**：讲 Run 或 Work Order 的状态迁移、失败回流、终态。
- **何时用**：第 4 章 Run 生命周期、第 6 章 WO 状态、附录 B。
- **何时不用**：需要展示并发或多个主体时（改用流水线或时间线）。
- **必备标签**：状态名（与代码逐字一致）、迁移条件、失败回流条件、终态、放弃路径。

```html
<figure class="figure">
  <span class="figure-label">图 4.2 · Run 生命周期</span>
  <svg viewBox="0 0 920 380" role="img" aria-labelledby="g2-title g2-desc">
    <title id="g2-title">Run 从 planning 到 accepted，只有五个正常状态</title>
    <desc id="g2-desc">planning 经 H1 进入 executing；executing 在全部 WO 验证后进入 integrating，G0-R 失败则退回 executing 并新增 WO-INT；通过后进入 reviewing，H3 接受后 accepted。任一非终态都可 abandoned。</desc>
    <defs>
      <marker id="g2-m-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--ink-soft)"/>
      </marker>
      <marker id="g2-m-danger" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--danger)"/>
      </marker>
    </defs>

    <rect x="45" y="84" width="130" height="66" rx="12" class="svg-box-accent"/>
    <text x="110" y="110" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">planning</text>
    <text x="110" y="132" text-anchor="middle" class="svg-ink" font-size="13">计划</text>

    <rect x="215" y="84" width="130" height="66" rx="12" class="svg-box-blue"/>
    <text x="280" y="110" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">executing</text>
    <text x="280" y="132" text-anchor="middle" class="svg-ink" font-size="13">执行</text>

    <rect x="385" y="84" width="130" height="66" rx="12" class="svg-box-teal"/>
    <text x="450" y="110" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">integrating</text>
    <text x="450" y="132" text-anchor="middle" class="svg-ink" font-size="13">整跑</text>

    <rect x="555" y="84" width="130" height="66" rx="12" class="svg-box-accent"/>
    <text x="620" y="110" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">reviewing</text>
    <text x="620" y="132" text-anchor="middle" class="svg-ink" font-size="13">验收</text>

    <rect x="725" y="84" width="130" height="66" rx="12" class="svg-box" stroke-width="2.5"/>
    <text x="790" y="110" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">accepted</text>
    <text x="790" y="132" text-anchor="middle" class="svg-ink" font-size="13">终态</text>

    <line x1="175" y1="117" x2="215" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g2-m-ink)"/>
    <text x="195" y="104" text-anchor="middle" class="svg-ink" font-size="12">H1</text>
    <line x1="345" y1="117" x2="385" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g2-m-ink)"/>
    <text x="365" y="104" text-anchor="middle" class="svg-ink" font-size="12">WO 全验证</text>
    <line x1="515" y1="117" x2="555" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g2-m-ink)"/>
    <text x="535" y="104" text-anchor="middle" class="svg-ink" font-size="12">G0-R pass</text>
    <line x1="685" y1="117" x2="725" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g2-m-ink)"/>
    <text x="705" y="104" text-anchor="middle" class="svg-ink" font-size="12">H3</text>

    <path d="M450 150 V215 H280 V150" class="svg-danger svg-dash" stroke-width="2" marker-end="url(#g2-m-danger)"/>
    <text x="300" y="207" class="svg-ink" font-size="12">G0-R fail → WO-INT</text>

    <path d="M280 84 C360 30, 540 30, 620 84" class="svg-line svg-dash" stroke-width="1.5" marker-end="url(#g2-m-ink)"/>
    <text x="450" y="40" text-anchor="middle" class="svg-ink" font-size="12">legacy：无 integration_policy</text>

    <line x1="620" y1="150" x2="620" y2="245" class="svg-danger svg-dash" stroke-width="2" marker-end="url(#g2-m-danger)"/>
    <text x="632" y="225" class="svg-ink" font-size="12">任一非终态</text>
    <rect x="470" y="245" width="300" height="56" rx="10" class="svg-box-danger"/>
    <text x="620" y="269" text-anchor="middle" class="svg-ink" font-size="13">abandoned</text>
    <text x="620" y="289" text-anchor="middle" class="svg-ink" font-size="12">staged updates 留在 run 内</text>

    <text x="60" y="340" class="svg-ink" font-size="12">实线 = 正常推进　　点线 = 失败回流　　灰虚线 = legacy 路径</text>
  </svg>
  <figcaption><strong>读法：</strong>五个状态、四条正常迁移；失败只回到 executing，不跳级；abandoned 是审计事件，不是删除。</figcaption>
</figure>
```

### 原型 3 · 带门禁的流水线（pipeline with gates）

- **用途**：展示一个 Work Order 从 claim 到 merged 的固定路径，以及门禁失败的分支。
- **何时用**：第 7 章执行、第 8 章验证、第 15 章完整运行。
- **何时不用**：要讲跨 run 的账本变化时（改用时间线）；要讲重试上限时（改用反馈环）。
- **必备标签**：每个阶段的执行者层、门禁 id、门禁通过条件、失败分支的动词。

```html
<figure class="figure">
  <span class="figure-label">图 8.1 · WO 流水线</span>
  <svg viewBox="0 0 920 460" role="img" aria-labelledby="g3-title g3-desc">
    <title id="g3-title">每个 Work Order 依次经过 claim、执行、G0、独立判定、G3</title>
    <desc id="g3-desc">claim 由 L2 记录；executor 在 L1 执行；G0 由 Harness 运行验收命令并写证据；verifier 在独立上下文判定；G3 只在证据匹配且 verdict 通过时放行。G0 失败回到 executor，G3 blocked 升级到 H2。</desc>
    <defs>
      <marker id="g3-m-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--ink-soft)"/>
      </marker>
      <marker id="g3-m-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--blue)"/>
      </marker>
      <marker id="g3-m-danger" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--danger)"/>
      </marker>
    </defs>

    <rect x="45" y="90" width="130" height="64" rx="10" class="svg-box-teal"/>
    <text x="110" y="116" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">claim</text>
    <text x="110" y="137" text-anchor="middle" class="svg-ink" font-size="12">L2 记录</text>

    <rect x="215" y="90" width="130" height="64" rx="10" class="svg-box-blue"/>
    <text x="280" y="116" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">executor</text>
    <text x="280" y="137" text-anchor="middle" class="svg-ink" font-size="12">L1 写代码</text>

    <path d="M399 90 L501 90 L515 122 L501 154 L399 154 L385 122 Z" class="svg-box-teal" stroke-width="2.5"/>
    <text x="450" y="116" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">G0</text>
    <text x="450" y="138" text-anchor="middle" class="svg-ink" font-size="12">跑 AC · 写证据</text>

    <rect x="555" y="90" width="130" height="64" rx="10" class="svg-box-blue"/>
    <text x="620" y="116" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">verifier</text>
    <text x="620" y="137" text-anchor="middle" class="svg-ink" font-size="12">独立上下文</text>

    <path d="M739 90 L841 90 L855 122 L841 154 L739 154 L725 122 Z" class="svg-box-teal" stroke-width="2.5"/>
    <text x="790" y="116" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">G3</text>
    <text x="790" y="138" text-anchor="middle" class="svg-ink" font-size="12">匹配后放行</text>

    <line x1="175" y1="122" x2="215" y2="122" class="svg-line" stroke-width="2" marker-end="url(#g3-m-ink)"/>
    <line x1="345" y1="122" x2="385" y2="122" class="svg-line" stroke-width="2" marker-end="url(#g3-m-ink)"/>
    <line x1="515" y1="122" x2="555" y2="122" class="svg-line" stroke-width="2" marker-end="url(#g3-m-ink)"/>
    <line x1="685" y1="122" x2="725" y2="122" class="svg-line" stroke-width="2" marker-end="url(#g3-m-ink)"/>

    <path d="M450 154 V250 H280 V154" class="svg-blue svg-dash" stroke-width="2" marker-end="url(#g3-m-blue)"/>
    <text x="300" y="240" class="svg-ink" font-size="12">changes_requested → 重新 claim</text>

    <line x1="830" y1="154" x2="830" y2="290" class="svg-danger svg-dash" stroke-width="2" marker-end="url(#g3-m-danger)"/>
    <text x="842" y="240" class="svg-ink" font-size="12">blocked</text>
    <rect x="640" y="290" width="220" height="64" rx="12" class="svg-box-accent"/>
    <text x="750" y="316" text-anchor="middle" class="svg-ink" font-size="13">H2 · 人批准</text>
    <text x="750" y="338" text-anchor="middle" class="svg-ink" font-size="12">一次性 capability token</text>

    <text x="700" y="190" text-anchor="end" class="svg-ink" font-size="12">verified → merged</text>
    <text x="45" y="425" class="svg-ink" font-size="12">六边形 = 门禁　　蓝框 = 执行者　　青框 = Harness 工件/门禁</text>
  </svg>
  <figcaption><strong>读法：</strong>门禁不是建议；没有 G0 证据，G3 不会产生 verdict；blocked 只能走 H2，不能在流水线里就地放行。</figcaption>
</figure>
```

### 原型 4 · 信任链与伪造点（trust chain with forgery points）

- **用途**：说明“文件的写入者与判定者必须分离”，并标出最容易被自证的三个点。
- **何时用**：第 3 章信任模型、第 8 章验证、第 14 章安全。
- **何时不用**：讲正常流程时（改用流水线）；讲权限表时（改用矩阵）。
- **必备标签**：每个工件的写入者、每条链路的传递物、伪造点的条件（“若由谁写”）。

```html
<figure class="figure">
  <span class="figure-label">图 3.1 · 信任链</span>
  <svg viewBox="0 0 920 460" role="img" aria-labelledby="g4-title g4-desc">
    <title id="g4-title">信任来自写入者分离，不来自文件存在</title>
    <desc id="g4-desc">intent 由人写，Work Order 与 evidence 由 Harness 写，verdict 由独立 verifier 写，G3 由 Harness 判定。三个伪造点分别是 executor 能写 evidence、verdict 非独立、跳过 attestation；任一点成立，整条链不能作为验收依据。</desc>
    <defs>
      <marker id="g4-m-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--ink-soft)"/>
      </marker>
    </defs>

    <text x="112" y="82" text-anchor="middle" class="svg-ink" font-size="12">人</text>
    <text x="282" y="82" text-anchor="middle" class="svg-ink" font-size="12">Harness</text>
    <text x="452" y="82" text-anchor="middle" class="svg-ink" font-size="12">Harness</text>
    <text x="622" y="82" text-anchor="middle" class="svg-ink" font-size="12">Verifier</text>
    <text x="792" y="82" text-anchor="middle" class="svg-ink" font-size="12">Harness</text>

    <rect x="40" y="95" width="145" height="72" rx="10" class="svg-box-accent"/>
    <text x="112" y="126" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">intent.json</text>
    <text x="112" y="148" text-anchor="middle" class="svg-ink" font-size="12">目标 / AC / 预算</text>

    <rect x="210" y="95" width="145" height="72" rx="10" class="svg-box-teal"/>
    <text x="282" y="126" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">WO + claim</text>
    <text x="282" y="148" text-anchor="middle" class="svg-ink" font-size="12">范围 / 尝试</text>

    <rect x="380" y="95" width="145" height="72" rx="10" class="svg-box-teal svg-dash"/>
    <text x="452" y="126" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">evidence</text>
    <text x="452" y="148" text-anchor="middle" class="svg-ink" font-size="12">命令 / 退出码 / 哈希</text>

    <rect x="550" y="95" width="145" height="72" rx="10" class="svg-box-teal svg-dash"/>
    <text x="622" y="126" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">verdict</text>
    <text x="622" y="148" text-anchor="middle" class="svg-ink" font-size="12">pass / findings</text>

    <rect x="720" y="95" width="145" height="72" rx="10" class="svg-box-teal" stroke-width="2.5"/>
    <text x="792" y="126" text-anchor="middle" class="svg-mono svg-ink" style="font-size:13px">G3</text>
    <text x="792" y="148" text-anchor="middle" class="svg-ink" font-size="12">匹配才放行</text>

    <line x1="185" y1="131" x2="210" y2="131" class="svg-line" stroke-width="2" marker-end="url(#g4-m-ink)"/>
    <line x1="355" y1="131" x2="380" y2="131" class="svg-line" stroke-width="2" marker-end="url(#g4-m-ink)"/>
    <line x1="525" y1="131" x2="550" y2="131" class="svg-line" stroke-width="2" marker-end="url(#g4-m-ink)"/>
    <line x1="695" y1="131" x2="720" y2="131" class="svg-line" stroke-width="2" marker-end="url(#g4-m-ink)"/>

    <line x1="445" y1="198" x2="459" y2="212" class="svg-danger" stroke-width="2.5"/>
    <line x1="459" y1="198" x2="445" y2="212" class="svg-danger" stroke-width="2.5"/>
    <line x1="615" y1="198" x2="629" y2="212" class="svg-danger" stroke-width="2.5"/>
    <line x1="629" y1="198" x2="615" y2="212" class="svg-danger" stroke-width="2.5"/>
    <line x1="785" y1="198" x2="799" y2="212" class="svg-danger" stroke-width="2.5"/>
    <line x1="799" y1="198" x2="785" y2="212" class="svg-danger" stroke-width="2.5"/>

    <text x="452" y="238" text-anchor="middle" class="svg-ink" font-size="12">若 executor 能写</text>
    <text x="622" y="238" text-anchor="middle" class="svg-ink" font-size="12">若 verdict 非独立</text>
    <text x="792" y="238" text-anchor="middle" class="svg-ink" font-size="12">若跳过 attestation</text>

    <rect x="40" y="285" width="825" height="90" rx="14" class="svg-box-danger"/>
    <text x="60" y="318" class="svg-ink" font-size="15">信任不来自文件存在，而来自写入者与判定者的分离。</text>
    <text x="60" y="346" class="svg-ink" font-size="13">任何一环由被验证方自证，整条链就不能作为验收依据。</text>
  </svg>
  <figcaption><strong>读法：</strong>链上的每个工件都能被检查，但只有“谁写的”决定它能不能算证据；三个 × 就是失效条件，不是攻击演示。</figcaption>
</figure>
```

### 原型 5 · 范围 / 声称边界（scope / claim boundary）

- **用途**：展示仓库、run、`owned_files`、claim 四层边界，以及越界必须升级。
- **何时用**：第 5 章 Intent、第 6 章 WO、第 14 章安全、附录 A。
- **何时不用**：讲文件系统隔离时（那是沙箱，不是本书的承诺）。
- **必备标签**：每层边界的来源（仓库 / intent / WO / claim）、越界动作、禁止规则。

```html
<figure class="figure">
  <span class="figure-label">图 6.1 · 四层范围</span>
  <svg viewBox="0 0 920 420" role="img" aria-labelledby="g5-title g5-desc">
    <title id="g5-title">claim 之内是自由，claim 之外是升级</title>
    <desc id="g5-desc">仓库边界不等于沙箱；run 边界由 intent 定义；WO.owned_files 精确列出可写文件；claim 进一步缩小到本次尝试。任何越过 owned_files 的写入被 capability deny，越界请求进入 H2；外部系统还需要一次性 token。</desc>
    <defs>
      <marker id="g5-m-danger" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--danger)"/>
      </marker>
    </defs>

    <rect x="50" y="60" width="620" height="290" rx="16" class="svg-box" stroke-dasharray="7 5"/>
    <text x="66" y="84" class="svg-ink" font-size="14">仓库根（不是沙箱）</text>

    <rect x="80" y="90" width="560" height="230" rx="14" class="svg-box-accent"/>
    <text x="96" y="114" class="svg-ink" font-size="14">run 边界（intent 定义）</text>

    <rect x="110" y="130" width="330" height="160" rx="12" class="svg-box-teal"/>
    <text x="126" y="154" class="svg-mono svg-ink" style="font-size:12px">WO.owned_files</text>

    <rect x="140" y="175" width="270" height="80" rx="10" class="svg-box-blue"/>
    <text x="156" y="199" class="svg-ink" font-size="13">本次 claim 可写范围</text>
    <text x="275" y="228" text-anchor="middle" class="svg-ink" font-size="12">精确文件，无目录前缀</text>

    <text x="126" y="278" class="svg-ink" font-size="12">越界 → capability deny</text>
    <text x="96" y="305" class="svg-ink" font-size="12">run 内的写入仍受 claim 约束</text>

    <line x1="410" y1="215" x2="662" y2="215" class="svg-danger svg-dash" stroke-width="2" marker-end="url(#g5-m-danger)"/>
    <line x1="655" y1="208" x2="669" y2="222" class="svg-danger" stroke-width="2.5"/>
    <line x1="669" y1="208" x2="655" y2="222" class="svg-danger" stroke-width="2.5"/>
    <text x="500" y="203" text-anchor="middle" class="svg-ink" font-size="12">任何出界动作都走 H2，不走静默允许</text>

    <rect x="690" y="90" width="180" height="60" rx="10" class="svg-box-accent"/>
    <text x="780" y="114" text-anchor="middle" class="svg-ink" font-size="13">出界请求</text>
    <text x="780" y="134" text-anchor="middle" class="svg-ink" font-size="12">→ H2 升级</text>

    <rect x="690" y="170" width="180" height="60" rx="10" class="svg-box-teal svg-dash"/>
    <text x="780" y="194" text-anchor="middle" class="svg-ink" font-size="13">外部系统</text>
    <text x="780" y="214" text-anchor="middle" class="svg-ink" font-size="12">→ capability token</text>

    <rect x="690" y="250" width="180" height="60" rx="10" class="svg-box-danger"/>
    <text x="780" y="274" text-anchor="middle" class="svg-ink" font-size="13">自证证据</text>
    <text x="780" y="294" text-anchor="middle" class="svg-ink" font-size="12">→ 不算证据</text>
  </svg>
  <figcaption><strong>读法：</strong>范围是嵌套的，不是并列的；claim 是最小自由区，越往外越需要授权，越界不是“更努力”，而是 H2。</figcaption>
</figure>
```

### 原型 6 · 带限位的反馈环（feedback loop with limits）

- **用途**：展示重试回路，以及三个预算字段如何把回路截断为 `paused`。
- **何时用**：第 11 章 loop control、第 16 章失败模式。
- **何时不用**：讲权限时（改用决策树）；讲一次正常执行时（改用流水线）。
- **必备标签**：回流条件、限制字段、耗尽后的行为、恢复入口。

```html
<figure class="figure">
  <span class="figure-label">图 11.1 · 重试与预算</span>
  <svg viewBox="0 0 920 440" role="img" aria-labelledby="g6-title g6-desc">
    <title id="g6-title">重试被允许，但尝试次数、人类轮次和截止时间把它截断</title>
    <desc id="g6-desc">claim、executor、G0、verifier、G3 构成一个回路；changes_requested 回到 claim。intent.budget 只有三个字段；任一耗尽时 run 变为 paused，拒绝写入，允许 stop、accept、abandon，恢复只能通过 budget-grant 追加 grants。</desc>
    <defs>
      <marker id="g6-m-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--ink-soft)"/>
      </marker>
      <marker id="g6-m-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--blue)"/>
      </marker>
    </defs>

    <rect x="60" y="85" width="120" height="64" rx="10" class="svg-box-teal"/>
    <text x="120" y="111" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">claim</text>
    <text x="120" y="132" text-anchor="middle" class="svg-ink" font-size="12">L2</text>

    <rect x="235" y="85" width="120" height="64" rx="10" class="svg-box-blue"/>
    <text x="295" y="111" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">executor</text>
    <text x="295" y="132" text-anchor="middle" class="svg-ink" font-size="12">L1</text>

    <path d="M424 85 L516 85 L530 117 L516 149 L424 149 L410 117 Z" class="svg-box-teal" stroke-width="2.5"/>
    <text x="470" y="116" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">G0</text>
    <text x="470" y="136" text-anchor="middle" class="svg-ink" font-size="12">证据</text>

    <rect x="585" y="85" width="120" height="64" rx="10" class="svg-box-blue"/>
    <text x="645" y="111" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">verifier</text>
    <text x="645" y="132" text-anchor="middle" class="svg-ink" font-size="12">独立</text>

    <path d="M774 85 L866 85 L880 117 L866 149 L774 149 L760 117 Z" class="svg-box-teal" stroke-width="2.5"/>
    <text x="820" y="116" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">G3</text>
    <text x="820" y="136" text-anchor="middle" class="svg-ink" font-size="12">放行</text>

    <line x1="180" y1="117" x2="235" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g6-m-ink)"/>
    <line x1="355" y1="117" x2="410" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g6-m-ink)"/>
    <line x1="530" y1="117" x2="585" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g6-m-ink)"/>
    <line x1="705" y1="117" x2="760" y2="117" class="svg-line" stroke-width="2" marker-end="url(#g6-m-ink)"/>

    <path d="M820 149 V235 H120 V149" class="svg-blue svg-dash" stroke-width="2" marker-end="url(#g6-m-blue)"/>
    <text x="300" y="225" class="svg-ink" font-size="12">changes_requested｜重新 claim</text>
    <text x="470" y="258" text-anchor="middle" class="svg-ink" font-size="12">same fingerprint × cap → paused</text>

    <rect x="50" y="285" width="830" height="80" rx="12" class="svg-box-teal"/>
    <text x="70" y="313" class="svg-ink" font-size="14">intent.budget（只有三个字段，其余全部派生）</text>
    <rect x="70" y="323" width="240" height="30" rx="8" class="svg-box"/>
    <text x="190" y="343" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">max_attempts 10</text>
    <rect x="330" y="323" width="240" height="30" rx="8" class="svg-box"/>
    <text x="450" y="343" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">max_human_rounds 6</text>
    <rect x="590" y="323" width="270" height="30" rx="8" class="svg-box"/>
    <text x="725" y="343" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">deadline_seconds 172800</text>

    <text x="60" y="408" class="svg-ink" font-size="12">耗尽 → paused：拒绝写入，允许 stop / accept / abandon；恢复只走 budget-grant（追加 grants，不改 intent）。</text>
  </svg>
  <figcaption><strong>读法：</strong>回路不是无限循环；限制来自签过的预算，暂停由脚本判定，模型不能自行续期。</figcaption>
</figure>
```

### 原型 7 · 星型拓扑 / 角色图（star topology）

- **用途**：讲清人类、PM、executor、verifier、账本与 Harness 之间的权威/报告通道。
- **何时用**：第 13 章角色、第 15 章运行、第 18 章评估协作。
- **何时不用**：讲一次具体任务流时（改用流水线）；讲状态时（改用生命周期）。
- **必备标签**：每个角色“拥有什么”、实线/虚线/双箭头的含义、verifier 的独立性。

```html
<figure class="figure">
  <span class="figure-label">图 13.1 · 角色与通道</span>
  <svg viewBox="0 0 920 480" role="img" aria-labelledby="g7-title g7-desc">
    <title id="g7-title">权威属于层，不属于角色</title>
    <desc id="g7-desc">人只签 intent、处理 H2、做 H3；PM agent 运行循环但只能调用 harness 脚本；executor 在 L1 写 owned_files；verifier 用独立上下文只读判定；project ledger 只在 H3 closeout 发布。实线是授权与派发，虚线是报告与证据，双箭头是 PM 与 Harness 的持续通道。</desc>
    <defs>
      <marker id="g7-m-accent" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--accent)"/>
      </marker>
      <marker id="g7-m-teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--teal)"/>
      </marker>
      <marker id="g7-m-blue" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--blue)"/>
      </marker>
      <marker id="g7-m-blue-start" viewBox="0 0 10 10" refX="1" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--blue)"/>
      </marker>
    </defs>

    <rect x="350" y="200" width="200" height="80" rx="14" class="svg-box-teal" stroke-width="2.5"/>
    <text x="450" y="230" text-anchor="middle" class="svg-label" style="font-size:16px">L2 Harness</text>
    <text x="450" y="256" text-anchor="middle" class="svg-ink" font-size="12">state · gates · evidence</text>

    <rect x="350" y="60" width="200" height="60" rx="12" class="svg-box-accent"/>
    <text x="450" y="86" text-anchor="middle" class="svg-label" style="font-size:16px">L3 Human</text>
    <text x="450" y="106" text-anchor="middle" class="svg-ink" font-size="12">intent · H2 · H3</text>

    <rect x="40" y="210" width="180" height="60" rx="12" class="svg-box-blue"/>
    <text x="130" y="236" text-anchor="middle" class="svg-label" style="font-size:15px">PM agent</text>
    <text x="130" y="256" text-anchor="middle" class="svg-ink" font-size="12">运行循环</text>

    <rect x="200" y="390" width="180" height="60" rx="12" class="svg-box-blue"/>
    <text x="290" y="416" text-anchor="middle" class="svg-label" style="font-size:15px">executor</text>
    <text x="290" y="436" text-anchor="middle" class="svg-ink" font-size="12">写 owned_files</text>

    <rect x="520" y="390" width="180" height="60" rx="12" class="svg-box-blue"/>
    <text x="610" y="416" text-anchor="middle" class="svg-label" style="font-size:15px">verifier</text>
    <text x="610" y="436" text-anchor="middle" class="svg-ink" font-size="12">独立上下文</text>

    <rect x="700" y="210" width="160" height="60" rx="12" class="svg-box-teal svg-dash"/>
    <text x="780" y="236" text-anchor="middle" class="svg-label" style="font-size:14px">project ledger</text>
    <text x="780" y="256" text-anchor="middle" class="svg-ink" font-size="12">REQ / TODO</text>

    <line x1="450" y1="120" x2="450" y2="200" class="svg-accent" stroke-width="2" marker-end="url(#g7-m-accent)"/>
    <text x="440" y="166" text-anchor="end" class="svg-ink" font-size="12">签 intent / 批 H2</text>
    <line x1="470" y1="200" x2="470" y2="120" class="svg-teal svg-dash" stroke-width="2" marker-end="url(#g7-m-teal)"/>
    <text x="480" y="166" class="svg-ink" font-size="12">卡片 / 状态</text>

    <line x1="220" y1="240" x2="350" y2="240" class="svg-blue" stroke-width="2" marker-start="url(#g7-m-blue-start)" marker-end="url(#g7-m-blue)"/>
    <text x="285" y="228" text-anchor="middle" class="svg-ink" font-size="12">status / 脚本</text>

    <line x1="390" y1="280" x2="290" y2="390" class="svg-blue" stroke-width="2" marker-end="url(#g7-m-blue)"/>
    <text x="318" y="345" text-anchor="end" class="svg-ink" font-size="12">派发 WO</text>
    <line x1="380" y1="400" x2="440" y2="280" class="svg-teal" stroke-width="2" marker-end="url(#g7-m-teal)"/>
    <text x="448" y="350" class="svg-ink" font-size="12">diff + evidence</text>

    <line x1="510" y1="280" x2="610" y2="390" class="svg-blue" stroke-width="2" marker-end="url(#g7-m-blue)"/>
    <text x="572" y="345" text-anchor="end" class="svg-ink" font-size="12">独立判定</text>
    <line x1="520" y1="400" x2="460" y2="280" class="svg-teal" stroke-width="2" marker-end="url(#g7-m-teal)"/>
    <text x="452" y="372" text-anchor="end" class="svg-ink" font-size="12">verdict</text>

    <line x1="550" y1="240" x2="700" y2="240" class="svg-teal svg-dash" stroke-width="2" marker-end="url(#g7-m-teal)"/>
    <text x="625" y="228" text-anchor="middle" class="svg-ink" font-size="12">H3 发布</text>

    <text x="450" y="472" text-anchor="middle" class="svg-ink" font-size="12">实线 = 授权/派发　　虚线 = 报告/证据　　双箭头 = 持续通道</text>
  </svg>
  <figcaption><strong>读法：</strong>所有通道都经过 Harness；executor 与 verifier 之间没有直接连线，这是独立性在图上最直接的证据。</figcaption>
</figure>
```

### 原型 8 · 决策树（decision tree）

- **用途**：把“什么时候必须找人”写成可执行的三次判断。
- **何时用**：第 5 章 H2、第 13 章角色边界、第 14 章安全。
- **何时不用**：讲状态迁移时（改用生命周期）；讲概率/权衡时（改用 2×2）。
- **必备标签**：每个问题的判断条件、是/否分支、三个触发器的代码原名、批准后得到什么。

```html
<figure class="figure">
  <span class="figure-label">图 5.1 · 三个升级触发器</span>
  <svg viewBox="0 0 920 500" role="img" aria-labelledby="g8-title g8-desc">
    <title id="g8-title">只有三个条件会把人叫回来，其余默认由 Harness 放行</title>
    <desc id="g8-desc">动作不可逆、超出 owned_files 或 intent.non_goals、规格有歧义，三者任一成立就进入 H2；否则由 L1 执行。H2 批准只发一次性 capability token，重放、过期、diff 变化都会 fail closed。</desc>
    <defs>
      <marker id="g8-m-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--ink-soft)"/>
      </marker>
      <marker id="g8-m-accent" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--accent)"/>
      </marker>
    </defs>

    <rect x="310" y="40" width="280" height="48" rx="12" class="svg-box"/>
    <text x="450" y="70" text-anchor="middle" class="svg-ink" font-size="14">Agent 想执行一个动作</text>

    <rect x="310" y="120" width="280" height="48" rx="12" class="svg-box"/>
    <text x="450" y="150" text-anchor="middle" class="svg-ink" font-size="14">动作不可逆？</text>
    <rect x="690" y="120" width="170" height="48" rx="12" class="svg-box-accent"/>
    <text x="775" y="150" text-anchor="middle" class="svg-ink" font-size="13">H2 · irreversible</text>

    <rect x="310" y="210" width="280" height="60" rx="12" class="svg-box"/>
    <text x="450" y="236" text-anchor="middle" class="svg-ink" font-size="14">超出 owned_files？</text>
    <text x="450" y="256" text-anchor="middle" class="svg-ink" font-size="12">或 intent.non_goals</text>
    <rect x="690" y="210" width="170" height="60" rx="12" class="svg-box-accent"/>
    <text x="775" y="236" text-anchor="middle" class="svg-ink" font-size="13">H2 · out_of_scope</text>
    <text x="775" y="256" text-anchor="middle" class="svg-ink" font-size="12">越界请求</text>

    <rect x="310" y="315" width="280" height="60" rx="12" class="svg-box"/>
    <text x="450" y="341" text-anchor="middle" class="svg-ink" font-size="14">规格有歧义？</text>
    <text x="450" y="361" text-anchor="middle" class="svg-ink" font-size="12">多个合理解释</text>
    <rect x="690" y="315" width="170" height="60" rx="12" class="svg-box-accent"/>
    <text x="775" y="341" text-anchor="middle" class="svg-ink" font-size="13">H2 · spec_ambiguous</text>
    <text x="775" y="361" text-anchor="middle" class="svg-ink" font-size="12">先对齐再执行</text>

    <rect x="330" y="415" width="240" height="52" rx="12" class="svg-box-blue"/>
    <text x="450" y="447" text-anchor="middle" class="svg-ink" font-size="14">允许执行 · L1</text>

    <line x1="450" y1="88" x2="450" y2="120" class="svg-line" stroke-width="2" marker-end="url(#g8-m-ink)"/>
    <line x1="590" y1="144" x2="690" y2="144" class="svg-accent" stroke-width="2" marker-end="url(#g8-m-accent)"/>
    <text x="640" y="134" text-anchor="middle" class="svg-ink" font-size="12">是</text>
    <line x1="450" y1="168" x2="450" y2="210" class="svg-line" stroke-width="2" marker-end="url(#g8-m-ink)"/>
    <text x="462" y="193" class="svg-ink" font-size="12">否</text>

    <line x1="590" y1="240" x2="690" y2="240" class="svg-accent" stroke-width="2" marker-end="url(#g8-m-accent)"/>
    <text x="640" y="230" text-anchor="middle" class="svg-ink" font-size="12">是</text>
    <line x1="450" y1="270" x2="450" y2="315" class="svg-line" stroke-width="2" marker-end="url(#g8-m-ink)"/>
    <text x="462" y="297" class="svg-ink" font-size="12">否</text>

    <line x1="590" y1="345" x2="690" y2="345" class="svg-accent" stroke-width="2" marker-end="url(#g8-m-accent)"/>
    <text x="640" y="335" text-anchor="middle" class="svg-ink" font-size="12">是</text>
    <line x1="450" y1="375" x2="450" y2="415" class="svg-line" stroke-width="2" marker-end="url(#g8-m-ink)"/>
    <text x="462" y="400" class="svg-ink" font-size="12">否</text>

    <text x="450" y="490" text-anchor="middle" class="svg-ink" font-size="12">H2 批准只发一次性 token：重放、过期、diff 变化都 fail closed</text>
  </svg>
  <figcaption><strong>读法：</strong>三个问题共用一条“否”路径；只要有一个“是”，就停在 H2，不存在“先做了再补批准”。</figcaption>
</figure>
```

### 原型 9 · 2×2 权衡矩阵（matrix）

- **用途**：把一个策略判断写成两个轴，避免“什么都重要”。
- **何时用**：第 2 章第一性原理、第 16 章失败模式、第 17 章扩展点选择。
- **何时不用**：两个轴不是连续量时；或者读者需要精确数值时（改用表格）。
- **必备标签**：两个轴的名称与方向、四个象限的策略、每个示例点的动作名。

```html
<figure class="figure">
  <span class="figure-label">图 2.1 · 委托的四个象限</span>
  <svg viewBox="0 0 920 460" role="img" aria-labelledby="g9-title g9-desc">
    <title id="g9-title">影响越大、越难验证，越应该由人保留决定权</title>
    <desc id="g9-desc">横轴是可验证性，纵轴是不可逆性与影响半径。左上高风险难验证，禁止或必须人签；右上高风险可验证，可委托但需独立验证；左下低风险难验证，只做探索；右下低风险可验证，可自动化。</desc>
    <defs>
      <marker id="g9-m-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--ink-soft)"/>
      </marker>
    </defs>

    <rect x="170" y="70" width="325" height="145" class="svg-box-danger"/>
    <rect x="495" y="70" width="325" height="145" class="svg-box-accent"/>
    <rect x="170" y="215" width="325" height="145" class="svg-box"/>
    <rect x="495" y="215" width="325" height="145" class="svg-box"/>

    <line x1="170" y1="215" x2="820" y2="215" class="svg-line" stroke-width="1.5"/>
    <line x1="495" y1="70" x2="495" y2="360" class="svg-line" stroke-width="1.5" stroke-dasharray="4 4"/>

    <text x="190" y="96" class="svg-ink" font-size="14">禁止 / 必须人签</text>
    <text x="515" y="96" class="svg-ink" font-size="14">可委托，独立验证</text>
    <text x="190" y="241" class="svg-ink" font-size="14">探索区：只读 / 草稿</text>
    <text x="515" y="241" class="svg-ink" font-size="14">可自动化</text>

    <line x1="160" y1="370" x2="830" y2="370" class="svg-line" stroke-width="1.5" marker-end="url(#g9-m-ink)"/>
    <text x="745" y="400" class="svg-ink" font-size="13">可验证性 →</text>
    <line x1="160" y1="370" x2="160" y2="60" class="svg-line" stroke-width="1.5" marker-end="url(#g9-m-ink)"/>
    <text x="120" y="215" class="svg-ink" font-size="13" transform="rotate(-90 120 215)" text-anchor="middle">不可逆性 / 影响半径 →</text>

    <circle cx="300" cy="130" r="5" class="svg-ink"/>
    <text x="312" y="135" class="svg-ink" font-size="12">删生产数据</text>
    <circle cx="660" cy="130" r="5" class="svg-ink"/>
    <text x="672" y="135" class="svg-ink" font-size="12">强制推送</text>
    <circle cx="700" cy="180" r="5" class="svg-ink"/>
    <text x="712" y="185" class="svg-ink" font-size="12">部署</text>
    <circle cx="660" cy="300" r="5" class="svg-ink"/>
    <text x="672" y="305" class="svg-ink" font-size="12">改文档</text>
    <circle cx="730" cy="330" r="5" class="svg-ink"/>
    <text x="742" y="335" class="svg-ink" font-size="12">跑测试</text>
    <circle cx="300" cy="300" r="5" class="svg-ink"/>
    <text x="312" y="305" class="svg-ink" font-size="12">探索性重构</text>

    <text x="450" y="440" text-anchor="middle" class="svg-ink" font-size="12">颜色只是辅助：每个象限都写出策略，每个点都标出动作名。</text>
  </svg>
  <figcaption><strong>读法：</strong>同一个动作落在不同象限，策略就不同；轴是连续的，象限只是决策分界，不是精确定义。</figcaption>
</figure>
```

### 原型 10 · 时间线 / 日志（timeline / journal）

- **用途**：展示一次 run 的事实顺序，区分人类事件、Harness 事件与产物。
- **何时用**：第 10 章收口、第 12 章可观测性、第 15 章完整运行、附录 E。
- **何时不用**：讲失败分支时（改用生命周期或流水线）。
- **必备标签**：事件顺序、执行者、产物路径、门禁 id、终态事件、事实源。

```html
<figure class="figure">
  <span class="figure-label">图 10.1 · 一次 Run 的事件链</span>
  <svg viewBox="0 0 920 360" role="img" aria-labelledby="g10-title g10-desc">
    <title id="g10-title">一次 Run 的六个事实点，从签 intent 到 H3 closeout</title>
    <desc id="g10-desc">H1 签署 intent；Harness 记录 claim；G0 收集证据；G3 产生独立 verdict；G0-R 做整跑检查；H3 接受并执行 closeout。时间线由 events.jsonl 生成，是 read model，不能反过来授权动作。</desc>
    <defs>
      <marker id="g10-m-ink" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
        <path d="M0 0 L10 5 L0 10 z" style="fill:var(--ink-soft)"/>
      </marker>
    </defs>

    <line x1="60" y1="175" x2="850" y2="175" class="svg-line" stroke-width="2" marker-end="url(#g10-m-ink)"/>

    <circle cx="120" cy="175" r="6" class="svg-accent"/>
    <line x1="120" y1="175" x2="120" y2="140" class="svg-accent" stroke-width="1.5"/>
    <text x="120" y="98" text-anchor="middle" class="svg-ink" font-size="13">H1 签 intent</text>
    <text x="120" y="120" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">intent.json</text>

    <circle cx="250" cy="175" r="6" class="svg-teal"/>
    <line x1="250" y1="175" x2="250" y2="212" class="svg-teal" stroke-width="1.5"/>
    <text x="250" y="232" text-anchor="middle" class="svg-ink" font-size="13">claim WO</text>
    <text x="250" y="254" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">run.json</text>

    <circle cx="380" cy="175" r="6" class="svg-teal"/>
    <line x1="380" y1="175" x2="380" y2="140" class="svg-teal" stroke-width="1.5"/>
    <text x="380" y="98" text-anchor="middle" class="svg-ink" font-size="13">G0 收集证据</text>
    <text x="380" y="120" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">evidence/WO-003</text>

    <circle cx="510" cy="175" r="6" class="svg-teal"/>
    <line x1="510" y1="175" x2="510" y2="212" class="svg-teal" stroke-width="1.5"/>
    <text x="510" y="232" text-anchor="middle" class="svg-ink" font-size="13">G3 独立判定</text>
    <text x="510" y="254" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">verdicts/WO-003</text>

    <circle cx="640" cy="175" r="6" class="svg-teal"/>
    <line x1="640" y1="175" x2="640" y2="140" class="svg-teal" stroke-width="1.5"/>
    <text x="640" y="98" text-anchor="middle" class="svg-ink" font-size="13">G0-R 整跑</text>
    <text x="640" y="120" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">integration/evidence</text>

    <circle cx="780" cy="175" r="6" class="svg-accent"/>
    <line x1="780" y1="175" x2="780" y2="212" class="svg-accent" stroke-width="1.5"/>
    <text x="780" y="232" text-anchor="middle" class="svg-ink" font-size="13">H3 验收 + closeout</text>
    <text x="780" y="254" text-anchor="middle" class="svg-mono svg-ink" style="font-size:12px">closeout/journal</text>

    <text x="450" y="325" text-anchor="middle" class="svg-ink" font-size="12">events.jsonl 是事实源；时间线是 read model，不能反过来授权动作。</text>
  </svg>
  <figcaption><strong>读法：</strong>accent 圆点是人做的决定，teal 圆点是 Harness 产出的事实；顺序由日志决定，不由叙述决定。</figcaption>
</figure>
```

---

## 5. SVG 技术规则

### 5.1 骨架

```html
<figure class="figure">
  <span class="figure-label">图 X.Y · 论点短语</span>
  <svg viewBox="0 0 920 460" role="img" aria-labelledby="figXY-title figXY-desc">
    <title id="figXY-title">一句可判断真假的 claim</title>
    <desc id="figXY-desc">三句话：谁在做什么；箭头方向；读者应得出的结论。</desc>
    <defs><!-- 每个 marker 的 id 都以 figXY- 开头 --></defs>
    <!-- 图形 -->
  </svg>
  <figcaption><strong>读法：</strong>一句 claim；必要时再加一句边界。</figcaption>
</figure>
```

### 5.2 必须遵守

| # | 规则 | 原因 |
|---|---|---|
| T1 | 只写 `viewBox`，不写 `width` / `height`；由 `.figure svg { width:100% }` 控制 | 保证响应式与打印缩放 |
| T2 | `role="img"` + `<title>` + `<desc>`，`aria-labelledby` 同时引用两者 | 屏幕阅读器可读；`check_book.py` 只检查 title，desc 靠人工 |
| T3 | 所有 `id` 加图前缀（`fig4-1-title`、`fig4-1-m-accent`） | SVG id 是文档级的；两图同名会导致 marker 串用 |
| T4 | marker 的填充用 `style="fill:var(--accent)"`，不用 `fill="var(--accent)"` | `var()` 写在 presentation attribute 上在部分 WebKit 版本不可靠 |
| T5 | 不给带 class 的 `<text>` 写 `font-size` 属性 | CSS 类的 `font-size` 优先级高于 presentation attribute；写了也不生效（`index.html` 已踩） |
| T6 | 字号：标题 18–20，承重标签/正文 13–15（推荐 14），次要注释 12，等宽 13；`.svg-tiny`（9px）只用于刻度 | 920 宽缩到 6.5 英寸时，1 unit ≈ 0.51pt；14 units ≈ 7.1pt |
| T7 | 线宽：结构 1.5，主流程 2，强调/门禁 2.5；不小于 1.5 | 1px 在 300dpi 打印会断线 |
| T8 | 文本换行用 `<tspan x="…" dy="…">`；不用 `foreignObject` | 打印/PDF 对外来 HTML 支持不稳定 |
| T9 | 每行中文 ≤26 字（560px 宽）；窄框按 14px 字号、每 14px 约 1 字估算 | 避免文字溢出框 |
| T10 | 只用 `book.css` 的 class 与 CSS 变量；不写十六进制、不用外部字体/图片/滤镜/阴影 | 主题切换与离线可用 |
| T11 | 节点 ≤9、边 ≤12；超过就拆图 | 可读性上限 |
| T12 | 装饰性元素要么删除，要么写进 `<desc>`；不要让读者猜它的含义 | 图里每个像素都应有语义 |
| T13 | 对齐到 5 或 10 的网格；同行节点等高、等距 | 视觉噪声主要来自 1–3px 的错位 |
| T14 | 不做动画、不做 hover、不做交互 | 静态书 + 打印 + 离线 |

**最小标签字号（硬规则）**

- 承重标签（读者必须读懂才能跟上论证）：13–14px，推荐 14px。
- 次要注释（单位、图例补充、非关键说明）：12px。
- 12px 不得用于承重标签。判断标准：删掉这句话，读者是否还能复述图的结论；能，才是注释；不能，就必须 ≥13px。
- `.svg-tiny`（9px）只允许放刻度与坐标数字，且删掉不影响论证。

### 5.3 字号与打印的换算

按正文列宽 6.5 英寸、920 宽估算：

| SVG 字号 | 打印字号 | 用途 |
|---|---|---|
| 20 units | ≈10.2pt | 图内大标题 |
| 18 units | ≈9.2pt | 层名、分区标题 |
| 15 units | ≈7.6pt | 正文（推荐下限） |
| 14 units | ≈7.1pt | 正文（可接受） |
| 12 units | ≈6.1pt | 注释、刻度 |
| 9 units | ≈4.6pt | 不可读；禁止承载语义 |

如果一张 920 宽的图必须用 12 units 才能塞下内容，说明内容太多，应拆图，而不是继续缩字。

### 5.4 文本溢出与换行

- 框内单行中文上限 ≈ `框宽 / 字号 - 2`。例：150px 宽、14px 字，最多 8 个中文字。
- 超过两行的内容不要放进节点；把它移到图注或正文。
- 居中锚点（`text-anchor="middle"`）只用于 ≤8 个字的标签；长文本用左对齐（`x` 固定），否则两侧溢出不可控。
- 英文标识符优先用等宽字体，并允许比中文小 1 unit；不要把长路径放进节点，写 `evidence/WO-003` 即可。

### 5.5 深色模式

- 所有填充/描边/文字颜色都来自变量；切换 `data-theme="dark"` 后必须仍然成立。
- 浅色主题下 `--muted` 在彩色底上不达标（见 2.3）；深色主题下反而更清楚。**以浅色主题为验收基准**，因为它是默认主题，也是打印的近似。
- marker 的 `style="fill:var(--…)"` 在深色模式下会自动换色；不要给 marker 写死颜色。

### 5.6 打印

- 用 1.5px 以上线宽；细线在激光打印上会断。
- 不用白色字压在实色块上；打印机会把它变成浅灰。
- 图高建议 ≤420 units，保证图 + 图注能落在同一页；`.figure { break-inside: avoid }` 已经生效。
- 打印前切到浅色主题检查一遍。当前 `book.css` 的 `@media print :root` 覆盖不了 `html[data-theme="dark"]`（选择器优先级更高），深色主题直接打印会出现深底浅字。维护者应把打印变量写到 `html, html[data-theme="dark"]` 选择器下；在这个修复落地前，作者必须在浅色主题下打印验收。
- 灰度打印后仍要能区分：委托（实线）、证据（实线 + 不同层）、反馈（虚线）、阻断（虚线 + ×）。不能只靠色相。

---

## 6. 移动端与打印规则

### 6.1 三类图

| 类型 | 判据 | 手机策略 | 打印策略 |
|---|---|---|---|
| A · 简单 | ≤4 节点，`viewBox` 600–700 宽，正文 ≥18 units | 直接缩放；360px 下仍 ≥9px | 单页 |
| B · 中等 | 5–9 节点，920 宽 | 横向滚动，最小宽度 680px | 缩到列宽；正文 ≥15 units |
| C · 复杂 | >9 节点或 >12 条边 | 拆分，或提供纵向手机版 | 拆成两张 |

本书原型大多属于 B 类。**920 宽的图在 360px 手机上只有约 300px 可用宽度，缩放系数约 0.33**：14 units 的正文只剩约 4.6px，13 units 的层名只剩约 4.2px。因此 B 类图在手机上必须滚动或换版，不能靠“整体缩小”。

### 6.2 横向滚动（今天就能用，不需要改 CSS）

```html
<div style="overflow-x:auto; -webkit-overflow-scrolling:touch;" tabindex="0">
  <svg viewBox="0 0 920 460" style="min-width:680px" role="img" aria-labelledby="…">
    …
  </svg>
</div>
```

要点：

- `min-width` 让 SVG 在窄屏不继续缩小；用户左右拖动查看。
- 外层 `div` 加 `tabindex="0"`，键盘用户也能滚动。
- `.figure` 的 `overflow:hidden` 只裁外框，内部这个 `div` 自己滚动，不冲突。
- 滚动容器不要嵌套两层；一张图一个。

### 6.3 纵向手机版（推荐给主图）

主图（每章第一张、承担核心论证的图）应提供 380 宽的纵向变体：只保留主路径，≤6 个节点，正文 ≥16 units，自上而下排列。桌面版与手机版用两个 `<figure>`，由 CSS 切换：

```css
.figure-mobile { display: none; }
@media (max-width: 620px) {
  .figure-desktop { display: none; }
  .figure-mobile { display: block; }
}
@media print {
  .figure-mobile { display: none !important; }
  .figure-desktop { display: block !important; }
}
```

这段 CSS 需要维护者加入 `book.css`；在加入之前，作者用 6.2 的滚动方案，不要用两份图硬堆（会给屏幕阅读器读两遍）。

### 6.4 手机端禁止事项

- 不把 920 宽、9–13 units 文字的图直接塞进 `.figure` 就结束。
- 不用 `transform: scale()` 缩小整图。
- 不把图例放到图外很远的地方；手机上读者看不到图例就不会解码。
- 不依赖横屏提示（“请横屏查看”）作为唯一方案。

### 6.5 打印检查

1. 浅色主题下打印为 PDF。
2. 灰度打印一遍，确认虚线/×/文字仍能区分。
3. 检查图是否被分页切断（`.figure` 已有 `break-inside: avoid`）。
4. 检查最小字号是否 ≥7pt（对应 SVG 14 units）。
5. 深色主题打印一次，确认没有深底浅字（见 5.6）。

---

## 7. 视觉 QA 清单

### 7.1 单张图（作者自检 + 视觉编辑复核）

- [ ] `<title>` 是一个 claim，不是“示意图/架构图”。
- [ ] `<desc>` 与画面一致：节点数、方向、条件都能对上。
- [ ] 遮住正文，仍能读出 claim。
- [ ] 节点 ≤9，边 ≤12；没有第二个并列主张。
- [ ] 每个节点有“谁 + 做什么 + 产物”；每条边有方向 + 动词/条件。
- [ ] 颜色符合第 2 节；灰度打印仍能区分所有语义。
- [ ] 彩色底上的正文用 `svg-ink` / `svg-soft`，没有 muted 小字。
- [ ] 正文 ≥14 units，注释 ≥12 units；没有 9px 中文句子。
- [ ] 所有 id 带图前缀；marker 不与其他图重名。
- [ ] 文本没有溢出框；同行节点等高、等距。
- [ ] 手机：B/C 类图有滚动容器或纵向变体。
- [ ] 打印：浅色/深色各打一次；图不被分页切断。
- [ ] 没有外部字体、图片、`foreignObject`、滤镜、动画。
- [ ] 术语与代码逐字一致（`out_of_scope` 不写成“越界”；`G0-R` 不写成 `G0R`）。

### 7.2 单章

- [ ] 至少一张主图，承担本章核心 claim。
- [ ] 第一张图有图例或图注定义了编码。
- [ ] 图号连续（图 X.1、X.2…），正文有引用。
- [ ] 同一章内同一原型只用于同一类论证；不重复画同一结构。
- [ ] 图的顺序与论证顺序一致。
- [ ] 图注是 claim + 边界，不写“如图所示”。
- [ ] 本章所有图在 360px 下可读（滚动或变体）。

### 7.3 全书

- [ ] 一个颜色只有一个含义；一个原型只有一种布局。
- [ ] 跨章的层色、门禁形状、证据虚线一致。
- [ ] 每章主图都能在灰度下区分。
- [ ] 全书没有 9px 语义文字。
- [ ] `python3 docs/sancai/book/tools/check_book.py` 通过。
- [ ] 随机抽 6 章，在手机、浅色、深色、打印四种条件下各看一遍。

### 7.4 自动化能查与不能查

`tools/check_book.py` 已覆盖：

- 每页至少一个 `<svg>`；
- 每个 SVG 有 `<title>`（warning）；
- 同页重复 `id`（error）；
- 外部运行时依赖、断链、占位词；
- 24 个页面 registry。

它**不覆盖**：`<desc>` 质量、对比度、字号、文本溢出、箭头方向、移动端、打印、颜色语义。这些必须走 7.1–7.3 的人工检查。

---

## 8. 对现有 `index.html` 的审阅

审阅对象：`docs/sancai/book/index.html` 的图 0.1（封面，第 28–100 行）与图 0.2（全书地图，第 144–188 行）。未修改文件。

### P0 · 进入 G 审前必须修

**P0-1 标题承诺四个控制环，画面只有三个（且没有 H2）**
- 位置：`index.html:31` 的 `<title>`“三个平面与四个控制环”、`:32` 的 `<desc>`“四个控制环分别处理意图、升级、验收和运行控制”；画面 `:90–:95` 只有 H1、G0/G3、L1 三个徽标，`:80–:87` 只有 H1/H3 与派发/证据四条边，全图没有 H2。
- 问题：可访问名称与像素不一致；盲人读者听到四个环，明眼读者看到三个，图注 `:99` 又说“三个位置”。这是 P4（真实）失败。
- 修法：二选一。要么补 H2：在左侧徽标列加 `H2`，画一条从 L2 到 L3 的 danger 虚线并标 `irreversible / out_of_scope / spec_ambiguous`；要么把 title/desc 改为“三个控制环”，并把“升级”从 desc 移除。图注同步改。

**P0-2 封面图在手机上不可读**
- 位置：`index.html:30`（`viewBox="0 0 920 540"`）；`assets/book.css:439–442`（`width:100%`）；`assets/book.css:680–689`（620px 以下只减 padding，没有滚动或变体）。
- 问题：360px 手机上内容宽约 300px，缩放系数约 0.33；`.svg-label` 13px → 约 4.3px，`.svg-tiny` 9px → 约 3px。封面是全书“视觉优先”的第一证据，却在最常见的设备上失效。
- 修法：给图 0.1 和图 0.2 加 6.2 的滚动容器（`overflow-x:auto` + `min-width:680px` + `tabindex="0"`），并为主图提供 380 宽纵向版；同时把语义文字提到 ≥14 units。长期方案是把 6.3 的 `.figure-mobile` 规则加入 `book.css`。

### P1 · 应当修

**P1-1 H3 验收箭头用了 Harness 色**
- 位置：`index.html:82–83`，`class="svg-teal"` + `arrow-teal`，标签“H3 验收”。
- 问题：teal 在本图同时是 L2 容器色（`:55`）和证据色（`:86`）。H3 是人的决定，按第 2.2 节必须用 accent；现在读起来像“Harness 把验收结果交给人类批准”，因果方向含糊。
- 修法：改成 `class="svg-accent"` + `marker-end="url(#arrow)"`；H3 徽标（`:95` 附近）也统一为 accent。

**P1-2 `font-size` 属性被 CSS 覆盖，层名实际只有 13px**
- 位置：`index.html:46`、`:56`、`:74`，`class="svg-label" font-size="17"`。
- 问题：`book.css:478` 的 `.svg-label { font-size:13px }` 优先级高于 presentation attribute，17 不生效；作者以为放大了，实际没有。
- 修法：改成 `style="font-size:18px"`（inline style 才能覆盖类），或新增 `.svg-figure-title` 类。

**P1-3 彩色底上的正文对比度不足**
- 位置：`index.html:57`（L2 描述）、`:62–63`、`:68–69`（L2 四块）、`:70`（L2 说明），都用了 `.svg-small`（muted `#6c777e`）压在 `.svg-box-teal`（`#d8ece8`）上。
- 问题：对比度约 3.7:1，低于 WCAG AA 对 10.5px 正文要求的 4.5:1；深色模式反而达标，所以浅色主题是盲区。
- 修法：彩色框内改用 `class="svg-ink"` 或 `class="svg-soft"`，字号 14；muted 只留给画布上的非关键注释。

**P1-4 用 9px 排整句中文**
- 位置：`index.html:52`、`:70`、`:156`、`:185`。
- 问题：9px 中文在屏幕上已难读，打印约 4.7pt；而且 `:70` 与图注 `:99`、正文重复，`:185` 与“路径 A”重复。
- 修法：把整句移到 `<figcaption>` 或正文；图内只保留短语（≤8 字）。必须留在图内的，用 12–14 units。

**P1-5 marker 颜色写在 presentation attribute 上**
- 位置：`index.html:35`、`:38`、`:151`，`fill="var(--accent)"` / `fill="var(--teal)"` / `fill="var(--line-strong)"`。
- 问题：`var()` 在 presentation attribute 上的解析在部分 WebKit 版本不可靠，箭头可能变黑或丢失颜色。
- 修法：改为 `style="fill:var(--accent)"` 等；深色模式会自动跟随。

**P1-6 徽标列混了三个轴**
- 位置：`index.html:90–95`，徽标依次是 `H1`（人类触点）、`G0/G3`（门禁对）、`L1`（层）。
- 问题：同一列里三个标签不属于同一分类维度，读者无法建立“这一列是什么”的预期。
- 修法：统一为人类触点（H1/H2/H3），或统一为门禁（G0/G3/G0-R），或统一为层（L3/L2/L1）；不要混。

**P1-7 控制流是一根单向灰线，箭头却是 accent**
- 位置：`index.html:96–97`，`class="svg-line svg-dash"` + `marker-end="url(#arrow)"`，标签“控制流”。
- 问题：线是灰的、箭头是琥珀的，颜色不一致；路径从 H1 徽标下到 L1 徽标上，是单向，不是“流”或“环”；与正文“四个控制环”也不对应。
- 修法：要么画成闭合回路（L1 → L2 → L3 再回到 L1），用统一的 danger/ink 色；要么改标签为“策略下行”，并另画一条“证据上行”，不要叫“控制流”。

**P1-8 全书地图的横线被读成时间顺序**
- 位置：`index.html:155–156`，从 x=80 到 x=840 的横线 + 上方一句“从为什么到怎么做…”。
- 问题：四个部分框在线的上方，线的形状像时间轴，但四部分是结构不是时序；附录块（`:182`）在线下方，且线没有指向它，读者会以为附录不在结构里。
- 修法：删除这条线，或改成覆盖四个框的括号/分组线；如果确实要表达阅读顺序，用编号和箭头，不要用一条横线。

**P1-9 第四部分用了中性色，前三部分各有颜色**
- 位置：`index.html:158`（accent）、`:164`（teal）、`:170`（blue）、`:176`（`.svg-box`）。
- 问题：颜色暗示 Part IV 不是“正式部分”或可选内容，但没有任何图例说明。
- 修法：四部分统一中性底 + 编号色条；或者定义第四种语义色并写进图例。不要出现“三个有颜色、一个没有”的偶然差异。

**P1-10 同一页有两个“第一次阅读”顺序**
- 位置：`index.html:185`（1 → 4 → 5 → 8 → 10 → 11）与 `:193–201`（路径 A：序章、1、4、5、8、11，缺 10）。
- 问题：同一页对“先读什么”给出两个答案，读者不知道信哪个。
- 修法：确定一个顺序，图内文字与路径 A 共用同一来源；若路径 A 故意跳过第 10 章，图内也要写“（可选 10）”。

### P2 · 打磨项

**P2-1 旋转标签贴边**
- 位置：`index.html:97`，`x="8"` + `rotate(-90 8 290)`。
- 问题：距 viewBox 左边界仅 8px，部分渲染器会裁掉字形上缘。
- 修法：移到 `x="28"`，或用 `translate` 后再旋转。

**P2-2 装饰外框没有语义**
- 位置：`index.html:42`，`opacity="0.45"` 的大圆角矩形。
- 问题：深色模式下几乎不可见，打印时是一条淡灰边；它不承载信息，却占了最外层视觉权重。
- 修法：删除；或改成有标签的“图界”并写进 desc。

**P2-3 marker id 过于通用**
- 位置：`index.html:34`、`:37` 的 `arrow` / `arrow-teal`；`:150` 的 `map-arrow`。
- 问题：章节作者复制后极易重名；同页重复 id 会被 `check_book.py:96` 拦下，但浏览器在拦截前已经串用 marker。
- 修法：统一为 `fig0-1-arrow-accent` 这类带图号前缀的命名；在模板里默认带前缀。

**P2-4 四个部分框宽度不一致且无语义**
- 位置：`index.html:158`（190）、`:164`（240）、`:170`（180）、`:176`（150）。
- 问题：宽度差异会被读成“重要性/章节数”差异，但实际只是排版结果。
- 修法：等宽；或让宽度严格对应章节数并加标注。

### 跨文件连带问题（影响 index 的打印）

**P1-11 深色主题打印会出深底浅字**
- 位置：`assets/book.css:33`（`html[data-theme="dark"]`）与 `:696–705`（`@media print { :root { … } }`）。
- 问题：`html[data-theme="dark"]` 的特异性高于 `:root`，打印变量覆盖不了深色主题；在深色模式下直接打印，SVG 仍是深色填充 + 浅色文字，但页面背景被强制为白色。
- 修法（维护者）：把打印变量写到 `html, html[data-theme="dark"] { … }`；作者在修复前用浅色主题打印验收。

---

## 9. 维护

- 新增原型：在本文件第 4 节追加，编号顺延；同时更新第 3 节词汇表（如果需要新节点/边）。
- 修改颜色语义：必须全仓库搜索所有 `svg-*` 用法，一次改完；不允许章节局部覆盖。
- 每次 G5 前，视觉编辑跑一遍第 7 节，并把 P0 清单贴到 PR 描述。
- 本文件与 `STYLE-GUIDE.md` 冲突时，图的编码以本文件为准，文字语气以风格指南为准。
