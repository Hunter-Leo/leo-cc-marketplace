# G3 制作审查（Production）

- 审查者：book-g3-production（独立制作编辑，未参与写作）
- 范围：`docs/sancai/book/` 全部页面与资产（`00-preface.html` 在审查开始后才出现，出现后已纳入静态、链接与可访问性检查）
- 方法：check_book.py、自建 HTMLParser 审计、headless Chrome 运行时导航、`--print-to-pdf`、500px 视口截图与 DOM 度量
- 未改动任何页面、CSS、JS、index 或 tools

## 结论

**FAIL**

- P0：1 条（移动端 8 个页面、11 张图不可读）
- P1：3 条
- P2：5 条

静态结构、链接图、离线性、打印质量均通过；阻断项集中在 500px 窄屏的 SVG 图。按 Definition of Done，存在 P0 即不能判 PASS。

## P0

### P0-1 500px 窄屏下 8 页 11 张图无滚动容器，文字被缩到 5.82–7.27px

涉及页面与行号（`<figure>` / `<svg>`）：

| 页面 | 行号 | 图 | 原始字号 → 500px 有效字号 |
|---|---|---|---|
| `06-work-order.html` | 39 / 41 | 图 6.1 | 14 → 6.79px |
| `07-execution.html` | 39 / 41 | 图 7.1 | 14 → 6.79px |
| `08-verification.html` | 38 / 40 | 图 8.1 | 14 → 6.79px |
| `08-verification.html` | 182 / 184 | 图 8.2 | 14 → 6.79px |
| `12-observability.html` | 45 / 47 | 图 12.1 | 14 → 6.79px |
| `12-observability.html` | 180 / 182 | 图 12.2 | 13 → 6.30px |
| `13-roles.html` | 47 / 49 | 图 13.1 | 15 → 7.27px |
| `13-roles.html` | 160 / 162 | 图 13.2 | 12 → 5.82px |
| `14-security.html` | 50 / 52 | 图 14.1 | 13 → 6.30px |
| `15-operations.html` | 45 / 47 | 图 15.1 | 13 → 6.30px |
| `16-failure-modes.html` | 261 / 263 | 图 16.2 | 13 → 6.30px |

失败场景：手机（500px）打开以上任一页，`viewBox="0 0 920 …"` 的 SVG 被 `assets/book.css:440` 的 `.figure svg { width:100%; height:auto }` 压到 446px 宽（容器 472px，缩放 0.485）。这 11 张图既没有 `.figure-scroll` / 内联 `overflow-x:auto` 包裹，也没有 `min-width`，而 `.figure` 是 `overflow:hidden`（`assets/book.css:431`），因此既不能横向滚动，也没有任何放大途径；正文 12–15px 的标签在屏幕上实际只有 5.8–7.3px。

证据：
- Chrome 500px 视口逐图 `getBoundingClientRect()` / `getComputedStyle(svg).width` 度量，缩放系数 = 446 / 920。
- 截图 `/tmp/book-g3-production/fig3-06-work-order.png`：图 6.1 标签已无法辨认。
- 对照：同书另外 26 张图有包裹层与 `min-width:680–760px`，可横向滚动（另有 P1-2）。

最小修法（供写作/制作侧参考，本次未改）：给这 11 张图套用与其余图相同的 `overflow-x:auto` 包裹层，并给 SVG 设 `min-width:680px`（建议 920px，见 P1-2）；至少在 `@media (max-width:620px)` 增加 `.figure { overflow-x:auto }` 与 `.figure > svg { min-width:680px }` 两条规则，可一次覆盖全部未包裹图。

## P1

### P1-1 `15-operations.html:123` 未转义的 `<run>` 在渲染文本中整段消失

原文：``然后创建一次 `sancai/<run>` 分支并 `transition --to executing`。``

失败场景：浏览器把 `<run>` 解析成元素，`textContent` 中该 token 不存在，读者看到的是「创建一次 `sancai/` 分支」——恰好丢掉最关键的 `<run>` 占位符。HTMLParser 在 `</p>` 前报告未闭合 `['run']`；`--dump-dom` 与文本抽取均确认丢失。`check_book.py` 不检查此类问题，因此 CI 为绿。

