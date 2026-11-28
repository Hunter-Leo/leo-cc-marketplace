# 第 01 章事实核查（ch01-fact）

- 核查对象：`docs/sancai/book/01-control-crisis.html`
- 事实基线：`docs/sancai/book/SOURCE-NOTES.md`（分支 `feat/sancai-loop`，插件 `0.12.0-rc.1`，2026-11-28）
- 核查范围：章节正文、表格、图注、代码坐标、版本页脚；仅对照以下源文件——`plugins/sancai-loop-plugin/.claude-plugin/plugin.json`、根 `.claude-plugin/marketplace.json`、`plugins/sancai-loop-plugin/README.md`、`plugins/sancai-loop-plugin/tests/pokayoke_audit.py`、`docs/sancai/design/first-principles-design.md`、`docs/sancai/design/observability-design.md`、`docs/sancai/book/OUTLINE.md`
- 结论：**PASS WITH FIXES**。无 WRONG 断言；两条低严重度措辞需要收口；两个 `[需资料编辑确认]` 注释均已查清（第 2 条附带一个未决项）。

## 1. 判定

| 维度 | 结论 |
|---|---|
| 版本/路径/字段等硬事实 | 全部 VERIFIED |
| 章节前向引用（第 2/3/5/6/8/9/11/14/16 章）文件名 | 全部与 `OUTLINE.md` 一致 |
| 机制保证是否夸大（非沙箱、证据所有权、hook 强制） | 未夸大；证据要求写成“要成立，必须”的设计条件，而非已完成事实 |
| 合成数字 | 事故场景已在阅读约定中标注为合成；仅 `1.2` 节一处量级句落在标注之外 |

## 2. Claim ledger（12 行，重复项已合并）

| # | 章节断言（位置） | 判定 | 依据 |
|---|---|---|---|
| C1 | 页脚“对应实现 v0.12.0-rc.1”（`01-control-crisis.html:297`） | VERIFIED | `plugin.json:4` = `0.12.0-rc.1`；`.claude-plugin/marketplace.json:52` 同为 `0.12.0-rc.1` |
| C2 | `first-principles-design.md` 含“九原则与六契约”（`:268`） | VERIFIED | `first-principles-design.md:45-54` 为 P1–P9；`:73-84`“六个契约就是内核”表列 Intent/Work Order/Capability/Evidence/Verdict/Decision 六项 |
| C3 | `observability-design.md` 讲“人能看到什么、看不到什么”（`:269`） | VERIFIED | `observability-design.md:66-84` 三类观察者接口；`:57-62` 非目标（不做 dashboard、状态不替代 gate） |
| C4 | `README.md` 含 Run、Work Order、G0/G3 门禁在流程中的位置（`:270`） | VERIFIED | `README.md:35-37`（add-wo→…→G0→G3）、`:62-83`（WO loop + G0/G3）、`:121-124`（Work Order 状态机）、`:144-147`（Gates at a glance） |
| C5 | `pokayoke_audit.py` “用脚本检查能力表与状态机前置条件是否拦住已知误用”（`:271`） | VERIFIED | `pokayoke_audit.py:2-4` docstring：asks the capability layer… checks the state machine's preconditions；脚本含 1–13 号场景（`:97,103,108,113,125,132,137,145,151,165,182,193,198`） |
| C6 | 表 1.1 前向引用第 5/6/8/9/11/14/16 章及图内第 3/2 章引用（`:154-159,46,136,167`） | VERIFIED | `OUTLINE.md` 章节文件名：`:174`(02)、`:185`(03)、`:207`(05)、`:218`(06)、`:240`(08)、`:251`(09)、`:273`(11)、`:306`(14)、`:328`(16)，链接 `href` 均匹配 |
| C7 | HTML 注释 1：pokayoke scenario 清单以脚本内编号为准，本章不列断言（`:275`） | RESOLVED | 脚本确以 `# 1.`–`# 13.` 编号；本章仅在表 1.2 描述用途、未逐条列举，注释成立 |
| C8 | HTML 注释 2：“几十次调用/十二分钟”为量级示例，若有 eval 数据可替换（`:276`） | PARTIAL / OPEN | `SOURCE-NOTES.md` 无任何评审时长或工具调用数的实测/eval 数据（§1.3 仅有测试通过数）；“可替换”当前无数据可用。事故场景已由 `:35` 阅读约定标注合成 |
| C9 | “几分钟内几十次工具调用、十几次文件修改；读 diff 以分钟计、跨文件影响以小时计”（`:42`） | UNVERIFIED（量级） | 无源数据；此句位于 `1.2` 设计推导，不在 `:35`“事故场景”合成标注覆盖内。属定性量级，措辞为“可以/以…计”，非测量值。建议加量级限定 |
| C10 | 事故数字“四十分钟后…十二分钟看 diff…三天后”（`:27`；`:251` 复用“十二分钟”） | 按约定不判失败 | `:35` 明写“文中的事故场景是合成示例，不对应任何真实团队”；`SOURCE-NOTES` 无对应实测量。仅提示：披露句在数字之后，读者先遇数字 |
| C11 | 保证边界：非沙箱 / 证据所有权 / hook 强制（`:136,255`） | PASS（未夸大） | 章节称证据“要成立，必须由被委托方之外的角色采集…”，为设计条件；`:255` 明确“第 14 章会给出当前实现里强制发生在哪一层”；未出现“Sancai 是沙箱”或“hook 已强制一切”类表述，与 `SOURCE-NOTES §1.2/§6.7`、`README.md` 不变量 5 一致 |
| C12 | 术语与图内标记：`owned_files`、`G0/G3`、`exit_code == 0`（`:156,270,198`） | VERIFIED | `owned_files` 为真实 WO 字段（`SOURCE-NOTES §2.5`；`pokayoke_audit.py:27` fixture）；G0/G3 为当前门禁命名（`SOURCE-NOTES §2.3`；`README.md:144-145`）；`exit_code == 0` 与 `sancai_check_ac.py` 语义一致（`SOURCE-NOTES §3.2`） |

