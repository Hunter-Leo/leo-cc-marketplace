# 审校报告 · 结构 · G3 第一轮（01–08）

## 结论

**PASS WITH CHANGES**

两处 P0：一处读者路径断裂（`index.html` 的三条阅读路径），一处跨章门禁语义互相矛盾（第 3 章与第 8 章对“缺 evidence”的 gate 结果给出不同答案）。其余为章节边界越界、重复与编号问题，不阻断理解，但会削弱论证链。

---

## P0（必须修）

### P0-1 `[index]` `docs/sancai/book/index.html:201-231` — 三条阅读路径打乱了章节前置依赖

- **问题**：路径 A 写 `00 → 01 → 04 → 05 → 08 → 11`，路径 B 写 `02–03 → 06–07 → 09–10 → 12–14`。按 `OUTLINE.md:101-122` 的前置依赖表，04 依赖 02，05 依赖 04、03，08 依赖 03、06、07；路径 A 把 04、08 直接接在 01 之后，路径 B 又整段跳过 04（状态机）、05（Intent）、08（验证）——也就是“设计与实现”路径恰好跳过了运行机制的三根主轴。
- **证据**：`index.html:203-208` 的路径 A 列表；`index.html:215-219` 的路径 B 列表；`OUTLINE.md:47`（画像 A 建议 02 → 04 → 05 → 06 → 07 → 08 → 09 → 10 → 14）与 `OUTLINE.md:55`（画像 B 建议 00 → 01 → 03 → 08 → 10 → 11 → 16）。
- **建议**：路径 A 至少补 02（三平面/六契约）与 03（证据/独立性），或把 04 换成 02；路径 B 必须加入 04、05、08，并把 06–07 放到 04–05 之后。若坚持“精选跳读”，每一步要标注“需先读第 X 章”，否则读者会在 `04-architecture.html` 遇到未定义的 L3/L2/L1 与 G0/G3。

### P0-2 `[03 / 08]` `docs/sancai/book/03-trust-model.html:150` vs `docs/sancai/book/08-verification.html:201-203` — “缺 evidence / 缺 verdict”的 gate 结果被定义成两个相反值

- **问题**：第 3 章表 3.2 把“缺 evidence、缺 verdict、独立性失败、缺 token/attestation”一并判为 `blocked`；第 8 章图 8.2 的第 2 行明确写“evidence 缺失，或 evidence.success = false → `changes_requested`”，而 `blocked` 只留给第 1 行 problems（G0 前后置失败、独立性失败、预算、科学审计缺失）。同一个输入在两个章节得到不同恢复路径：`blocked` 要求先修协议/证据链，`changes_requested` 要求回 executor 改代码。
- **证据**：`03-trust-model.html:150`（表格行“缺 evidence、缺 verdict、独立性失败、缺 token/attestation → blocked”）；`08-verification.html:180`（“只要存在协议问题，就先阻断；否则按证据……依次判断”）与 `08-verification.html:201-203`（“2 · evidence 缺失，或 evidence.success = false → changes_requested”）。
- **建议**：以 `sancai_gate.py` 的实际优先级为唯一事实源。若“缺 evidence”属于协议问题，第 8 章第 2 行应归入 problems/`blocked`；若不属，第 3 章表 3.2 必须改。更彻底的做法是删掉第 3 章的 verdict→gate 映射表（见 P1-1），只保留第 8 章一处定义。

---

## P1（应该修）

### P1-1 `[03]` `docs/sancai/book/03-trust-model.html:137-156` — §3.3“判定：verdict 如何变成 gate 结果”在替第 8 章干活

- **问题**：本章边界（`03-trust-model.html:215`）写明“不讲 G0/G3 的逐步执行顺序（第 8 章）”，但 §3.3 用整张表定义了 verdict 与 gate 结果的映射，这正是 `OUTLINE.md:245` 分配给第 8 章的“gate 优先级”。它既与第 8 章重复，又是 P0-2 矛盾的来源。
- **证据**：`03-trust-model.html:137-156` 的“判定”小节与表 3.2；`OUTLINE.md:193`（03 的“本章边界”）；`OUTLINE.md:245`（08 关键机制含“gate 优先级”）。
- **建议**：把 §3.3 压缩成一句话——“verdict 只回答 AC 是否满足，gate 如何合成状态见第 8 章”——并删除表 3.2；把映射留在第 8 章单点维护。

### P1-2 `[04]` `docs/sancai/book/04-architecture.html:98-102, 127` — H3 拒绝路径在“必须有失败 integration attempt”的条件下可能不可达

- **问题**：正文说 `integrating` 或 `reviewing` 退回 `executing` “必须存在一次失败的 integration attempt”；但 H3 拒绝通常发生在 G0-R 已通过、状态已到 `reviewing` 之后（例如 AC 选错、findings 不可接受），此时并不存在失败的 integration attempt。图 4.1 把两条不同原因的回退合并成一条标签“H3 拒绝 / integration 失败”，读者无法判断 H3 拒绝后 Run 合法地走向哪里。
- **证据**：`04-architecture.html:127`（“必须存在一次失败的 integration attempt，不能因为‘想重做’就跳回写代码”）；`04-architecture.html:101-102`（图中回退边标签“H3 拒绝 / integration 失败”）；`OUTLINE.md:473` 也把“reviewing → executing 是否存在”列为待确认事实。
- **建议**：拆分两条边：`integrating --(G0-R fail)--> executing` 要求失败 integration attempt；`reviewing --(H3 reject)--> executing` 要求 H3 拒绝记录（或明确只能 `abandoned`）。图与正文同时改，别用一个标签覆盖两种语义。

