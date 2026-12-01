#!/usr/bin/env bash
# guard-tests.sh — acceptance tests for the leo-team-plugin control layer (T1–T15).
# Usage: bash plugins/leo-team-plugin/tests/guard-tests.sh
# Creates a throwaway git repo per case; never touches the real project.
set -uo pipefail

PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS="$PLUGIN_ROOT/scripts"
PASS=0
FAIL=0
FAILED_NAMES=()

say() { printf '%s\n' "$*"; }

check() { # check <name> <expected-substring|!absent> <haystack>
  local name="$1" want="$2" hay="$3"
  if [[ "$want" == "!"* ]]; then
    if [[ "$hay" == *"${want:1}"* ]]; then
      say "  ✗ $name (unexpected: ${want:1})"; FAIL=$((FAIL+1)); FAILED_NAMES+=("$name")
    else
      say "  ✓ $name"; PASS=$((PASS+1))
    fi
    return
  fi
  if [[ "$hay" == *"$want"* ]]; then
    say "  ✓ $name"; PASS=$((PASS+1))
  else
    say "  ✗ $name (missing: $want)"; FAIL=$((FAIL+1)); FAILED_NAMES+=("$name")
  fi
}

new_repo() {
  local dir
  dir="$(mktemp -d)"
  ( cd "$dir" && git init -q && git config user.email t@t && git config user.name t \
    && git commit -q --allow-empty -m init \
    && git checkout -q -b feat/300-demo )
  mkdir -p "$dir/.team"
  printf '%s' "$dir"
}

run_hook() { # run_hook <repo> <mode> <payload-json>
  ( cd "$1" && printf '%s' "$3" | LEO_TEAM_DIR="$1/.team" bash "$SCRIPTS/validate-lane-write.sh" "$2" )
}

flow() { ( cd "$1" && LEO_TEAM_DIR="$1/.team" bash "$SCRIPTS/flow.sh" "${@:2}" ); }

bootstrap() { # bootstrap <repo> <mission>
  flow "$1" init --run 300-demo >/dev/null
  flow "$1" add-unit --id U-01 --owner spec-executor --files "src/a.py" >/dev/null
  flow "$1" add-unit --id U-02 --owner spec-executor --files "src/b.py" >/dev/null
  case "$2" in
    gate) flow "$1" transition --to gate >/dev/null ;;
    executing) flow "$1" transition --to gate >/dev/null; flow "$1" transition --to executing >/dev/null ;;
    reviewing) flow "$1" transition --to gate >/dev/null; flow "$1" transition --to executing >/dev/null; flow "$1" transition --to reviewing >/dev/null ;;
  esac
}

# ------------------------------------------------------------------ T1
say "T1  mission=gate releases the Stop hook"
R=$(new_repo); bootstrap "$R" gate
OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
check "T1 stop allowed at gate" "!" "\"decision\"" "$OUT"
check "T1 WAITING.json written" "" "$(test -f "$R/.team/300-demo/WAITING.json" && echo yes)"

# ------------------------------------------------------------------ T2
say "T2  PM pushes its own work branch without a grant"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin feat/300-demo"}}')
check "T2 push feat/* allowed" "!" "deny" "$OUT"

# ------------------------------------------------------------------ T3
say "T3  push to main without a grant is refused with a next step"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
check "T3 push denied" "permissionDecision" "$OUT"
check "T3 next names grant request" "flow.sh grant request --scope push --branch main" "$OUT"

# ------------------------------------------------------------------ T4
say "T4  an approved grant allows exactly one push"
flow "$R" grant request --scope push --branch main >/dev/null
flow "$R" grant approve --id G-001 --evidence "user said push it" >/dev/null
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
check "T4 granted push allowed" "!" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
check "T4 one-time grant consumed" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T5
say "T5  an expired grant does not allow a push"
flow "$R" grant request --scope push --branch main >/dev/null
flow "$R" grant approve --id G-002 --evidence "second" --ttl-minutes 1 >/dev/null
python3 - "$R/.team/300-demo/authority.json" <<'PY'
import json,sys
p=sys.argv[1]; d=json.load(open(p))
for g in d["grants"]:
    if g["id"]=="G-002": g["expires_at"]="2000-01-01T00:00:00Z"
