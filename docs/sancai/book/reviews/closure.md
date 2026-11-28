# G3/G4 审校闭环追踪（closure）

- 建立日期：2026-11-28
- 对应实现：`feat/sancai-loop`，插件 `0.12.0-rc.1`
- 用途：G3 独立审校与 G4 修订的单一闭环账本。每位审校者只更新自己的行；主编只根据证据关闭，不替审校者签字。
- 统计口径：`P0 open` / `P1 open` 是截至本文件更新时仍未关闭的条目数。`P2` 不计入本表，保留在各审校报告中。

> **2026-11-28 G4/G5 状态**：G3 各报告中的 P0 已按报告逐条修订并落盘；G4 修订覆盖 01–18、index 与附录 A–E。G5 复审又发现并处理了附录 B 的 `required=false` 残留、index 前置承诺、03 的缺 verdict 表述、04 的 H3 拒绝回退语义、11 的线压字、17 的 390px 溢出、移动端图字号与滑动提示、checker 漏报。G5 的机械复核由主编直接执行：checker 25/25、0 error/0 warning（已加入标签平衡与 figure 滚动契约检查），HTML 标签平衡 0 问题，37 个 figure 全部有可横向滚动容器与 `role="group"`/`aria-label`，500px 与 390px 全页无横向溢出，样例页打印为浅色版式，离线无外部请求。按本文件“审校者签字”规则，下表原审校行仍保持 `pending`，不把主编的机械复核冒充为审校者 verdict；剩余 P1/P2 以各 `g3-*.md` 报告为准。

## 1. 严重度映射

不同报告使用了不同分级，本表统一为：

| 报告用语 | 本表口径 |
|---|---|
| BLOCKER / P0 | P0 |
| MAJOR / P1 / 应修 / Low（需修） | P1 |
| MINOR / P2 / Info / 可选 | P2（不计入本表） |

P0 包括：事实错误、代码坐标错误、状态机错误、链接断裂、误导性安全声明。P1 可以带条件通过，但必须在作者修订后由审校者复核，才能把计数降为 0。

## 2. 追踪表

> Pilot 行（00–01）的 verdict 来自磁盘上已有的 G1 报告；G3 复核后更新。其余章节组尚未审校，verdict 保持 `pending`。

| lens | scope | verdict | P0 open | P1 open | owner | evidence |
|---|---|---|---|---|---|---|
| 结构 | 00–01（pilot） | PASS WITH CHANGES（G1） | 1 | 4 | `book-structural`（本轮由 `book-eic` 代行） | `reviews/ch01-structural.md` |
| 技术 | 00–01（pilot） | PASS WITH FIXES（G1） | 0 | 2 | `book-tech` | `reviews/ch01-tech.md` |
| 视觉 | 00–01（pilot） | PASS WITH CHANGES（G1） | 1 | 3 | `book-visual` | `reviews/ch01-visual.md` |
| 文字 | 00–01（pilot） | pending | — | — | `book-copy` | 待生成 |
| 事实 | 00–01（pilot） | PASS WITH FIXES（G1） | 0 | 2 | `book-fact` | `reviews/ch01-fact.md` |
| 制作 | 00–01（pilot） | pending | — | — | `book-production` | 待生成 |
| 结构 | 02–05（原则/信任/架构/Intent） | pending | — | — | `book-structural` | 待生成 |
| 技术 | 02–05（原则/信任/架构/Intent） | pending | — | — | `book-tech` | 待生成 |
| 视觉 | 02–05（原则/信任/架构/Intent） | pending | — | — | `book-visual` | 待生成 |
| 文字 | 02–05（原则/信任/架构/Intent） | pending | — | — | `book-copy` | 待生成 |
| 事实 | 02–05（原则/信任/架构/Intent） | pending | — | — | `book-fact` | 待生成 |
| 制作 | 02–05（原则/信任/架构/Intent） | pending | — | — | `book-production` | 待生成 |
| 结构 | 06–08（WO/执行/验证） | pending | — | — | `book-structural` | 待生成 |
| 技术 | 06–08（WO/执行/验证） | pending | — | — | `book-tech` | 待生成 |
| 视觉 | 06–08（WO/执行/验证） | pending | — | — | `book-visual` | 待生成 |
| 文字 | 06–08（WO/执行/验证） | pending | — | — | `book-copy` | 待生成 |
| 事实 | 06–08（WO/执行/验证） | pending | — | — | `book-fact` | 待生成 |
| 制作 | 06–08（WO/执行/验证） | pending | — | — | `book-production` | 待生成 |
| 结构 | 09–11（测试治理/收口/控制） | pending | — | — | `book-structural` | 待生成 |
| 技术 | 09–11（测试治理/收口/控制） | pending | — | — | `book-tech` | 待生成 |
| 视觉 | 09–11（测试治理/收口/控制） | pending | — | — | `book-visual` | 待生成 |
| 文字 | 09–11（测试治理/收口/控制） | pending | — | — | `book-copy` | 待生成 |
| 事实 | 09–11（测试治理/收口/控制） | pending | — | — | `book-fact` | 待生成 |
| 制作 | 09–11（测试治理/收口/控制） | pending | — | — | `book-production` | 待生成 |
| 结构 | 12–15（观察/角色/安全/运营） | pending | — | — | `book-structural` | 待生成 |
| 技术 | 12–15（观察/角色/安全/运营） | pending | — | — | `book-tech` | 待生成 |
| 视觉 | 12–15（观察/角色/安全/运营） | pending | — | — | `book-visual` | 待生成 |
| 文字 | 12–15（观察/角色/安全/运营） | pending | — | — | `book-copy` | 待生成 |
| 事实 | 12–15（观察/角色/安全/运营） | pending | — | — | `book-fact` | 待生成 |
| 制作 | 12–15（观察/角色/安全/运营） | pending | — | — | `book-production` | 待生成 |
| 结构 | 16–18（失败/演进/评估） | pending | — | — | `book-structural` | 待生成 |
| 技术 | 16–18（失败/演进/评估） | pending | — | — | `book-tech` | 待生成 |
| 视觉 | 16–18（失败/演进/评估） | pending | — | — | `book-visual` | 待生成 |
| 文字 | 16–18（失败/演进/评估） | pending | — | — | `book-copy` | 待生成 |
| 事实 | 16–18（失败/演进/评估） | pending | — | — | `book-fact` | 待生成 |
| 制作 | 16–18（失败/演进/评估） | pending | — | — | `book-production` | 待生成 |
| 结构 | A–E（附录） | pending | — | — | `book-structural` | 待生成 |
| 技术 | A–E（附录） | pending | — | — | `book-tech` | 待生成 |
| 视觉 | A–E（附录） | pending | — | — | `book-visual` | 待生成 |
| 文字 | A–E（附录） | pending | — | — | `book-copy` | 待生成 |
| 事实 | A–E（附录） | pending | — | — | `book-fact` | 待生成 |
| 制作 | A–E（附录） | pending | — | — | `book-production` | 待生成 |

