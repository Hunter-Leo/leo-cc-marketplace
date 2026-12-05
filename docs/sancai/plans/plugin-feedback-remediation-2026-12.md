# Sancai 插件反馈修复计划（2026-12）

> 状态：proposed（本文件只定计划，不改代码）
> 依据：`docs/sancai/research/plugin-feedback-analysis-2026-12.html`、`docs/sancai/research/run-115-gate-field-report-2026-12.md`
> 范围：`plugins/sancai-loop-plugin/`；spec-coding 的两条反馈单列为 P2
> 非目标：不引入 worktree、不做沙箱、不新增 agent 角色、不改三层信任模型

## 1. 目标

把 run 115 暴露的问题收敛成四条可验证的约束：

1. **G0 证据可重入**：同一 worktree、同一测试结果，重跑 G0 得到相同 `evidence_sha`，并复用旧 `collected_at`。
2. **验证不反噬证据**：verifier 为某个 evidence 写 verdict 后，合法的 claim、attestation 写入和 gate 重跑不得让该 evidence 失效。
3. **attestation 不绑可增长文件**：优先绑定 subagent 自己的 transcript；父会话 transcript 只作辅助信息，不参与强校验。
4. **授权窗口覆盖验证**：verifier token 的有效期至少覆盖 `test_policy.timeout_seconds` 加余量，且缺失 claim 在 SubagentStop 就可见。

不变量保持不变：

- evidence 由 harness 产生，verifier 只读。
- `verdict_sha` + `evidence_sha` 仍是硬约束；不因 D3 放宽。
- 默认 advisory 行为不变；strict 模式才阻断。
- 现有 run 目录、旧 attestation、旧 token 仍可读。

## 2. 修复地图

```text
D1 输出归一化 ─────────┐
D4 claim 不再重置 freeze ─┼──> 证据稳定 ──> D2 gate 幂等
F1 token TTL 覆盖验证 ────┘

D3 优先 agent transcript ──┐
F2 无 claim 立即报错 ──────┴──> attestation 不再静默丢失

P2 spec-coding 路径/测试分层 ──> 独立小 PR，不阻塞 sancai 发布
```

依赖关系：

- **D1 和 D4 是解环的最小补丁**。修好它们，run 115 的“gate 重跑 → evidence 变 → verdict 失效”循环才会断。
- **D2 不靠删除 gate 重跑来解决**。保留重跑作为 freshness 检查，用 D1 让它幂等；再加显式诊断，避免下次静默失败。
- **D3 和 F2 必须在下次真实 run 前修**，否则 attestation 仍可能因父会话增长或 claim 缺失而不可用。
- **F1 独立**，可以最早合入。

## 3. 工作包总表

| WP | 优先级 | 对应缺陷 | 主要文件 | 退出条件 |
|---|---|---|---|---|
| WP-1 | P0 | D1 | `scripts/sancai_tests.py`、`scripts/sancai_check_ac.py` | 两次不同耗时的 G0 归一化后 evidence 字节相等 |
| WP-2 | P0 | D4 | `scripts/sancai_state.py` | `for_review` claim 不改变 manifest sha |
| WP-3 | P0 | F1 | `scripts/sancai_verdict.py` | token 有效期覆盖 test timeout + 余量 |
| WP-4 | P1 | D3 | `scripts/sancai_hook.py`、`scripts/sancai_gate.py` | 父会话增长不再导致 gate 拒绝；agent transcript 篡改仍拒绝 |
| WP-5 | P1 | F2 | `scripts/sancai_hook.py`、SKILL/角色文档 | 无 claim 时 SubagentStop 立即给出可操作错误 |
| WP-6 | P1 | D2 | `scripts/sancai_gate.py`、回归测试 | gate 连续两次 apply 结果稳定；证据变化有明确原因 |
| WP-7 | P2 | spec-coding 反馈 | spec-coding references/templates | 路径根统一、tasks.md 区分针对性测试与全量回归 |

