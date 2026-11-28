# 审校报告 · 视觉 · G3 visual round 1

审查范围：`index.html`、`01-control-crisis.html`–`08-verification.html`（13 张图）。
基准：`VISUAL-GRAMMAR.md`、`STYLE-GUIDE.md` §4、`EDITORIAL-TEAM.md` §6。

## 结论

**PASS WITH CHANGES**

第 1–5 章与 index 的图基本成立：颜色语义、箭头方向、图注与正文能对上，且都有横向滚动容器。问题集中在第 6–8 章——四张图在 500px 下整体缩小到约 0.48 倍，正文与状态名不可读；图 6.1 的一处箭头标签与正文直接矛盾。P0 清零前不应进入 G5。

---

## P0（必须修）

- **[06] `06-work-order.html:39-41`；[07] `07-execution.html:39-41`；[08] `08-verification.html:38-40`、`:182-184` — 图 6.1 / 7.1 / 8.1 / 8.2 缺横向滚动容器，500px 下整图缩到约 0.48 倍，文字不可读。**
  Evidence：`/tmp/book-g3-visual-1/figs/06-work-order__fig1__500__trim.png`、`07-execution__fig1__500__trim.png`、`08-verification__fig1__500__trim.png`、`08-verification__fig2__500__trim.png`。对比 `index__fig1__500__trim.png`、`01-control-crisis__fig1__500__trim.png`：后两者有 `.figure-scroll`/inline 滚动包装，SVG 保持 680px 最小宽度、文字可读、可横向拖动。
  Measured：500px 视口下卡片内 SVG 约 440px，920 viewBox → 0.48；`.svg-mono` 10px→≈4.8px，13px→≈6.2px。四张图的 `.figure` 内直接放 `<svg>`，没有 `overflow-x:auto` 包装。
  Suggested fix：按 `VISUAL-GRAMMAR` §6.2 包一层 `<div class="figure-scroll" tabindex="0" role="group" aria-label="图 X.Y，可横向滚动">`（或沿用第 1–5 章的 inline `overflow-x:auto` + `min-width:680px`）。

- **[06] `06-work-order.html:75-76` vs `:43` — 状态机把 `pending → in_progress` 的箭头标注成 “claim”，与正文“claim 不改变状态”相反。**
  Evidence：源码 `:43` 的 desc 写“pending 经 claim 后仍可保持 pending，执行后进入 in_progress”；`:76` 的箭头标签却是 `claim`，连接的就是 pending→in_progress。§6.4 正文亦写“claim 不修改 `wo.state`，一个 WO 可以仍是 pending 而已经被 claim”。截图 `06-work-order__fig1__1440__trim.png` 中该标签清晰可见。
  Suggested fix：把 `:76` 改为“开始执行/提交”，并把 claim 画成 pending 节点上的独立所有权标记（或侧注 `claim`），不要让 claim 充当状态迁移标签。

- **[01] `01-control-crisis.html:111` vs `:62-63` — 图 1.1 有第四条漏点箭头（从“交接” x=740），而 title/desc 明说“三个漏点…锚在编辑、测试与报告”。**
  Evidence：`:108-111` 共四条 danger 箭头；`:113/:117/:121` 只有三个漏点框；`:62` 标题“三个漏点”，`:63` desc“三个漏点分别锚在编辑、测试与报告步骤”。截图 `01-control-crisis__fig1__1440__trim.png` 可见“交接”下方仍有箭头并入 ① 框。
  Suggested fix：删除 `:111`；或把 ① 框明确标为“报告/交接”两组锚点，并同步改 title/desc 为四个锚点（仍三个框）。

---

## P1（应该修）

