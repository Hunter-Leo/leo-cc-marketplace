# 审校报告 · 视觉 · G3（round 2）

范围：`09-test-governance.html`–`18-evaluation.html`，附录 A–E。审阅依据：`VISUAL-GRAMMAR.md`、`STYLE-GUIDE.md` §4、`EDITORIAL-TEAM.md` §6。只审图，不改页面、CSS、JS、index。未读取其他审校报告。

## 结论

**FAIL**（P0 × 6）

图的内容论证大多成立，但有 6 处缺陷会让读者读错状态、方向或关系，另有一处整章移动端不可读。P0 未清零前不进入 G5。

## P0（必须修）

- **[第 9 章] `09-test-governance.html:186`** — 冻结虚线 `x=330 y=34→240` 穿过 `:189-192` 的两行分流文字（y=208/232），把 “integrity violation”“changes_requested” 直接划断；图注说“竖线是这张图的主角”，主角却压住了结论文字。证据：`/tmp/book-g3-visual-2/zoom-09-2-freeze.png`、`figs/09-test-governance-f2-960.png`。建议：竖线止于 y=150（文字区之前），或把四行观测整体右移到 x≥380 并加左边界。

- **[第 11 章] `11-loop-control.html:101`** — `path class="svg-blue svg-dash"` 引用了 `assets/book.css` 中不存在的 `.svg-blue`；SVG 默认 `fill:black`，整条折线闭合成巨大黑色矩形，覆盖 “changes_requested｜重新 claim” 标签和 claim/executor/G0/verifier 一排节点。同一未定义类还导致 `10-integration-closeout.html:112` 的 “修复后重新集成” 边完全不可见，以及 `appendix-e-archaeology.html:82-83` 出现黑色圆点、11-25 竖线消失。证据：`figs/11-loop-control-f1-960.png`（黑条）、`figs/10-integration-closeout-f1-960.png`（缺边）、`figs/appendix-e-archaeology-f1-960.png`（黑点）。建议：在 `book.css` 增加 `.svg-blue{stroke:var(--blue);fill:none}`，或把这 4 处改用已有的 `.svg-accent/.svg-teal` 并按语义选色；修复后重渲染。

- **[第 10 章] `10-integration-closeout.html:97`** — legacy 箭头 `x2=730,y=58` 指向空白：reviewing 框在 `x=760,y=140`，箭头既未到达也未转向，“否 → legacy 直接 reviewing → H3” 的路径无法追踪；且该边用 `svg-accent`（人类权威色）画兼容路径、marker 却是 ink 灰，颜色与语义不一致。证据：`figs/10-integration-closeout-f1-960.png`。建议：把线接到 reviewing 左边（x=760,y=168）或下折后再接，改用中性 `svg-line svg-dash` 并配 ink marker。

- **[第 11 章] `11-loop-control.html:199`** — 红虚线 `M 450 182 H 480 V 268 H 350` 标注 “耗尽 → paused”，但终点 (350,268) 落在 “允许” 框（`:186`，y=246–290）中心，箭头压在 “允许” 二字上；读者会把 “预算耗尽” 读成 “被允许”，与右侧 “拒绝写入/paused” 框完全相反。证据：`figs/11-loop-control-f2-960.png`。建议：箭头改指 “拒绝写入” 框（x=520,y=90 附近）或新增 paused 节点；终点落在框外 6–8px，不压字。

- **[第 17 章] `17-evolution.html:214`** — 说明文字 “左支是旧 intent 的读取契约，不是新 Run 的推荐配置” 从 x=442 起写进右侧蓝框（x=570–850，y=232–284），与框内 `:202` “证据绑定工作树与 policy”（y=273）互相压字；蓝框标题下方实际出现两条重叠的 11px 灰字，均不可读。证据：`/tmp/book-g3-visual-2/zoom-17-2.png`、`figs/17-evolution-f2-960.png`。建议：该说明移到图外图注，或移到 x=60–540 的空白区并限宽；蓝框内只保留一行副标题。

- **[第 12–18 章] 移动端无滚动容器/无手机变体** — `12-observability.html:47,182`、`13-roles.html:49,162`、`14-security.html:52`、`15-operations.html:47`、`16-failure-modes.html:263`、`17-evolution.html:53,168`、`18-evaluation.html:48,133` 的 SVG 都没有 `.figure-scroll`、`min-width:680px` 内联包装或纵向变体；`.figure svg{width:100%}`（`assets/book.css:440`）把它们压到 500px 视口的约 440px 内宽，缩放 0.478：14 units≈6.7px、12 units≈5.7px、10px mono≈4.8px。证据：`figs/12-observability-f1-460.png`（矩阵正文不可读）、`figs/18-evaluation-f1-460.png`、整页 `page-12-observability-500.png`。**对比**：09–11 与 A–E 都有 `overflow-x:auto;min-width:680px`，符合规范 6.2；这 7 章缺失。建议：统一按 6.2 给每个 figure 加滚动容器（`tabindex="0"` + aria-label），主图再补 380px 纵向变体。

## P1（应该修）

- **[第 9/10/11/17 章] 门禁没有用六边形** — `09-test-governance.html:181`（G3）、`10-integration-closeout.html:80`（G0-R）、`11-loop-control.html:84,92`（G0/G3）、`17-evolution.html:200`（integration check）全部画成 `rx=10/12` 的圆角矩形，且部分无 `stroke-width="2.5"`。规范 §2.4/§3.1 要求门禁=teal+六边形+G-id；现灰度打印后与普通 Harness 工件无法区分，冗余编码失效。建议：统一改为原型 3 的六边形 path（高 64、宽 120–140、2.5px 描边）。