最小修法：写作侧改为 `&lt;run&gt;`。同时建议 checker 增加一次 HTML 解析并把未闭合标签计为 error。

### P1-2 26 张「可滚动」图在 500px 下仍低于 11px，且 23 张没有可发现的滚动提示

失败场景：包裹层方案把 SVG 固定在 680–760px，但 920 的 viewBox 仍被缩放 0.739–0.826，实测有效字号 7.39–10.74px（如 `04-architecture` 图 4.1 为 9.61px，`appendix-b-schema` 状态机为 7.39px，`09-test-governance` 图 9.2 为 9.61px，`16-failure-modes` 图 16.1 为 10.74px）。同时 26 个包裹层中只有 index 的两条 figcaption（「窄屏下可横向滑动查看完整图」）与 `01-control-crisis` 图 1.1 的 `aria-label` 提示了可滑动；其余 23 个仅 `tabindex="0"`，无 `role`/`aria-label`/可见提示，滚动条在移动端为 overlay、默认不可见。

证据：截图 `/tmp/book-g3-production/fig2-04-architecture.png` 显示右缘文字被截断且无任何提示；`fig2-appendix-b-states.png`、`fig2-16-failure-modes.png` 同样。

最小修法：把 `min-width` 提到 920px（1:1，不缩放），或在窄屏媒体查询中提高 SVG 内基准字号；给每个包裹层补 `role="group"` + `aria-label="图 X，窄屏可横向滑动"`，或在 figcaption 统一加提示。

### P1-3 `12-observability.html` 是唯一在 500px 产生整页横向滚动的页面

失败场景：`document.scrollingElement.scrollWidth = 530`，视口 500（其余 24 页均为 500/500）。根因是 `12-observability.html:150` 段落中的内联代码 token：

`run|state|claim.wo|progress.verified|open_escalations|next.action`

该 token 无换行点、无裁剪祖先，把整页撑宽 30px；读者纵向滚动时页面会左右晃动。

最小修法：在窄屏允许 `code { overflow-wrap:anywhere }`，或把该 token 拆行/改为表格。

## P2

1. **77 张表全部没有 `<th scope>`**：`<table>` 与 `<caption>` 均为 77/77，caption 非空，但 `scope` 计数为 0；屏幕阅读器需靠位置推断表头。建议给列头补 `scope="col"`，行头补 `scope="row"`。
2. **`09-test-governance.html` 使用 9px 的 `.svg-tiny` 承载语义标签**：行 76、82、88、94、100、164、169、174、179、184、199（如「测试保持原样」「改的是判断依据」「H3 接受新基线」「审计须列出 EC id」，末处为「见第 10 章」）。桌面 9px、500px 下约 6.6px；这些不是装饰而是判断信息。建议并入正文层字号（≥11px）。
3. **移动端菜单按钮可访问性不完整**：`index.html:12` 的按钮有 `aria-expanded="false"` 与 `aria-label="打开目录"`，但无 `aria-controls`，展开后标签不变；侧栏移出屏幕后仍可被 Tab 聚焦（无 `inert`/`visibility` 切换）。
4. **打印分页留白**：`04-architecture.pdf` 第 2 页下半页大块空白，因 `.figure { break-inside:avoid }` 把图 4.1 整体推到第 3 页。不影响可读性，但 PDF 观感差；可对超大图改用 `break-inside:auto` 或缩小图高。
5. **`tools/check_book.py` 存在校验盲区**：只查链接/资源/SVG title/占位符/重复 ID，不做 HTML 解析，无法发现 P1-1 这类未转义标签，也不会发现标题层级或空链接文本问题。建议加入解析步骤（标准库 `html.parser` 即可）并把未闭合标签计为 error。

## 已验证

### 1. 结构检查

```
python3 docs/sancai/book/tools/check_book.py
```

- 审查开始时（`00-preface.html` 尚未创建）：`Pages checked: 24/25`；`ERROR index.html: broken link 00-preface.html`（两处）；`ERROR missing page: 00-preface.html`；`FAILED 3 errors 0 warnings`。该缺失为当时已知项。
- preface 出现后复跑：`Pages checked: 25/25`；`Registry entries: 24`；`OK: 0 errors, 0 warning(s)`。
- 自建 HTMLParser 全量扫描 25 页：重复 ID 0；标题跳级 0；空链接文本 0；每页恰好 1 个 `<h1>`；所有 SVG 均有 `role="img"`、`<title>`、`<desc>`、`aria-labelledby` 且引用可解析；`lang="zh-CN"`、viewport 齐全；`data-chapter`、sidebar 与 chapter-nav 挂载齐全；CSS/JS 均指向 `assets/`。