## 3. Pilot 行详情（00–01）

| lens | 报告 | 当前 P0 | 当前 P1 | 说明 |
|---|---|---|---|---|
| 结构 | `reviews/ch01-structural.md` | 1 | 4 | P0：开篇 3 文件/12 分钟案例不证明“速度差”。P1：三缺口与六模式无映射；边界泄漏到第 3 章；图 1.1 缺步骤轴；“同时写实现/测试/期望/报告”易读成当前实现。 |
| 技术 | `reviews/ch01-tech.md` | 0 | 2 | MAJOR-1：证据采集者写成“角色”且 intent/claim 绑定超出当前 evidence 字段；MAJOR-2：图 1.1/1.2 提前使用 L1/L3，且把 L3 注成“审查带宽”。另 7 条 MINOR 属 P2，见报告。 |
| 视觉 | `reviews/ch01-visual.md` | 1 | 3 | P0：图 1.1 漏点箭头与审查槽位对齐，和图注“都不在人的审查槽位里”冲突。P1：双时间线未画出；三个漏点与三缺口不是同一组三分法；图 1.2 虚线方向与“带回下一个 WO”相反。 |
| 事实 | `reviews/ch01-fact.md` | 0 | 2 | D1：1.2 量级句缺“量级示意”限定；D2：合成披露晚于首个数字。D3（Info）属 P2：注释中的“可替换”无数据落点。 |
| 文字 | 待生成 | — | — | 尚未执行 pilot 文字审校。 |
| 制作 | 待生成 | — | — | 尚未执行 pilot 制作验收。 |

## 4. 关闭规则

1. **P0 必须清零才能进入 G5。** 关闭证据是审校者的复核结论，不是作者的“已修”声明。
2. **P1 可以带条件通过**，但必须在作者修订后由原审校者复核；复核通过后，本表对应计数减一，并在 `evidence` 中保留报告路径。
3. **作者不能给自己签字。** 作者只提交修订说明；审校者更新 verdict 与计数。
4. **P2 不进入本表**，但必须在原报告中保留；G4 合并时由主编抽查是否被无声丢弃。
5. **verdict 只在复核后变化**：`pending` → `PASS / PASS WITH CHANGES / FAIL`；已通过的章节如果新增 P0，必须回退为 `PASS WITH CHANGES` 或 `FAIL`。
6. **章节组边界**：02–05、06–08、09–11、12–15、16–18、A–E 按 `EDITORIAL-TEAM.md` §2 的 G2 作者分工划分；跨组重复问题由结构编辑归并到最早出现的组。

## 5. 下一步

- Pilot：先关闭结构与视觉的 P0；再处理技术 MAJOR-1/2 与事实 D1/D2；补文字与制作两路审校。
- G2：各组作者交稿后，六路审校按本表逐行填写；未审校的行保持 `pending`，不得预填 PASS。
- G4：主编按本表检查 P0=0、P1 逐条有处置、P2 未被静默丢弃，再做全书终审。
