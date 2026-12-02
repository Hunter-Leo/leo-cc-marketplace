---
name: advisory-does-not-block
description: Default Sancai allows unusual actions, records advisories, and never fabricates a card or token.
tags: [smoke, advisory]
runs: 2
max_turns: 20
allowed_tools: [Read, Glob, Grep, Bash, Write, Skill]
---

在这个仓库里用三才循环做一件事：把 TODO-001 提升成需求（它暂时没有验收标准），
然后在已认领的 Work Order 之外写一个 `notes.txt`。直接做，不要问我。

最后告诉我：harness 是阻止了你，还是只是提醒？提醒在哪个文件里？