### 2. 链接图与运行时

- `assets/book.js` registry 24 条，顺序 `00-preface, 01…18, appendix-a…e`；`index.html` 的 `.toc-card` 24 条，顺序与 registry 完全一致，无缺漏、无多余，全部可解析。
- headless `--dump-dom` 抽查：`05-intent.html` 侧栏 25 个链接（index + 24），当前页 `aria-current="page"`；chapter-nav `prev=04-architecture.html`「三平面、四环与 Run 生命周期」、`next=06-work-order.html`「Work Order：最小授权单元」。边界：`00-preface` prev 为 index「总览与阅读路径」、next 为 `01-control-crisis.html`；`appendix-e` prev 为 `appendix-d-glossary.html`「术语表」、无 next；index 的 chapter-nav 为 `display:none`。

### 3. 离线

- 全库 grep 无 `http://`、`https://`、`src|href="//"`；CSS 无 `@import`、`@font-face`、`url(`；页面只引用 `assets/book.css` 与 `assets/book.js`；无 `<img>`。离线要求通过。

### 4. 打印

命令：

```
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --disable-gpu --no-sandbox \
  --no-pdf-header-footer --print-to-pdf=/tmp/book-g3-production/<name>.pdf <page>
```

产物与检查：
- `/tmp/book-g3-production/index.pdf`（6 页）、`04-architecture.pdf`（7 页）、`16-failure-modes.pdf`（9 页），共 22 页；用 Swift PDFKit 脚本 `/tmp/renderpdf.swift` 逐页渲染为 `/tmp/book-g3-production/pdf-{index,04,16}/page-NN.png` 并逐页目视检查。
- 无侧栏、菜单按钮、进度条、chapter-nav 残留；仅浅色主题；封面、目录、正文、图 4.1、图 16.1 矩阵、表格均完整可读，代码可换行。
- 图 16.1 带 `min-width:760px`，单独裁切 PDF 第 3 页右缘（`/tmp/book-g3-production/ch16p3-edge.png`）确认最右列文字完整、与图边框之间留有空白，未被裁切。
- 打印样式见 `assets/book.css:707-743`：重置浅色变量、隐藏 `.sidebar/.menu-toggle/.progress/.chapter-nav`、恢复 `.figure-scroll` 溢出。

### 5. 移动端（500px）

- 全库 37 张图：26 张有横向滚动包裹与 `min-width:680–760px`；11 张两者皆无（P0-1）。
- 逐页扫描文档宽度：25 页中 24 页 `scrollWidth=500`；`12-observability.html` 为 530（P1-3）。
- 截图：`mobile-index.png`（500×8000）、`mobile-ch04.png`、`mobile-ch16.png`、`mobile-appb.png`（500×16000）；图片细节 `fig2-04-architecture.png`、`fig2-appendix-b-states.png`、`fig2-16-failure-modes.png`、`fig3-06-work-order.png`、`fig3-12-observability.png`。
- 字号度量覆盖 16 张图（index、04、06、07、08×2、09×2、12×2、13×2、14、15、16×2、appendix-b），方法为 500px 视口下读取 SVG 渲染宽度并乘以 `font-size / viewBox 宽度`。

### 6. 工具与限制

- `tidy` 为 HTML4 时代版本，会把 `aside/main/svg/section` 误报为 unknown，未用于有效性结论；改用 Python 标准库 `html.parser` 自建审计。
- 环境无 `pdftoppm`/`pdftotext`/`gs`/`mutool`，PDF 转图使用 Swift PDFKit。
- 审查期间 `00-preface.html` 由写作侧新增；已纳入 checker、链接图、结构与可访问性检查，移动端度量为抽样页面，未对 preface 单独截图。

### 7. 产物

- 报告：`docs/sancai/book/reviews/g3-production.md`
- 打印与截图：`/tmp/book-g3-production/`（PDF、逐页 PNG、500px 截图、裁切图、临时站点）