- **[第 9 章、附录 A、第 11 章] 9px 语义文字与文本溢出** — `09-test-governance.html:76,82,88,94,100` 用 `svg-tiny`（9px）承载五条分支结论（“测试保持原样”“H3 接受新基线”“先补证据或升级”等），`:164,169,174,179,184` 再用 9px 写工件路径与 “漂移即篡改”；`11-loop-control.html:203` “grant 后” 也是 9px。规范 5.3：9 units≈4.6pt，禁止承载语义。另有 `appendix-a-schema.html:87-88`：140px 框内放 20 字符 mono “integration evidence”，13px 下左右溢出并被边框切（`zoom-A1.png`）。建议：语义标签提到 ≥12px（承重 ≥13px），A.1 缩短为 “integration evid.” 或拆两行/加宽到 180。

- **[第 18 章] `18-evaluation.html:176-177`** — 从 “不能稳定复现 → 不进入门禁” 框底部连到蓝色 “新增 policy/gate” 框（`:170`）的箭头，把图注 `:181` 明说的“另一条入口”画成了拒绝分支的下游；同时蓝框没有任何边连到 “suite + 阈值”（x=825），与图注“两条入口最终都汇入 suite”不符。证据：`figs/18-evaluation-f2-960.png`。建议：删掉 176-177 的竖直箭头，或改为从蓝框向右上接 suite 的独立虚线，并标注“新增机制入口”。

- **[第 16 章] `16-failure-modes.html:287-288`** — “插件边界”只画成 x=460、y=92→156 的一段竖直虚线箭头，不是闭合边界；视觉上像“从中间层指向被覆盖区”的箭头，读者无法判断插件边界包围的是内层 teal 框。图注 `:292` 说“插件边界画在最内两层之间”，图中却没有一条可识别的边界线。证据：`figs/16-failure-modes-f2-960.png`。建议：用 dashed 描边包住 “经过 hook 与 capability 的工具调用” 区域并去掉箭头，标签贴在边界上；外层与中层保持实色分隔。

## P2（可选）

- **[第 13 章] `13-roles.html:172,175,181,186,198`** — 条形用 `svg-box-blue`（蓝），图注 `:198` 却写“青色长条”；`:172` 把 “时间 → H1 任务 WO-001 WO-002 H3” 写成单个居中字符串，WO-001/WO-002 与圆点 x=300/520 不对齐；verifier 圆点 `:186,188,192` 用 `svg-box-accent`（人类权威色），与“独立判定者”不符。建议：图注改“蓝色长条”；轴标签拆成独立 `<text>` 锚到 300/520；圆点改 teal。

- **[附录 B、D、第 18 章] 颜色语义偏用** — `appendix-b-states.html:85-86` 把终态 `abandoned` 画成 danger 红框（规范：终态=中性框+2.5px）；`appendix-d-glossary.html:73-74` 用 danger 红线标 “执行点强制”（强制≠阻断）；`18-evaluation.html` 金字塔三层以 accent/teal/blue 区分层级（规范：颜色只承载语义，不承载层；accent 还暗示人类权威，而行为 eval 是自动判定），且 `:74` 轴只写“成本/方差/真实性↑”，未标图注 `:81` 说的“可重复性下降”。建议：abandoned 改中性终态框；D.1 强制线改 ink-soft 或 accent；18.1 用同一中性色+层标签，并在轴上同时写 “可重复性↓”。

## 已验证

- 逐页渲染 15 个页面：1440×16000 与 500×20000 各一张，按内容裁剪，存 `/tmp/book-g3-visual-2/page-<stem>-1440.png` / `-500.png`（共 30 张），逐页检查导航、表格、图与正文衔接。
- 逐图抽取 24 个 `<figure>` 为独立 HTML（链接绝对 `book.css`），在 960px（桌面原尺寸）与 460px（手机实际列宽）各渲染一次，共 48 张，存 `/tmp/book-g3-visual-2/figs/`；另做 8 张局部放大（`zoom-09-2-freeze.png`、`zoom-10-1-fail.png`、`zoom-13-1*.png`、`zoom-17-2.png`、`zoom-A1.png`、`zoom-B2.png`）。
- 实际用 Read 工具查看了 09.1/09.2、10.1/10.2、11.1/11.2、12.1、13.1/13.2、14.1、15.1、16.1/16.2、17.1/17.2、18.1/18.2、A.1/B.1/B.2/C.1/D.1/E.1 的 960 与 460 截图，以及 12/16 的整页 500px 截图。
- 复核了 `assets/book.css` 的 `.figure`/`svg` 规则与 `@media (max-width:620px)`：确认无 SVG 级 `min-width`，`table` 有自身 `overflow-x:auto`（16.1 表可横滚，故未计入 P0）。
- 用 Python 枚举了范围内所有 `class="svg-*"`，与 `book.css` 已定义类比对，确认 `.svg-blue` 未定义且仅这 4 处使用；用删除文字/替换文本的变体复现，确认 11.1 黑条不是文字本身，而是该 path 的默认黑填充。
- 对照规范逐条检查：一图一论点、箭头四语义、颜色/形状冗余、门禁六边形、终态中性、9px 禁用、图注“读法”、正文图号引用、移动端 6.2。范围外页面与 `index.html` 未审。
- 未运行 `check_book.py` 的 registry 结果作为本 lens 判据（其 00-preface 缺失属制作编辑范围）；本报告只对图与页面的视觉呈现负责。