---

## 4. WP-1（P0）D1：统一并补全输出归一化

### 问题

`normalize_output` 目前只处理 unittest 的 `Ran N tests in Xs` 和 `in N seconds`：

- `plugins/sancai-loop-plugin/scripts/sancai_check_ac.py:32-36`
- `plugins/sancai-loop-plugin/scripts/sancai_tests.py:12-15`（重复实现）

pytest 的 `13 passed in 0.22s`、`35 passed, 3686 deselected in 477.27s (0:07:57)` 原样进入 `checks[].output_sha` / `output_head`，导致每次 G0 的 `evidence_sha` 都变。

### 改动

1. 以 `sancai_tests.py` 为唯一实现，删除 `sancai_check_ac.py` 中的副本，改为调用 `tests.normalize_output(...)`。
2. 保留现有 unittest 规则，新增 pytest 汇总行规则，只替换**耗时**，保留计数、状态和 `=====` 边框。
3. 规则要覆盖：
   - `13 passed in 0.22s`
   - `1 failed, 12 passed, 2 warnings in 3.04s`
   - `35 passed, 3686 deselected in 477.27s (0:07:57)`
   - `no tests ran in 0.01s`
   - `===== 1 failed, 12 passed in 3.04s =====`
4. 不归一化 JSON report，不归一化测试计数或状态。

参考实现：

```python
PYTEST_SUMMARY = re.compile(
    r"(?m)^(?P<lead>\s*=*\s*)"
    r"(?P<body>(?:no tests ran|\d+ (?:passed|failed|skipped|deselected|"
    r"xfailed|xpassed|error|errors|warning|warnings))[^\n]*?)"
    r" in \d+(?:\.\d+)?s(?: \(\d+:\d+:\d+\))?"
    r"(?P<tail>\s*=*\s*)$"
)
out = PYTEST_SUMMARY.sub(
    lambda m: f"{m.group('lead')}{m.group('body')} in <time>s{m.group('tail')}",
    out,
)
```

`plugins/sancai-loop-plugin/scripts/sancai_integration.py:269` 已经调用 `tests.normalize_output`，会自动受益。

### 测试

新增 `plugins/sancai-loop-plugin/tests/test_normalization.py`，表驱动覆盖：

| 输入 A | 输入 B | 期望 |
|---|---|---|
| `13 passed in 0.22s` | `13 passed in 1.91s` | 归一化后相等 |
| `35 passed, 3686 deselected in 477.27s (0:07:57)` | 同结构不同耗时 | 归一化后相等 |
| `===== 1 failed, 12 passed in 3.04s =====` | 同结构不同耗时 | 归一化后相等 |
| `Ran 5 tests in 0.123s` | `Ran 5 tests in 9.8s` | 归一化后相等 |
| `13 passed in 0.22s` | `12 passed in 0.22s` | 归一化后**不**相等 |
| `deploy finished in 2 seconds` | 原文 | 不被误改 |

再加一个端到端测试（放 `test_governance.py`）：

- 假测试命令打印带随机/递增耗时的 pytest 汇总，但写出的 JSON report 完全一致。
- 连续跑两次 `sancai_check_ac.py`。
- 断言 `evidence_sha` 相同、`collected_at` 复用第一次的值。

### 验收

- 两次不同耗时的同结果 G0 产生字节相同的 stable evidence。
- 计数变化仍能改变 evidence。
- 全量测试通过。

---

## 5. WP-2（P0）D4：claim 只在真正 rework 时重置 freeze

### 问题

`plugins/sancai-loop-plugin/scripts/sancai_state.py:827` 的 `cmd_claim` 无条件调用：

```python
change.reset_freeze(root, run, args.wo)
```