- **[06/07/08] 第 6–8 章图内文字系统性偏小且低对比。** 两处成因叠加：
  1. `.svg-mono` 类固定 `font-size:10px`，作者又写 `font-size="12/13"` 属性——属性被类覆盖（`VISUAL-GRAMMAR` T5），状态名/节点名实际只有 10px。位置：`06-work-order.html:56,60,64,68,72,85,89`；`07-execution.html:57,61,65,69,73,77`；`08-verification.html:60,68,72,76,89,97,104,108,112`、`:199,204,209,214,219,224`。
  2. `.svg-small`（muted `#6c777e`，10.5px）压在彩色底上：`06:57,61,65,69,73,86,90`、`07:58,62,66,70,74,78,99-101,105-107,111-113`、`08:61,65,69,73,77,90,98,105,109,113`。muted 在 teal-soft 上约 3.7:1，低于 4.5:1（`VISUAL-GRAMMAR` §2.3 明列为不通过）。
  Evidence：`06-work-order__fig1__1440__trim.png` 中“只能由 gate 写入”“执行中（需持有 claim）”明显发灰；`07-execution__fig1__1440__trim.png` 三面墙正文同样偏小。
  Suggested fix：承重文字改用 `class="svg-ink"/"svg-soft"` + inline `style="font-size:13px"`；彩色框内禁用 `.svg-small`/`.svg-mono` 的默认字号。

- **[08] `08-verification.html:107`、`:203,208,213,223` — `changes_requested` 结果框用 accent（人色），把 gate 输出误标成人类权威。**
  Evidence：`:103` verified=teal、`:111` blocked=danger，唯独 `changes_requested`（gate 产物）用 accent；图 8.2 四行 `changes_requested` 同样是 accent。`VISUAL-GRAMMAR` §2.1 规定 accent 只表示人类权威/决策，不得表示警告或普通强调。截图 `08-verification__fig1__1440__trim.png`、`__fig2__1440__trim.png`。
  Suggested fix：`changes_requested` 改用中性 `.svg-box`（配文字与 `←` 方向）或反馈蓝；accent 只留给人做的决定。

- **[08] `08-verification.html:119-124` — 图 8.1 的 “executor 报告/总结：verifier 不读” 标签压在红色虚线与 × 上。**
  Evidence：`:122` 文本基线 y=246，:119 红色路径走 y=255，:120-121 的 × 在 y=247–263、x≈358；三者重叠。截图 `08-verification__fig1__1440__trim.png` 中该行被虚线穿过、× 落在字间。
  Suggested fix：把 `:122` 移到路径上方（如 y=238）或标注在 × 右侧空白；`不进入判定` 同理避让。

- **[05] `05-intent.html:104` — 标签 “人气 Start；Edit 回到 assess” 有错字，且所描述的 Edit 分支没有画出。**
  Evidence：`:104` 原文是“人气 Start；Edit 回到 assess”（应为“人点/人按”）；`:103` 的边 `M840 144 V190 H115 V220` 实际从 intent card 连到 `record-intent / sign`，没有回 `assess` 的箭头。截图 `05-intent__fig1__1440__trim.png`、`__500__trim.png`。
  Suggested fix：改“人点 Start；Edit 回到 assess”，并补一条 intent card→assess 的虚线（或删掉 “Edit 回到 assess” 只留 Start）。

- **[05] `05-intent.html:112`、`:114` — 两条红虚线的标签压在线上，难读。**
  Evidence：`:112` “歧义未解 / 风险未知” 与 `:111` 的竖直红虚线相交；`:114` “工作区脏” 与 `:113` 的水平红虚线相交。截图 `05-intent__fig1__500__trim.png` 可见文字被贯穿。
  Suggested fix：标签移到路径外侧（x 偏移 ≥12），或加短引线。

- **[07] `07-execution.html:92-95` — “其余分支” 文本从 x=499 起，行宽越过分隔线 x=640，进入右侧墙面列。**
  Evidence：`:115` 竖直分隔线 x=640；`:93-95` 最长一行约 20 个 10.5px 字符，右端到 ≈709，压过 x=660 起的墙框。截图 `07-execution__fig1__1440__trim.png` 中“EC 草案，至…”“…不放弃”在分隔线处被挤断。
  Suggested fix：把三行拆短（每行 ≤12 字），或把整块下移到 x=499 以下、且限定在 x<630 的宽度内。

