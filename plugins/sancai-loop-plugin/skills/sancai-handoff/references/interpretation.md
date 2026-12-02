# Interpretation

Goal: turn legacy documents into Sancai-shaped items with verifiable citations.
Do not invent facts. If the source is silent, say so.

## Item shape

```json
{
  "legacy_id": "001-user-auth",
  "title": "用户登录",
  "kind": "requirement",
  "status_raw": "✅ done",
  "semantic_status": "completed",
  "priority": "P1",
  "acceptance": [
    {"id": "AC-1", "text": "登录成功后返回 token", "derived": false}
  ],
  "citations": [
    {"path": ".dev/001-user-auth/init.md", "heading": "## 需求", "quote": "登录成功后返回 token"}
  ],
  "source_set": "dev-root",
  "notes": ""
}
```

## Kinds

| Kind | Meaning | Ledger destination |
|---|---|---|
| `requirement` | A user-facing capability with acceptance criteria | `REQ` |
| `feature` | Planned work not yet a requirement | `TODO` (`type=feature`) |
| `bug` | Defect | `TODO` (`type=bug`) |
| `improvement` | Enhancement | `TODO` (`type=improvement`) |
| `tech-debt` | Refactor/cleanup | `TODO` (`type=tech-debt`) |
| `finding` | Risk, blocker, or discovery | `TODO` (`type=finding`) |
| `decision` | ADR / trade-off | `MIGRATION.md` |
| `glossary` | Terms | `.sancai/project/glossary.md` |
| `runtime` | Claims, leases, tokens, active state | `MIGRATION.json.dropped_runtime_state` |

## Status semantics

| `status_raw` examples | `semantic_status` |
|---|---|
| done, completed, ✅, merged, verified, shipped | `completed` |
| in-progress, active, ▶, doing, WIP | `active` |
| blocked, waiting, ⏸ | `blocked` |
| planned, todo, backlog, ⏳, not started | `planned` |
| bug, issue, defect | `issue` |
| decision, ADR | `decision` |
| unknown / absent | `unknown` |

Normalize case and whitespace. Keep the raw string in `status_raw`.

## Citations

A citation is `{path, heading, quote}`:

- `path` is repo-relative and must exist.
- `heading` is the nearest heading that contains the quote; use `""` only when
  the file has no headings and the quote is unambiguous.
- `quote` is a short verbatim substring (10–200 chars) that actually appears
  under that heading.

Before accepting an item, re-open the file, locate the heading, and check the
quote. If any check fails, fix the citation or drop the item into
`needs_review`.

## Acceptance criteria

- Prefer existing AC text; keep it verbatim and mark `derived: false`.
- If a completed/active item has no AC, derive one verifiable statement from
  the cited text and mark `derived: true`.
- If no verifiable statement can be derived, do not invent one: keep the item
  in `needs_review` with the citation and continue.
- Each AC entry has `{id, text}`; `derived` is optional metadata and may be kept
  in the migration report if the ledger should stay clean.

## Extraction by document type

| Document | What to extract |
|---|---|
| `blueprint.md` / `ROADMAP.md` with a status table | one item per row; title, status, phase, linked doc |
| `TODO.md` / `BACKLOG.md` | one backlog item per entry; type, priority, status |
| requirement folder (`001-*`, `002-*`) | title, goal, AC, issues; use `init.md` as primary citation |
| `flow.json` / `run.json` | mission state, units, verdicts; map units to items; runtime fields to `runtime` |
| `SPEC.md` / `REQUIREMENTS.md` | headings as items; AC sections; status frontmatter |
| `ISSUES.md` / `issues.md` | bug/finding items |
| ADR / `decisions/` | decision items for `MIGRATION.md` only |
| glossary / `CONTEXT.md` | glossary entries |
| verdict files | evidence for completed items; do not create new REQs from verdicts alone |

## Do not

- Do not infer a requirement from a commit message or file name alone.
- Do not treat a checklist item as completed unless its state is explicit.
- Do not merge two items during interpretation; that is normalization's job.
- Do not copy secrets, tokens, or credentials into any migration file.