`reset_freeze` 会把 frozen manifest 归档为 `.superseded-*`（`plugins/sancai-loop-plugin/scripts/sancai_change.py:558-563`）。下一次 G0 重新 freeze 时写入新的 `frozen_at`（`sancai_change.py:512`），`manifest_sha` 变化，evidence 变化，verdict 失效。

run 115 的现场是：为了写 attestation 而 claim，结果把刚验证过的 evidence 作废，形成死循环。

### 改动

只改 `cmd_claim` 的 freeze 分支：

```python
if wo["state"] != "for_review":
    change.reset_freeze(root, run, args.wo)
    append_event(root, run, "freeze_reset", {"wo": args.wo})
else:
    append_event(root, run, "freeze_preserved", {"wo": args.wo})
```

语义：

- `pending` / `in_progress` / `changes_requested` 的 claim：新尝试，允许重置 freeze。
- `for_review` 的 claim：验证用途，保留 manifest，不碰 evidence。
- 真正的 rework 流程仍是 `changes_requested → in_progress → claim`，因此仍会重置。

### 测试

在 `test_governance.py` 增加：

1. `test_for_review_claim_preserves_frozen_manifest`
   - 产生一次带 expected change 的 G0，记录 manifest sha。
   - transition 到 `for_review`，release claim，再 claim。
   - 断言 manifest 文件仍在、sha 不变、没有新的 `.superseded-*`。
2. `test_rework_claim_resets_frozen_manifest`
   - 走 `changes_requested → in_progress` 后 claim。
   - 断言旧 manifest 被归档，下一次 G0 生成新 manifest。

### 验收

- `for_review` claim 前后 `expected_change_manifest_sha` 不变。
- rework 仍能刷新 freeze，不引入“旧 manifest 永远锁死”的新问题。

---

## 6. WP-3（P0）F1：token TTL 覆盖一次真实验证

### 问题

`plugins/sancai-loop-plugin/scripts/sancai_verdict.py:33`：

```python
TOKEN_TTL_SECONDS = 600
```

run 115 的 AC-2 单条耗时 482s，verdict 在 token 过期 27.6s 后写入，attestation 被记为 `invalid`。

### 改动

1. `cmd_prepare` 读取 `intent.test_policy.timeout_seconds`，计算：

   ```python
   ttl = max(TOKEN_TTL_SECONDS, int(timeout_seconds or 0) + 300)
   ```

   允许 `SANCAI_VERIFIER_TOKEN_TTL` 覆盖，但必须做正整数校验，非法值回退默认并告警。

2. token payload 增加 `expires_at`，`_expired` 优先比较 `expires_at`；旧 token 没有该字段时回退 `created_at + TOKEN_TTL_SECONDS`。
3. 过期错误信息带出 TTL 和过期时间，方便现场判断。

### 测试

- 单元测试 `_expired`：
  - `expires_at` 在未来 → 未过期。
  - `expires_at` 在过去 → 过期。
  - 旧 payload 只有 `created_at` → 按 600s 回退。
- 集成测试：intent 的 `test_policy.timeout_seconds=1200`，prepare 后 token payload 的 `expires_at - created_at >= 1500s`。
- 现有 `test_verifier_token_is_required_and_single_use` 保持通过。

### 验收

- 长测试不会因为 600s TTL 被误杀。
- token 仍是一次性、绑定 evidence、绑定 run/WO；扩大的是时间窗，不是权限。

---

## 7. WP-4（P1）D3：attestation 优先 agent transcript，父会话只作辅助

### 问题

`plugins/sancai-loop-plugin/scripts/sancai_hook.py:777-792` 当前顺序是：

```python
payload.get("transcript_path") or payload.get("agent_transcript_path") ...
```

`transcript_path` 是父会话 JSONL。verifier 停止后主会话继续增长，`plugins/sancai-loop-plugin/scripts/sancai_gate.py:149-154` 再比对 `transcript_sha` 必然不等。

文档本来写的就是 agent transcript：

