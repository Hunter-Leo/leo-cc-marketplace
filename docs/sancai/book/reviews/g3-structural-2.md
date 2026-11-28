# 审校报告 · 结构 · 第 2 轮

## 结论
PASS WITH CHANGES

## P0（必须修）

- [09 / 附录 A / 附录 D] `09-test-governance.html:42`（并见图 9.1 的 desc `09-test-governance.html:53`、正文 `09-test-governance.html:230`）把“oracle 错”明确归为“不需要 EC”的分支；`appendix-a-schema.html:228` 却把 `oracle_fix` 列为 EC 的三种 `type` 之一；`appendix-d-glossary.html:104` 与 `:201` 又说“oracle fix 与 behavior change 是不同分支”“不是所有测试失败都需要 EC”。三处对同一个对象给出不相容的定义。证据：当前实现 `plugins/sancai-loop-plugin/scripts/sancai_change.py:19` 的 `TYPES = {"behavior_change", "corpus_rebaseline", "oracle_fix"}`，`plugins/sancai-loop-plugin/references/expected-change.md:164` 也定义 `oracle_fix` 为“the old test encoded the wrong expectation”。建议：先定一个口径。若按代码，09 应把 `oracle_fix` 作为第三种 EC 分支，图 9.1 的五分支改为六分支或在图注说明 `oracle_fix` 的例外，D.3/D.7 相应改写；若按设计意图“oracle 修复不走 EC”，则 A.7 必须删掉 `oracle_fix` 并说明代码中的 type 仅为兼容。无论选哪边，三处必须一致。

- [10 / 附录 B / 17] `10-integration-closeout.html:130` 明确说 `integration_policy` 存在但 `required=false` 是“显式降级”，不强制经过 `integrating`；但同章图 10.1（`10-integration-closeout.html:51`）、附录 B 图 B.1（`appendix-b-states.html:81`）与表 B.1（`appendix-b-states.html:104`）、`17-evolution.html` 图 17.2（`:166`）都只画/只写“没有 `integration_policy` 才允许 `executing → reviewing`”。同一个状态迁移在两处得到不相容的条件。证据：图 10.1 的分叉只有 `required?` 二值；表 B.1 的条件是“仅在没有 integration policy 的 legacy 路径”；而 10.3 的正文给出第三种状态。建议：把三张图和 B.1 表统一为三分支——无 policy / `policy.required=false` / `policy.required=true`；或在 10.3 删除 `required=false` 的降级说法。若保留 `required=false`，B.7 的“进入 reviewing”条件与 17.2 的图也必须同步。

## P1（应该修）

- [12] `12-observability.html:176` 与 `:178` 在同一小节内重复同一段 `.sancai/active` 说明（`init` 写入、`transition` 更新、`accept` / `abandon` 清空、`active.valid=false`），`:178` 还把 12.5 已讲过的 `graph.json` / `timeline` 读模型再讲一遍。读者会以为 12.6 有两个不同的 active 机制。建议：保留 `:176` 的完整说明，删除 `:178` 的重复句，只留一句“`graph.json` 与 `timeline` 同属读模型，见 12.5”。

- [13] `13-roles.html:144`（13.3 末段）已经列出派发字段（角色、阶段、run、上游产物、lane、输出路径、停止条件、会话策略）和四段输出契约；13.4（`:148` 与 `:150`）几乎逐字重复同一组七项字段和四段契约。结果是“机制一：PM 的能与不能”提前完成了“机制二：派发包与输出契约”，13.4 没有独立机制。建议：13.3 只保留 PM 的 owns / must-not 与“派发由 PM 发起”；把字段清单、输出契约、停止条件全部下移到 13.4，并在 13.3 用一句回指。

- [15] `15-operations.html` 有两组重复表号：`:135` 与 `:174` 都叫“表 15.1”，`:193` 与 `:229` 都叫“表 15.2”。同一章内表号必须连续且唯一（`STYLE-GUIDE.md` §1.5）。证据：`grep '<caption>' 15-operations.html` 返回四个 caption，两个 15.1、两个 15.2。建议：按出现顺序改为 15.1 / 15.2 / 15.3 / 15.4，或合并同主题的表。

