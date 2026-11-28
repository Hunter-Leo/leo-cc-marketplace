# 第 01 章技术审校（G1）

- 审校对象：`docs/sancai/book/01-control-crisis.html`
- 对照基线：`docs/sancai/book/OUTLINE.md`（§5.01 章节契约、§4.2 概念归属）、`docs/sancai/book/STYLE-GUIDE.md`（§1.2 三类陈述、§5 术语、§6 坐标）、`docs/sancai/book/SOURCE-NOTES.md`（C01–C36、§8 冲突清单）、当前插件 `0.12.0-rc.1`
- 审校方式：逐段对照章节契约与事实底稿；抽查 `plugins/sancai-loop-plugin/README.md`、`docs/sancai/design/first-principles-design.md`、`docs/sancai/design/observability-design.md`、`plugins/sancai-loop-plugin/tests/pokayoke_audit.py`、`assets/book.js`
- 日期：2026-11-28

## 结论

**PASS WITH FIXES**

无 BLOCKER。章节的事实基线、因果论证与章节边界成立，六种失败模式与后续章节的归属全部正确；需要修的是两处术语/绑定表述（MAJOR）和若干坐标与措辞精度（MINOR）。所有修法都是一到两句的局部替换，不需要改结构或重写论证。

## Findings（按严重度）

### MAJOR-1 · 证据采集者写成“角色”，与术语表和 OUTLINE 冲突

- 位置：`01-control-crisis.html:136`，§1.3 证据缺失：
  > 证据要成立，必须由被委托方之外的角色采集，能哈希，能绑定到具体意图（Intent）、认领（claim）与 diff，并在收集后不可改。
- 为什么错：
  1. `STYLE-GUIDE.md` §5.2 把 harness/L2 定义为“确定性脚本、状态机、门禁、证据与账本的集合；**不是另一个 Agent**”。写成“角色”会让读者以为证据由一个 agent/role 采集，这与本书控制面模型相反。`OUTLINE.md` §03 的原文也是“由被委托方之外的 **harness** 采集”。
  2. “绑定到……认领（claim）”不是当前 WO 级 evidence 的实际字段。`SOURCE-NOTES.md` §4.1：G0 evidence 含 `run`、`work_order`、`collected_by`、`diff_sha` 等，没有 intent id 或 claim id；intent 绑定只出现在 G0-R 的 `intent_revision`，claim 不写进 evidence。该句若被读成“当前实现已这样绑定”，就是过度陈述。
- 修法：把“角色”改成“控制面（harness）”；并把 intent/claim 绑定显式标为第 3 章的契约要求，而非当前 G0 evidence 字段。例如：
  > 证据要成立，必须由执行者之外的控制面（harness）采集，能哈希、能绑定到 run、work order 与 diff；意图与 claim 的绑定是第 3 章的契约要求，字段落实见第 8 章。

### MAJOR-2 · 主图提前使用 L1/L3，且把 L3 注成“审查带宽”

- 位置：图 1.1（`01-control-crisis.html:72`、`:113`）：
  > L1 · Agent 动作密度
  > L3 · 人的审查带宽
  图 1.2（`:186`）也用 `L1 · owned_files 内`。
- 为什么错：
  1. `STYLE-GUIDE.md` §5.2 与 `OUTLINE.md` §4.2 都规定三平面 `L3/L2/L1` 首次出现于第 02 章；本章是全书正文第一章（00 之后），在此把 L1/L3 当作未定义的版图标签，违反术语首次出现规则。
  2. L3 的定义是“人类权威”，不是“审查带宽”。带宽是人的资源，把 L3 等号到带宽，会让读者在第 02 章学到三平面时形成错误映射。
  3. 主图只画 L1 与 L3、省略 L2（控制面），而本章的论点恰恰是“缺控制面”；用 L1/L3 标签会把“缺 L2”这件事藏进留白里，图的论证反而变弱。
- 修法：两条线改用中性名称“Agent 动作密度”/“人的审查带宽”，去掉 L1/L3；若必须保留编号，在图注加“（L1/L3 的定义见第 2 章）”。图 1.2 的“L1 · owned_files 内”改为“executor · 写域内”或类似。保留“控制面缺位”作为文字说明即可。

### MINOR-1 · “本章判断”只回收两个缺口，漏掉责任漂移

- 位置：`01-control-crisis.html:290`：
  > 自主性放大的是动作数量，不是判断质量；控制危机来自审查带宽与证据结构的不匹配，而不是模型是否愿意诚实。
- 为什么错：§1.3 明确给出三个结构性缺口——速度差、证据缺失、**责任漂移**。结论只回收“审查带宽”（速度差）与“证据结构”（证据缺失），第三个缺口没有进入本章判断，读者会以为责任漂移是次要脚注。
- 修法：改为“控制危机来自审查带宽、证据结构与决定点安置的不匹配”。

### MINOR-2 · §1.6 把四个坐标统称“设计讨论”，但其中两个是当前实现

- 位置：`01-control-crisis.html:260`：
  > 以下坐标用于把“问题”与仓库里的设计讨论对上……
  表 1.2 的四行分别是两份设计文档、`README.md`（当前角色与门禁）和 `pokayoke_audit.py`（测试脚本）。
- 为什么错：“设计讨论”无法涵盖 README（当前实现说明）与 pokayoke（当前测试），也与本章反复强调的“当前实现 / 设计意图”三分法不一致。
- 修法：改为“与仓库里的设计讨论和当前实现对上”，或在表内加一列/标注每行属于“设计讨论”还是“当前实现”。

### MINOR-3 · `observability-design.md` 的读法描述超出文件实际内容

- 位置：`01-control-crisis.html:269`：
  > 状态与证据如何被观察 / `人能看到什么、看不到什么`