- `plugins/sancai-loop-plugin/skills/sancai-loop/SKILL.md:354`
- `plugins/sancai-loop-plugin/references/pm-role.md:58`
- `plugins/sancai-loop-plugin/agents/sancai-verifier.md:16`

实现与文档不一致，修实现即可。

### 改动

1. 调整优先级：

   ```python
   transcript = (
       payload.get("agent_transcript_path")
       or payload.get("agentTranscriptPath")
       or payload.get("transcript_path")
       or payload.get("transcriptPath")
   )
   transcript_kind = (
       "agent"
       if payload.get("agent_transcript_path") or payload.get("agentTranscriptPath")
       else "session"
   )
   ```

2. attestation 增加 `transcript_kind` 字段。
3. gate 的强校验只针对 `transcript_kind == "agent"`：

   ```python
   kind = attest.get("transcript_kind", "session")
   if transcript and kind != "session" and os.path.isfile(str(transcript)):
       if _file_sha(str(transcript)) != attest.get("transcript_sha"):
           problems.append("verifier transcript changed after attestation")
   ```

   旧 attestation 没有 `transcript_kind` 时按 `session` 处理，避免升级后旧 run 立刻失败；`verdict_sha`、`evidence_sha` 的硬校验不变。

4. 文档补一句：父会话 transcript 会增长，只作辅助证据；agent transcript 才是强校验对象。

### 测试

- hook 同时收到 `transcript_path` 和 `agent_transcript_path` 时，attestation 记录 agent 路径、`transcript_kind="agent"`。
- 只有 `transcript_path` 时，`transcript_kind="session"`；之后向该文件追加 500 行，gate 仍可 verified。
- agent transcript 被改写后，gate 必须 block。
- 更新 `test_core.py::test_verifier_stop_writes_attestation`（`:746`）的 payload，并新增父会话增长用例。

### 验收

- 父会话增长不再单独导致 gate 拒绝。
- agent transcript 仍保留篡改检测。
- 旧 attestation 可读。

---

## 8. WP-5（P1）F2：无 claim 时在 SubagentStop 立即报错

### 问题

`plugins/sancai-loop-plugin/scripts/sancai_hook.py:735-738`：

```python
claim = run_data.get("claim")
if not claim:
    allow()
```

verifier 停止时如果没有 claim，hook 静默跳过 attestation；直到 gate 报 `missing verifier stop attestation` 才暴露。文档没有写“验证期间要保持 claim”。

### 改动

1. 把 `agent_type` 的解析提前到 claim 判断之前。
2. 如果 `agent_type` 含 `verifier` 且没有 claim：
   - strict：block，`policy_id="hook.verifier_no_claim"`，消息写明“保持 claim 直到 verifier 停止并写入 attestation”。
   - advisory：记录 `verifier_stop_without_claim` 事件和 strong advisory，但不阻断。
3. 不尝试从 verdict 反推 WO。多 WO 场景下反推有歧义，显式要求 claim 更安全。
4. 更新文档：
   - `skills/sancai-loop/SKILL.md` 的 session policy。
   - `references/pm-role.md` 的 verification 流程。
   - `agents/sancai-verifier.md` 的 session policy。

### 测试

- `test_hook.py` 或 `test_core.py`：strict 下 verifier SubagentStop 无 claim → block，且没有写 attestation。
- 有 claim → 正常写 attestation。
- advisory 下无 claim → 不返回 block，但 audit events 含 `verifier_stop_without_claim`。

### 验收

- 缺失 claim 的失败点从 gate 前移到 verifier 停止时。
- 默认 advisory 模式的用户体验不被硬阻断改变。

---

## 9. WP-6（P1）D2：保留 G0 重跑，但让它幂等且可诊断

### 决策

**不删除 gate 的 G0 重跑。** `plugins/sancai-loop-plugin/scripts/sancai_gate.py:203-211` 的重跑是 freshness 检查：它防止用旧 evidence 通过 gate。删除它会削弱 fail-closed。