## 3. 按严重度排序的差异与最小修法

**D1（Low）— `1.2` 节量级句缺少合成/量级标注**
- 位置：`01-control-crisis.html:42`“几分钟内产生几十次工具调用、十几次文件修改……理解跨文件影响以小时计”。
- 问题：该句在“设计推导”段，不在 `:35`“事故场景是合成示例”的覆盖范围内，可能被读成实测。
- 最小修法：改为“以量级计”或“典型地”，或在该句末加“（量级示意，非实测）”。不要改成新数字。

**D2（Low）— 合成披露晚于首个数字**
- 位置：`:27` 先出现“四十分钟后…十二分钟…三天后”，`:35` 才说明事故场景为合成。
- 问题：读者先遇数字、后见披露，易误读为案例。
- 最小修法：在 `:27` 句首或首次数字后加“（合成示例）”，`:35` 的完整说明保留。

**D3（Info）— 注释 2 的“可替换”当前无数据支撑**
- 位置：`:276`“若资料编辑有 eval 数据可替换”。
- 问题：`SOURCE-NOTES.md` 无评审时长/工具调用数的 eval 数据，“可替换”无落点。
- 最小修法：删除“若有 eval 数据可替换”从句，或改为“当前无实测数据，保留为量级示例”。

## 4. 给资料编辑的开放问题

1. **是否存在本章可用的人机评审耗时/工具调用数 eval 数据？** `SOURCE-NOTES.md §1.3` 仅记录测试通过数（204 passed in 85.34s）与 pokayoke 场景，无生产力数据。若无，请确认 D1/D2 的合成标注即为最终处理。
2. **页脚版本是否需固定到具体提交/日期？** 当前 `v0.12.0-rc.1` 与 `plugin.json:4`、`marketplace.json:52` 三处一致；建议在页脚或版权处补“基线日期 2026-11-28”以防后续漂移。
3. **注释 1 是否可删除？** 已确认脚本为 1–13 号场景、正文未逐条列举断言，注释无未决信息，可移除或转为编辑备注。