### P1-3 `[06]` `docs/sancai/book/06-work-order.html:194-197` — 面向读者的 callout 直接对 `OUTLINE` 说话

- **问题**：§6.5 的 callout 标题是“大纲里的反例需要修正”，正文引用“OUTLINE 用 `owned_files: ["src/**"]` 作为……”。`OUTLINE.md` 是内部编辑文件，不在读者路径上；普通读者不知道“大纲”指什么，这会打断章节论证，并暴露编辑流程而非设计问题。该段同时偏离 `OUTLINE.md:224` 指定的反例。
- **证据**：`06-work-order.html:194-197`；`OUTLINE.md:224`（06 的反例为 `owned_files: ["src/**"]` 与重叠写域）。
- **建议**：改写成读者视角的“常见误读：把 `src/**` 当成宽授权”，用当前实现的精确路径比较解释为什么它反而写不进去；把“OUTLINE 反例需修正”这类仲裁信息移到 HTML 注释或 `reviews/closure.md`，不进入正文。

### P1-4 `[06]` `docs/sancai/book/06-work-order.html:144-160` — 表 6.1 与章节契约的字段清单冲突，且用内部注释代替裁决

- **问题**：`OUTLINE.md:221-223` 要求 WO 的关键字段包含 `depends_on` 与 `acceptance`，核心论证还写“`depends_on` 把顺序显式化”；表 6.1 只列 `id/state/req/kind/owned_files/reversible/blast_radius`，并用一条 `<!-- [需资料编辑确认] -->` 注释说明当前实现没有 `depends_on`/`acceptance`。章节没有回答“没有 depends_on 时顺序如何保证”，只声称串行 claim 与写域不重叠可以表达顺序——这削弱了“最小授权单元”的完整性论证。
- **证据**：`06-work-order.html:160` 的注释；`06-work-order.html:144-158` 的表 6.1；`OUTLINE.md:221-223`。
- **建议**：由主编裁决并落到正文：要么更新 `OUTLINE.md`，把顺序机制改写为“串行 claim + 写域不重叠”，并在 §6.4 增加一小段说明它不保证跨 WO 依赖；要么在代码补齐字段后恢复表格。不要把契约冲突留在读者看不见的 HTML 注释里。

---

## P2（可选）

### P2-1 `[02 / 03]` 表号重复

- **证据**：`02-first-principles.html:183` 与 `02-first-principles.html:228` 都写“表 2.3”；`03-trust-model.html:141` 与 `03-trust-model.html:167` 都写“表 3.2”。违反 `STYLE-GUIDE.md:53,438` 的“章内连续编号”。
- **建议**：第 2 章后一张改为表 2.4；第 3 章后一张改为表 3.3，代码坐标表顺延为表 3.4。

### P2-2 `[03]` 图与表的残余风险数量不一致

- **证据**：图 3.1 的标题与描述说“仍有五条未证明的缝”（`03-trust-model.html:49-50`），表 3.2 却列了七项（`03-trust-model.html:166-180`，多出“已提交改动”与“Escape hatch”）。
- **建议**：统一为“五条结构性缝 + 两项实现开关”，或把图补到七项；读图与读表应得到同一份清单。

### P2-3 `[05 / 04 / 07]` 概念归属越界的三处小重复

- **证据与建议**：
  - `05-intent.html:170` 给出预算默认值与 `budget-grant` 恢复语义；`OUTLINE.md:276` 把“三预算、fingerprint、paused”归第 11 章。05 只保留“intent 声明 budget 字段”，默认值与恢复指向第 11 章。
  - `05-intent.html:187-192` 在 `owned_files` 尚未定义时把它当作对齐信号；`OUTLINE.md:132` 把 `owned_files` 归第 6 章。首次出现处加一句“写域，见第 6 章”。
  - `04-architecture.html:173` 详述 `WO-INT-*` 的 `kind`、`req: null`、不计入覆盖等字段语义，与 `06-work-order.html:182` 重复，且违反 04 自己的边界（`04-architecture.html:207` 承诺不展开 WO 内部字段）。04 只保留“WO-INT 的位置由状态决定”，语义交给第 6 章。
  - `07-execution.html:151-153` 描述 EC 草案 → G0 冻结 → G3 比对，属第 9 章概念（`OUTLINE.md:254-258`）。07 只保留“executor 可提案、不可批准”，冻结流程指向第 9 章。

---

## 已验证

- 读了 `EDITORIAL-TEAM.md` 全文（含 §5 章节契约、§6 审校 lens 与报告格式）。
- 读了 `OUTLINE.md`：§2 读者画像与建议路径、§4.1 前置依赖、§4.2 概念唯一归属、§5 第 01–08 章契约、§6 重叠仲裁规则。
- 读了 `STYLE-GUIDE.md` 的章节骨架、`h2` 编号、表号/图号、节奏与术语表。
- 逐字读了 `index.html` 与 `01-control-crisis.html`、`02-first-principles.html`、`03-trust-model.html`、`04-architecture.html`、`05-intent.html`、`06-work-order.html`、`07-execution.html`、`08-verification.html`。
- 检查了 01–08 每章七件套：本章问题、设计推导、主图、机制、反例、代码坐标、本章边界，均存在；每章结尾都有边界段与下一章交接。
- 检查了 01–08 正文中所有跨章 `href`，均指向存在的 `00`–`18` 章节文件；未发现断链或指错章节号。
- 对照 §4.2 概念归属表检查了 03/04/05/06/07/08 的越界与重复，记录于 P1-1、P2-3。
- 未做代码事实核查（脚本行为、字段真实性、行号）与文字校对；未阅读其他审校者的报告，保持本 lens 独立。