正确做法是：

- D1 让重跑结果稳定；
- D4 让验证用途的 claim 不再改变 manifest；
- gate 增加“证据在 gate 期间是否变化”的显式诊断。

### 改动

1. 重跑前记录 `evidence_before_sha`，重跑后记录 `evidence_after_sha`。
2. 如果两者都存在且不同，加入明确原因：

   ```text
   G0 evidence changed during gate; re-run G0 and re-verify before accepting
   ```

   现有的 `verifier evidence_sha does not match the current evidence` 保留，但新原因更贴近现场。
3. gate 结果增加字段：
   - `evidence_before_sha`
   - `evidence_after_sha`
   - `evidence_changed_during_gate`
4. 在 gate 代码注释和 verification 文档里写明：**G0 必须幂等；verdict 绑定的是 stable evidence，不是某一次运行的墙钟时间。**

### 测试

在 `test_governance.py` 增加一个 run-115-shaped 端到端用例：

1. 假测试命令输出 `N passed in <变化耗时>s`，JSON report 固定。
2. 第一次 G0，记录 `evidence_sha`、`collected_at`、`expected_change_manifest_sha`。
3. 写 verdict。
4. `gate --apply` → 必须 `verified`。
5. 再跑一次 G0 → `collected_at` 与 `evidence_sha` 不变。
6. 修改 `a.txt` 后再 gate → 必须 blocked，原因含 evidence changed / sha mismatch。

### 验收

- 同一 worktree 连续两次 gate apply 结果稳定。
- 真实代码变化仍能让 verdict 失效。
- gate 日志能直接说明是“证据变了”还是“verdict 本身不合格”。

---

## 10. WP-7（P2）spec-coding 的两条使用反馈

这两条不阻塞 sancai 0.13.x，单独开小 PR。

### 10.1 资源路径根不一致

CodonAdapt 的 spec 产物出现三种根：

- `plugins/cache/.../1.3.0`
- `plugins/marketplaces/...`
- `.agents/skills/...`

计划：

1. 盘点 `plugins/leo-dev-plugin/skills/spec-coding-skill/` 下所有引用插件资源的路径。
2. 统一为 `${CLAUDE_PLUGIN_ROOT}` 或文档约定的相对根。
3. 在 SKILL 的“资源定位”一节写死优先级，避免 agent 在三种根之间猜。
4. 加一个 grep 型校验（或文档检查清单），防止新引用再引入 cache 绝对路径。

### 10.2 tasks.md 没区分针对性测试与全量回归

protein-studio TODO-047 记录了长任务重复启动、`tasks.md` 不区分 targeted test 与 full regression。

计划：

1. 在 spec-coding 的 tasks 模板增加两个显式字段：
   - `targeted_verification`：本次改动最小验证命令与范围。
   - `full_regression`：合并前必须跑的全量命令与预计耗时。
2. 在 execution discipline 里要求：先跑 targeted，失败不进入 full；full 失败必须记录是否与本次改动相关。
3. 不改变现有任务文件格式，只加可选字段，避免破坏已有项目。

### 验收

- 新模板能直接看出“这次只跑什么”和“合并前还要跑什么”。
- 旧 tasks.md 不需要迁移。

---

## 11. 实施顺序

### Batch 0：基线

- 确认 `git status` 只有分析文档和本计划。
- 跑一遍现有测试，记录基线：

  ```bash
  python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -v
  ```

### Batch 1：解环（P0）

- WP-1 D1 归一化。
- WP-2 D4 freeze 条件。
- WP-3 F1 TTL。
- 先补失败测试，再改实现。

退出条件：run-115-shaped fixture 中，G0 重跑不再改变 evidence，`for_review` claim 不再改变 manifest，长测试 token 不过期。

### Batch 2：attestation（P1）

