# 审校报告 · 文字编辑（copy）· G3 round 2

审校范围：`09-test-governance.html`–`18-evaluation.html`，附录 A–E。依据 `STYLE-GUIDE.md`（§1.2 三类陈述、§5 术语、§6 坐标与链接）、`EDITORIAL-TEAM.md` §6、`OUTLINE.md` 章节契约。只审表达与一致性，不改技术结论。未参考其他审校者报告。

## 结论

PASS WITH CHANGES

## P0（必须修）

- 无。未发现因文字表达导致读者无法理解机制的段落。既有问题均为可读性、一致性或排版缺陷，不阻断语义。

## P1（应该修）

- **12–15 章通篇使用字面 Markdown 反引号，浏览器会原样显示 ``` ` ``` 字符**（`book.js` 无 Markdown 转换，已核实）。全书其余章节（09、10、16–18、附录 A–E）都用 `<code>` 标签，唯独作者 5 的四章混入反引号，术语因此呈现为裸反引号包裹，且与全书的行内代码样式不一致。计数：`12-observability.html` 276 个、`14-security.html` 206 个、`15-operations.html` 164 个、`13-roles.html` 58 个。
  - 例：`12-observability.html:29` “`.run.json` 里的 `.state` 是 `.executing`”；`12-observability.html:118` “`.sancai_graph.py position()` 返回的对象带 `.schema_version: "sancai.status.v1"`”；`14-security.html:35` “`.paused` 时不应该写……在别人的 `.owned_files` 里不应该写”；`15-operations.html:37` “`.status` 给出 `.state`、`.layer`、`.progress`”。
  - 建议：把四章正文（含 callout、表格单元格）中的 `` `x` `` 统一改为 `<code>x</code>`，与 09/10 保持一致；SVG `<text>` 内的反引号同样需要判断（SVG 中若故意用反引号表示字段名，应改为 `svg-mono` 文本，不要留裸反引号）。
- **`11-loop-control.html:48` 反引号包住了 `<code>` 标签，双重缺陷**。原文：`` ` <code>collected_at</code>`、`<code>written_at</code>`、`<code>started_at</code>` ``（实际为 ``` `<code>collected_at</code>` ``` 形式）。渲染结果是可见的反引号 + 代码样式，且与相邻句子风格割裂。
  - 建议：删去外层反引号，改为 `<code>collected_at</code>`、`<code>written_at</code>`、`<code>started_at</code>`。
- **`appendix-c-commands.html` 表号顺序错乱：表 C.5 出现在表 C.4 之前**。`appendix-c-commands.html:215` 为 `<caption>表 C.5 · 阶段动作与角色</caption>`（§C.6），而 `appendix-c-commands.html:243` 才出现 `<caption>表 C.4 · 失败信息与处置</caption>`（§C.7）。表号未按文档顺序递增，读者按“表 C.4”回查会先看到 C.5。
  - 建议：交换两处编号——§C.6 的角色矩阵改为“表 C.4”，§C.7 的失败信息表改为“表 C.5”；或把 §C.6 整体移到 §C.7 之后。正文若有“表 C.x”引用需同步。

## P2（可选）

- **`Run` / `run` 与 `Agent` / `agent` 大小写不统一**。第 10、11、16、17 章叙述用“Run”（如 `10-integration-closeout.html` 出现 24 次“Run”），而第 12、15、18 章叙述几乎全用“run”（`12-observability.html` 大写“Run”0 次、小写 28 次；`15-operations.html` 小写 26 次）。`Agent` 同理：`14-security.html:140` “Agent 不能自己批准自己” 与同章 `14-security.html:146` “agent 不能直接调用” 混用。附录 D 表 D.3 把该概念定为“一次运行 / Run”，正文应服从。
  - 建议：叙述性指代统一为“Run”“Agent”（`run.json`、`run id` 等标识符保持小写）；在全书范围做一次大小写归一。
- **`12-observability.html:172` 与 `:174` 近乎逐字重复 active 指针段落**。`:172` 已完整说明“`.sancai/active` 是 JSON 指针：`init` 写入，`transition` 更新 `state`，`accept`/`abandon` 清空……标记 `active.valid=false`”；`:174` 末句又写“`.sancai/active` 则是一个 JSON 指针：`init` 写入，`transition` 更新，`accept`/`abandon`……标记 `active.valid=false`”。另 `:156` 与 `:159` 对 `events.jsonl`/`graph.json`/`timeline` 的描述重叠。
  - 建议：`:174` 删去重复的 active 指针句，只保留“读模型可重建、不能反向授权”的结论；`:159` 与 `:156` 合并或改为补充“字段语义”，避免同段信息二次铺陈。
- **第 14 章有两个“边界”小节，标题语义重复**：`14-security.html` §14.7 “边界：插件不是沙箱”（`:161`）与 §14.9 “本章边界”（`:209`）。读者会以为有两个收尾。
  - 建议：把 §14.7 改名为“机制四：插件不是沙箱”或“残余风险”，让“本章边界”只保留一处。
- **“机制一/二/三/四”标题节奏与其余章节不一致**。12–15 章用“机制一：…”“机制二：…”分节（如 `12-observability.html` §12.3–12.6、`14-security.html` §14.3–14.5），而 09、10、11、16、17、18 章用单节“机制：…”。同一本书内机制节的标题体例不统一。
  - 建议：统一为“机制：主题”或统一为“机制一/二”，不要按作者分批。
- **“反例”小节标题体例不一致**。12–15 章为裸标题“反例”（`12-observability.html` §12.7、`13-roles.html` §13.6、`14-security.html` §14.6、`15-operations.html` §15.5），16–18 章为描述式“反例：…”（`16-failure-modes.html` §16.5、`17-evolution.html` §17.5、`18-evaluation.html` §18.4）。
  - 建议：全部改为“反例：一句话概括”，与 16–18 章一致；STYLE-GUIDE 只要求有反例，未规定裸标题，统一为描述式更利于目录扫描。
- **`appendix-d-glossary.html:27` 行内代码说明渲染成空标签**。原文“……始终保留英文原形，用行内 `<code>&lt;code&gt;</code>`。” 浏览器会显示“用行内 <code></code>”，看起来像一个空的代码元素，读者不解其意。
  - 建议：改为“以行内代码样式呈现”，或“用 `<code>` 标签包裹”（需再转义一次），避免出现空的 `<code></code>`。
- **高频对偶句式“不是 A，而是 B”在 09–18 章密度过高**。例：`09-test-governance.html:21` “失败是问题，不是指令”、`:29` “反例，不是一个结论”；`10-integration-closeout.html:21` “两者都不是‘再 review 一遍’”；`12-observability.html:21` “状态不是一段叙述，而是……”。该句式本身精确，但连续多章、每章多次出现会形成腔调。
  - 建议：保留关键判断处的对偶，其余改成直陈（如“X 是……；Y 不是”），降低重复感。

## 已验证

- 逐字通读 `09`–`18` 共 10 章与附录 `A`–`E` 共 5 篇，未跳读。
- 对照 `STYLE-GUIDE.md` §1.2 三类陈述：各章均以“当前实现 / 设计意图 / 未来演进”显式标注（如 `09:211`、`11:213`、`12:150`、`13:201`、`16:249`、`17:251`、`18:120`），未发现把设计意图写成“已经”的混写。
- 对照 §5 术语表：`Expected Change/EC`、`oracle`、`freeze`、`baseline`、`claim`、`capability token`、`evidence`、`verdict`、`gate`、`G0/G3/G0-R`、`closeout`、`staging`、`ledger` 均一概念一词，未发现同一概念两种中文译名。
- 逐篇核对图号、表号连续性：09–18、附录 A、B、D、E 均连续；仅附录 C 表号 C.4/C.5 倒序（已列 P1）。
- 核对跨章链接：16→17/18、18→17/14/16/appendix-a、附录 A/B/C/D/E 的相互链接及各章回指，全部指向真实存在的 `*.html` 文件，无死链。
- 核对附录“查阅优先”体例：A–E 均以“只做索引、不重复正文论证”开头并以表格为主体，未出现章节式长论证，符合要求。
- 用 `grep` 统计反引号并核实 `assets/book.js`（183 行）不含 Markdown/反引号转换逻辑，确认 12–15 章的反引号会在浏览器原样显示。