- **[02] `02-first-principles.html:76-79` — “Intent · Decision” 契约框用 teal，但承载平面标 “L3 / L1”（人）。**
  Evidence：`:76` 是 `.svg-box-teal`，`:79` 平面列又写 `L3 / L1`；Intent 由人签、Decision 由人做，按 §2.1 应是 accent。截图 `02-first-principles__fig1__1440__trim.png`。
  Suggested fix：把 Intent·Decision 框改为 `.svg-box-accent`；或若坚持“契约=工件”统一 teal，则平面列不能写 L3，需改为“L3 签 → L2 存”。

- **[index] `index.html:166,172,178,184` — 全书地图四部分套用了层色（accent/teal/blue）且宽度不等，Part IV 还是中性色。**
  Evidence：宽度 190/240/180/150，无图例；读者会把 I/II/III 读成 L3/L2/L1，把 IV 读成“非正式/可选”。`VISUAL-GRAMMAR` §2.2 规定边与容器颜色跟随语义而非排版。截图 `index__fig2__1440__trim.png`。
  Suggested fix：四部分统一中性底 + 编号色条（同一色），或给四部分定义一套与层色无关的并列编码并写进图注；宽度至少对齐网格。

---

## P2（打磨）

- **第 6–8 章 marker 颜色写在 presentation attribute 上。** `06:46,49`、`07:45,48`、`08:44,47,50` 用 `fill="var(--…)"`；`VISUAL-GRAMMAR` T4 要求在部分 WebKit 上改用 `style="fill:var(--…)"`，否则箭头可能变黑。
- **第 3 章 G3 用圆角矩形而非六边形。** `03-trust-model.html:79` 的 G3 是 `rect`；规范要求门禁=六边形（第 8 章 `:63/:96` 已正确）。同时 `:50` 的 desc 提到 `attempt` 与 `attestation`，但 `:88-91` 只有 快照/diff_sha/evidence_sha/verdict_sha 四个绑定标签，读者找不到 attempt/attestation。
- **第 7 章 `classify` 用 accent。** `07-execution.html:72` 的 classify 是 executor（L1）的分类动作，却用人类色；应为 blue。`:89-90` “通过 → 交 G0” 的箭头止于分隔线、右侧并无 G0 节点，容易读成“交给墙”。
- **index 图 0.2 的横线像时间轴。** `index.html:163` 一条 x=80→840 的箭头线横贯四部分，附录块 `:190` 在其下方且无连接；`VISUAL-GRAMMAR` §8 P1-8 已指出同类问题。
- **第 5 章 `signals` 混用英文。** `05-intent.html:83` 边标签是英文 `signals`，同排其余为“候选/选择/覆盖”；`05-intent.html:92` 与 `:100` 的符号箭头混用（`→` 与 `↓`），可统一。

---

## 已验证

- 渲染：用 `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome` `--headless=new` 渲染 `index.html` 与 `01`–`08`；每页的每张 figure 另抽出独立 HTML（链接 `assets/book.css`）单独渲染，共 13 张图 × 2 个宽度。
- Viewport：1440×1500 与 500×1500，`--force-device-scale-factor=1`，`--hide-scrollbars`；截图为 `--screenshot` 后经 PIL 裁边，存于 `/tmp/book-g3-visual-1/figs/`。
- 逐张查看的截图（1440 / 500）：`index__fig1`、`index__fig2`、`01-control-crisis__fig1`、`01-control-crisis__fig2`、`02-first-principles__fig1`、`03-trust-model__fig1`、`04-architecture__fig1`、`05-intent__fig1`、`06-work-order__fig1`、`07-execution__fig1`、`08-verification__fig1`、`08-verification__fig2`（文件名后缀 `__1440__trim.png` / `__500__trim.png`）。
- 对比结论（实测）：有滚动容器的图（index 0.1/0.2、1.1/1.2、2.1、3.1、4.1、5.1）在 500px 下 SVG 保持 680px、右侧裁切可拖动，文字可读；无容器的图（6.1、7.1、8.1、8.2）在 500px 下缩到约 0.48 倍，节点名与说明不可读。
- 未覆盖：深色主题与打印 PDF 未单独渲染（本轮以浅色 1440/500 为验收基准）；`check_book.py` 未重跑（其不检查字号/箭头/移动端）。