- WP-4 D3 transcript 优先级与 gate 校验。
- WP-5 F2 无 claim 报错。
- 更新 SKILL / pm-role / verifier 文档。

退出条件：父会话增长不阻断，agent transcript 篡改仍阻断，无 claim 在 SubagentStop 可见。

### Batch 3：gate 硬化与发布

- WP-6 D2 诊断字段与回归。
- 更新 `plugins/sancai-loop-plugin/CHANGELOG.md`。
- 版本从 `0.13.0-rc.2` 提到 `0.13.0-rc.3`。
- 全量测试 + 手工 fixture。

### Batch 4：P2

- WP-7 单独 PR，不混入 sancai 修复。

## 12. 回归与验收

### 12.1 必跑命令

```bash
python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -v
```

定向：

```bash
python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -p 'test_normalization.py' -v
python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -p 'test_governance.py' -v
python3 -m unittest discover -s plugins/sancai-loop-plugin/tests -p 'test_core.py' -v
```

### 12.2 run-115-shaped 手工验收

不依赖 protein-studio 的真实 run，构造一个最小复现：

1. 测试命令打印 `13 passed in <变化耗时>s`，JSON report 固定。
2. 第一次 G0，记录 `evidence_sha`、`collected_at`、`expected_change_manifest_sha`。
3. 准备 TTL 覆盖 1200s 测试的 verifier token。
4. verifier 写 verdict。
5. SubagentStop payload 同时带父会话和 agent transcript。
6. 向父会话 transcript 追加 500 行。
7. transition 到 `for_review`，release claim，再 claim。
8. 再跑 G0，确认 `evidence_sha`、`collected_at`、manifest sha 不变。
9. `gate --apply`，确认 `verified`。
10. 修改 `a.txt` 后再 gate，确认 blocked。

### 12.3 完成定义（DoD）

- [ ] WP-1 至 WP-6 的回归测试先失败、后通过。
- [ ] 全量测试通过。
- [ ] 默认 advisory 模式行为不变；strict 模式只增加明确的 fail-closed。
- [ ] 旧 run 的 attestation / token 仍可读。
- [ ] CHANGELOG 记录 D1–D4、F1–F2。
- [ ] SKILL、pm-role、verifier 文档写明“验证期间保持 claim”和“agent transcript 才是强校验对象”。
- [ ] 版本号与 marketplace 元数据同步。

## 13. 风险与回滚

| 风险 | 缓解 |
|---|---|
| 归一化过宽，掩盖真实输出变化 | 只替换耗时，保留计数/状态；用“计数变化必须不相等”的反向测试锁住 |
| 父会话 transcript 改为 advisory 削弱篡改证据 | `verdict_sha` + `evidence_sha` 仍是硬约束；agent transcript 仍强校验 |
| `for_review` 不重置 freeze 导致 rework 用旧 manifest | rework 走 `changes_requested → in_progress`，仍重置；加 rework 回归 |
| TTL 放大 token 重放窗口 | token 仍一次性、绑定 evidence；TTL 只按 test timeout + 余量放大 |
| 旧 attestation 没有 `transcript_kind` | 缺失时按 `session` 处理，保持可读；新 attestation 才启用 agent 强校验 |

回滚策略：每个 WP 独立提交；D1/D4/F1 可单独 revert，不影响数据结构迁移。没有不可逆的 schema 变更。

## 14. 待确认

1. **F2 选择“要求 claim”而不是“从 verdict 反推 WO”**：多 WO 场景下反推有歧义。如果希望 verifier 完全不需要 claim，需要单独设计 WO 绑定协议。
2. **spec-coding 的 P2 是否与 sancai rc.3 同批发布**：建议分开，避免把两个插件的验证面混在一起。
3. **TTL 默认余量 300s 是否足够**：run 115 的 AC-2 是 482s，300s 余量覆盖“测试 + verdict 写入”。如果现场还有长报告生成，可把余量提到 600s。
