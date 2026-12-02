# Capability Table (tool capability model)

> The first gate for irreversible actions. By default, unlisted tools are
> allowed with an `info` advisory and recorded in `audit/events.jsonl`;
> `SANCAI_STRICT=1` restores deny-by-default (fail closed).

## Shape

```json
{
  "Read":  {"reversible": true,  "network": false, "mutates_external_state": false},
  "Write": {"reversible": true,  "network": false, "mutates_external_state": false},
  "Edit":  {"reversible": true,  "network": false, "mutates_external_state": false},
  "Bash":  {
    "reversible": false,
    "network": false,
    "mutates_external_state": true,
    "allowed_commands": ["npm test", "git diff", "rg "]
  },
  "mcp__email__send":      {"reversible": false, "network": true, "mutates_external_state": true},
  "mcp__github__merge_pr": {"reversible": false, "network": true, "mutates_external_state": true}
}
```

## Decision

```text
reversible = true if and only if:
  1. it only touches paths inside owned_files
  2. git revert can fully undo it
  3. it has no external side effect (email / payment / external API / permissions / production DB)
  4. data_impact == none

Otherwise it is irreversible.
```

## Rules

- A tool not in the table is allowed with an `info` advisory (`cap.unknown_tool`);
  `SANCAI_STRICT=1` restores deny-by-default.
- Human-decision CLIs (`sancai_state.py sign/accept`, `sancai_escalate.py
  approve/reject`, `sancai_requirements.py promote/accept/defer/reject`, and
  `sancai_human.py`) normally run in a human session. In default mode the agent
  may call them after an explicit conversational confirmation; the hook records
  `hook.human_command`. `sancai_decide.py` remains the native-prompt path when a
  host confirmation is wanted. Strict mode denies the direct CLI.
- `Write` / `Edit`: a path outside the active claim's `owned_files` records a
  `caution` advisory; strict mode denies.
- `Bash`: commands outside `allowed_commands` record a `caution` advisory;
  strict mode denies. Shell metacharacters are a `caution`/`strong` reminder.
- MCP tools use the same table; they are not parsed as Bash.
- Version the capability table; changes should be reviewed and audited.

## Irreversible actions

An irreversible action records a `strong` advisory (`cap.irreversible`) and may
use an optional one-time token as an audit aid:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/sancai_decide.py" mint \
  --run <run> --action "<action>" --diff-sha "<sha>"
```

The hook turns the mint into the native permission prompt when one is requested.
No secret is involved. The token binds action + diff + nonce + expiry, is
single-use, and records that a human approved that exact action. In default mode
the agent can proceed without it after telling the human; strict mode requires it.

## Boundary

The plugin is not a sandbox. Arbitrary syscalls inside a process, and behavior not wrapped by a tool, must be contained by an OS sandbox, devcontainer, or least-privilege account.

Build and test runners (`npm test`, `make test`, `uv run pytest`, …) execute
repository code by design. An executor that owns test files can change what
those runners do; the hidden acceptance checks are the harness-side backstop,
and a real sandbox is still required for hostile code.