json.dump(d,open(p,"w"),indent=2)
PY
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
check "T5 expired grant denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T6
say "T6  PM writes team artifacts while an executor holds the claim"
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/.dev/300-demo/generated/team-plan.md\"}}")
check "T6 PM team-plan.md allowed" "!" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/.dev/300-demo/generated/decisions.md\"}}")
check "T6 PM decisions.md allowed" "!" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/.team/300-demo/verdicts/exec-300-u01.json\"}}")
check "T6 PM verdict file allowed" "!" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T7
say "T7  a reviewer verdict is writable after the claim is released"
flow "$R" release >/dev/null
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/.team/300-demo/verdicts/V-01-U-01.json\"}}")
check "T7 verdict allowed with no claim" "!" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/.dev/300-demo/generated/findings.md\"}}")
check "T7 findings allowed with no claim" "!" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T8
say "T8  a write outside the claim is refused with a scope request"
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/src/unrelated.py\"}}")
check "T8 out-of-scope write denied" "permissionDecision" "$OUT"
check "T8 next names scope request" "flow.sh scope request --unit U-01" "$OUT"
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/src/a.py\"}}")
check "T8 in-scope write allowed" "!" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T9
say "T9  a hand edit of flow.json is reported by verify-state"
python3 - "$R/.team/300-demo/flow.json" <<'PY'
import json,sys
p=sys.argv[1]; d=json.load(open(p)); d["run"]="tampered"; json.dump(d,open(p,"w"),indent=2)
PY
OUT=$(flow "$R" verify-state)
check "T9 digest mismatch reported" "digest mismatch" "$OUT"
OUT=$(flow "$R" verify-state --repair)
check "T9 repair re-stamps" "Repaired" "$OUT"
OUT=$(flow "$R" verify-state)
check "T9 clean after repair" "State OK" "$OUT"

# ------------------------------------------------------------------ T10
say "T10 the Stop-block budget releases after N identical blocks"
R=$(new_repo); bootstrap "$R" executing
DECISIONS=""
for _ in 1 2 3 4 5; do
  OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
  [[ "$OUT" == *'"decision": "block"'* ]] && DECISIONS="${DECISIONS}B" || DECISIONS="${DECISIONS}A"
done
check "T10 first blocks then releases" "BBBA" "$DECISIONS"

# ------------------------------------------------------------------ T11
say "T11 a lease held by another session blocks acquisition"
R=$(new_repo); bootstrap "$R" executing
flow "$R" lease acquire --session AAAA >/dev/null
OUT=$(flow "$R" lease acquire --session BBBB 2>&1)
check "T11 second lease refused" "lease held by AAAA" "$OUT"
OUT=$(flow "$R" lease acquire --session BBBB --force true 2>&1)
check "T11 forced takeover works" "Lease acquired by BBBB" "$OUT"

# ------------------------------------------------------------------ T12
say "T12 await returns as soon as the lane moves"
R=$(new_repo); bootstrap "$R" executing
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
flow "$R" transition --to in_progress --unit U-01 >/dev/null
( sleep 2; flow "$R" transition --to for_review --unit U-01 >/dev/null ) &
OUT=$(flow "$R" await --unit U-01 --until for_review --timeout 20)
wait
check "T12 await observed for_review" "Reached for_review" "$OUT"

# ------------------------------------------------------------------ T13
say "T13 spawn guidance names the namespaced agent"
OUT=$(grep -c 'leo-team-plugin:spec-' "$PLUGIN_ROOT/skills/spec-coding-team-skill/SKILL.md" || true)
check "T13 skill documents namespaced agent name" "" "$(test "${OUT:-0}" -ge 1 && echo yes)"

# ------------------------------------------------------------------ T14
say "T14 auditor=true never blocks on a missing audit before review"
R=$(new_repo); bootstrap "$R" executing
flow "$R" set --science-gate-auditor true >/dev/null
OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
check "T14 no audit complaint pre-review" "!" "science-audit.md does not exist" "$OUT"
flow "$R" transition --to reviewing >/dev/null
OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
check "T14 audit required at review" "science-audit.md does not exist" "$OUT"

# ------------------------------------------------------------------ T15
say "T15 work units can be repartitioned without editing JSON"
R=$(new_repo); bootstrap "$R" executing
flow "$R" unit split --unit U-01 --into U-03 --files "src/a.py" >/dev/null
OUT=$(flow "$R" unit move-file --from U-02 --to U-03 --file "src/b.py")
check "T15 move-file succeeded" "Moved src/b.py: U-02 → U-03" "$OUT"
OUT=$(flow "$R" verify-state)
check "T15 state still consistent" "State OK" "$OUT"
OUT=$(flow "$R" unit set-files --unit U-01 --files "**" 2>&1)
check "T15 broad glob rejected" "too broad" "$OUT"

# ------------------------------------------------------------------ T16
say "T16 force-push follows the same ladder"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push --force origin feat/300-demo"}}')
check "T16 force-push to feat/* allowed" "!" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push -f origin main"}}')
check "T16 force-push to main denied" "permissionDecision" "$OUT"
check "T16 denial is about force" "force" "$OUT"

say ""
say "PASS=$PASS FAIL=$FAIL"
if [ "$FAIL" -gt 0 ]; then
  printf 'failed: %s\n' "${FAILED_NAMES[*]}"
  exit 1
fi