- [附录 C / D] 附录 C（`appendix-c-commands.html`）与附录 D（`appendix-d-glossary.html`）没有 OUTLINE §5 附录契约要求的“反例”成分；C 只有“禁止路径”表与“常见失败”表，D 只有“六对混淆”表，二者都不是一个具体失败场景。A（A.1 常见误读）、B（B.3 常见误读）、E（E.1 最常见的考古错误）都有可检查的反例，C/D 缺项使五本附录的验收标准不一致。建议：C 补一个“在错误状态跑 accept / 手改 run.json”的具体反例；D 补一个“把 gate 当 verdict、把 claim 当锁”的误用场景；或者由主编明确修改 OUTLINE §5，声明附录的反例可由“禁止路径 / 混淆表”承担，并统一措辞。

## P2（可选）

- [09 / 13 / 16] science-required WO 无法在 `executing` 派生 `sancai-science-auditor`、`record-audit` 无 token / claim / identity 校验这一条当前实现缺口，在 `09-test-governance.html:211`、`13-roles.html:206`、`16-failure-modes.html:200` 三处用近乎相同的措辞重复。它不是三个不同的缺口，而是同一个缺口。建议：把完整陈述放在 13（角色与会话归属），09 只留一句“science 路由的独立性缺口见第 13 章”，16 只保留残余风险矩阵中的一行。

- [附录 B] 表 B.1（`appendix-b-states.html:106`）列出 `integrating` / `reviewing → executing` 的合法回退，但图 B.1（`:36`）只画了 G0-R fail → `executing`，没有画 `reviewing → executing`。图题说“五个状态与放弃路径”，读者按图操作会漏掉这条边。建议：在图 B.1 补一条带条件的虚线（“存在失败 integration attempt”），或在图注明确“本图省略 `reviewing → executing`，见表 B.1”。

- [17] `17-evolution.html` 的图 17.2（`:166`）与 `10-integration-closeout.html` 的图 10.1（`:51`）画的是同一个“最后一个 WO 已验证 → 无 policy 走 `reviewing` / required 走 `integrating`”分叉；17.4 只是换了一个论证角度（兼容性），图本身没有新增结构。建议：17.2 改为引用图 10.1 的一句话，或把它升级为“三分支兼容图”（补上 `required=false`），否则它是第 10 章主图的重复。

## 已验证

- 逐章通读 `09-test-governance.html` 至 `18-evaluation.html`，以及 `appendix-a-schema.html` 至 `appendix-e-archaeology.html`，核对七件套是否齐全：十章均有“本章问题 / 设计推导 / 主图 / 机制 / 反例 / 代码坐标 / 本章边界”，未发现缺项。
- 检查 08→09 与 11→12 的论证弧：`08-verification.html:281` 明确把“测试失败如何分类”交给第 9 章，09.1 以历史测试失败开场；`11-loop-control.html:248` 明确把状态观察交给第 12 章，12.1 以“到哪了”开场。两处衔接成立。
- 检查所有本地跨章链接：15 个文件中的 `href` 均指向存在的文件，无断链。
- 检查 `body[data-chapter]` 与 `assets/book.js` 的 `BOOK.chapters` id：09–18、A–E 全部一致。
- 检查 h2 编号连续性：15 个文件的章内编号均连续（15 章现为 15.1–15.8）。
- 检查图号与表号：除第 15 章两组重复表号外，其余章节与附录连续；图号未发现重复。
- 按 OUTLINE §4.2 的概念归属抽查：09 的 EC / oracle、10 的 G0-R / closeout、11 的预算 / 指纹、12 的状态对象 / 卡片、13 的角色 / 会话、14 的 capability / hook、16 的失败分类、17 的扩展、18 的 eval，基本遵守“唯一详细展开”规则；主要例外是 science-auditor 缺口在三章重复（见 P2）。
- 按 OUTLINE §6 抽查附录是否复制正文：A–E 均以表格、索引、冲突裁决为主，未发现整段复制章节论证；附录 E 的“已裁决 / 未关闭冲突”表承担了正文没有的仲裁功能。
- 未做代码事实核对与文字润色（按结构编辑 lens 排除）；代码只用于验证跨章定义是否与实现相容（`sancai_change.py:19`、`references/expected-change.md:164`）。