- 为什么错：该文档实际回答“三类观察者如何读状态、状态为什么不能替代授权”（目标句在文件开头，`:174` 明确 `allowed` 只是观察层提示）。它没有专门讨论“看不到什么”这一节；当前描述会让读者去找一个不存在的局限性章节。
- 修法：改为“三类观察者如何读状态，以及为什么观察不等于授权”。

### MINOR-4 · pilot 构建中 8 个跨章链接指向尚未存在的文件

- 位置：`01-control-crisis.html:154–159`、`:284`，目标为 `05-intent.html`、`08-verification.html`、`09-test-governance.html`、`06-work-order.html`、`14-security.html`、`11-loop-control.html`、`16-failure-modes.html`、`02-first-principles.html`。
- 为什么错：当前 `docs/sancai/book/` 只有 `01-control-crisis.html` 与 `index.html`，这些链接在 pilot 构建里全部 404。文件名与 `assets/book.js` 的 `file` 字段逐字一致，所以这是“尚未写”而不是“写错文件名”。
- 修法：按 pilot 已知状态接受，或在预览构建时生成占位页；不要改文件名，否则会与 `book.js` 失配。

### MINOR-5 · 失败模式命名与 OUTLINE §16 的计划清单不一致

- 位置：表 1.1（`01-control-crisis.html:154–159`）vs `OUTLINE.md` §5.16。
- 为什么错：本章六模式（自述完成、假测试、越界写、不可逆泄漏、无限循环、范围蔓延）完全符合 §5.01 契约；但 §5.16 计划用另一组（假完成、证据伪造、越界、无限循环、范围蔓延、账本漂移）。“不可逆泄漏”在章 16 清单里无对应，“账本漂移”在章 01 里无对应，后续章节若照 OUTLINE 写会出现术语断层。
- 修法：主编在第 16 章定稿前统一两组名称；本章可加一句“第 16 章会按覆盖机制重新归类”，把差异显式化。

### MINOR-6 · 三个缺口与六种失败模式的关系没有一句话点明

- 位置：`01-control-crisis.html:142`（§1.3 收束）与 `:146`（§1.4 开头）。
- 为什么错：两组概念分属不同轴——三个缺口是**成因**，六种模式是**可观察症状**。章节没有说明这一点，读者容易尝试 1:1 映射，并在“假测试”同时关联证据缺失与责任漂移时感到重复。概念本身区分正确，缺的是那一句轴说明。
- 修法：§1.4 开头加一句：“三个缺口是成因；六种模式是它们在动作、期望、边界等控制点上的可观察形状。”

### MINOR-7 · “hook（工具调用拦截）”把 hook 的范围写窄了

- 位置：`01-control-crisis.html:255`：
  > 提示词约束表达，hook（工具调用拦截）与门禁约束行为
- 为什么错：当前 hooks 注册了 PreToolUse、PostToolUse、SubagentStop、Stop、PreCompact、UserPromptSubmit（`SOURCE-NOTES.md` §6.3）。把它们统称为“工具调用拦截”只覆盖了 PreToolUse，低估了 Stop/SubagentStop 在“阻止未终态 run 结束/校验 verifier”上的强制力。
- 修法：改为“hook（工具调用与生命周期拦截）”，或删掉括号注释，只说“hook 与门禁约束行为”。

## 已经足够强的部分

- **章节边界干净**：全章只命名问题，不提出解法；所有机制只给前向章节指路，且指路章节与 `OUTLINE.md` §4.2 的概念归属一致（独立性→03、测试治理→09、能力/hook→14、预算→11）。
- **因果链自洽**：速度差→抽样→证据缺失→抽样无法反驳→责任漂移→无人负责，逐句对应 `OUTLINE.md` §5.01 的核心论证；反例落在“当完成声明被接受时没有采集者”这一正确失败点，而不是泛泛的“模型不诚实”。
- **六种失败模式与章节归属正确**：与 §5.01 契约逐项吻合，表 1.1 的后续章节链接全部能对上 `book.js` 的真实文件名。
- **代码坐标真实、无编造行号**：四个路径全部存在；`pokayoke_audit.py` 的描述与其 docstring 完全一致（“asks the capability layer whether they would be allowed, and checks the state machine's preconditions”）；并且刻意不列举 scenario 数量、不写断言清单，避免了 README 的“13 个场景”与脚本实际 `result(...)` 调用数之间的口径差。
- **版本一致**：`plugin.json`、根 `marketplace.json`、`assets/book.js`、章节 footer 四处均为 `0.12.0-rc.1`。
- **骨架合规**：`data-chapter="01"`；`#sidebar`/`#chapter-nav` 为空；两张图都有 `role="img"`、`aria-labelledby`、`title`、`desc`；两张表都有 `caption`；无外部资源依赖。
- **规避了本项目的已知事实陷阱**：没有写“七个 Agent 并行”，没有把 `hidden_checks` 说成对 agent 保密，没有把 H3 accept 说成 git commit，没有断言 `reviewing → executing` 无条件存在，没有把旧设计文档里的 G0–G4 当作当前实现。

## 已核对、未发现问题的项

- 三个结构性缺口与六种失败模式没有互相冒充，也没有把“假完成”当成单一失败。
- 1.2 与 1.5 对第 3 章（独立性/证据）和第 9 章（测试治理/冻结）的归属正确。
- 1.6 对 `first-principles-design.md` 的描述“九原则与六契约的问题来源”属实：该文档 §2 有 P1–P9，§3 有六个契约。
- 1.7 的“本章边界”与 OUTLINE 的章节依赖表一致。
- 事故场景与“十二分钟看 diff”等量级示例已由 HTML 注释明确标注为非实测数据。
