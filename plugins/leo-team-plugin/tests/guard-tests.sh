#!/usr/bin/env bash
# guard-tests.sh — acceptance tests for the leo-team-plugin control layer.
# Usage: bash plugins/leo-team-plugin/tests/guard-tests.sh
# Each case builds a throwaway git repository; nothing here touches the project.
set -uo pipefail

PLUGIN_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SCRIPTS="$PLUGIN_ROOT/scripts"
PASS=0
FAIL=0
FAILED_NAMES=()

say() { printf '%s\n' "$*"; }
ok()  { say "  ✓ $1"; PASS=$((PASS + 1)); }
bad() { say "  ✗ $1 ($2)"; FAIL=$((FAIL + 1)); FAILED_NAMES+=("$1"); }

# has <name> <needle> <haystack> — the needle must appear
has() {
  local name="$1" needle="$2" hay="${3-}"
  if [ -z "$needle" ]; then bad "$name" "empty needle would always match"; return; fi
  case "$hay" in
    *"$needle"*) ok "$name" ;;
    *) bad "$name" "missing: $needle" ;;
  esac
}

# absent <name> <needle> <haystack> — the needle must not appear
absent() {
  local name="$1" needle="$2" hay="${3-}"
  if [ -z "$needle" ]; then bad "$name" "empty needle would always match"; return; fi
  case "$hay" in
    *"$needle"*) bad "$name" "unexpected: $needle" ;;
    *) ok "$name" ;;
  esac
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

bash_payload() { # bash_payload "<command>" -> JSON that survives quoting
  python3 -c 'import json,sys; print(json.dumps({"tool_input": {"command": sys.argv[1]}}))' "$1"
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
    executing)
      flow "$1" transition --to gate >/dev/null
      flow "$1" transition --to executing >/dev/null ;;
    reviewing)
      flow "$1" transition --to gate >/dev/null
      flow "$1" transition --to executing >/dev/null
      flow "$1" transition --to reviewing >/dev/null ;;
  esac
}

# ------------------------------------------------------------------ T1
say "T1  a human gate releases the Stop hook"
R=$(new_repo); bootstrap "$R" gate
OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
absent "T1 stop not blocked at gate" '"decision": "block"' "$OUT"
has "T1 WAITING.json written" "waiting_on" "$(cat "$R/.team/300-demo/WAITING.json" 2>/dev/null)"

# ------------------------------------------------------------------ T2
say "T2  the PM pushes its own work branch without a grant"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin feat/300-demo"}}')
absent "T2 push feat/* allowed" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T3
say "T3  push to main without a grant is refused with a runnable next step"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
has "T3 push denied" "permissionDecision" "$OUT"
has "T3 next names grant request" "flow.sh grant request --scope push --branch main" "$OUT"

# ------------------------------------------------------------------ T4
say "T4  an approved grant allows exactly one push"
flow "$R" grant request --scope push --branch main >/dev/null
flow "$R" grant approve --id G-001 --evidence "user said push it" >/dev/null
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
absent "T4 granted push allowed" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
has "T4 one-time grant consumed" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T5
say "T5  an expired grant does not allow a push"
flow "$R" grant request --scope push --branch main >/dev/null
flow "$R" grant approve --id G-002 --evidence "second" --ttl-minutes 1 >/dev/null
python3 - "$R/.team/300-demo/authority.json" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p))
for g in d["grants"]:
    if g["id"] == "G-002":
        g["expires_at"] = "2000-01-01T00:00:00Z"
json.dump(d, open(p, "w"), indent=2)
PY
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin main"}}')
has "T5 expired grant denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T6
say "T6  run artifacts stay writable while an executor holds the claim"
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
for f in ".dev/300-demo/generated/team-plan.md" ".dev/300-demo/generated/decisions.md" \
         ".team/300-demo/verdicts/U-01.json" ".dev/300-demo/generated/science-audit.md"; do
  OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/$f\"}}")
  absent "T6 write $f allowed" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T7
say "T7  product code is gated by the claim"
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/src/a.py\"}}")
absent "T7 in-claim code write allowed" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/src/unrelated.py\"}}")
has "T7 out-of-claim code write denied" "permissionDecision" "$OUT"
has "T7 next names scope request" "flow.sh scope request --unit U-01" "$OUT"
flow "$R" release >/dev/null
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/src/unrelated.py\"}}")
has "T7 code write denied with no claim" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T8
say "T8  harness-owned files are never writable by an agent"
for f in ".team/300-demo/flow.json" ".team/300-demo/events.jsonl" ".team/300-demo/authority.json"; do
  OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/$f\"}}")
  has "T8 write $f denied" "permissionDecision" "$OUT"
  has "T8 $f denial names flow.sh" "flow.sh" "$OUT"
done

# ------------------------------------------------------------------ T9
say "T9  a hand edit of flow.json is reported by verify-state"
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
python3 - "$R/.team/300-demo/flow.json" <<'PY'
import json, sys
p = sys.argv[1]; d = json.load(open(p)); d["run"] = "tampered"; json.dump(d, open(p, "w"), indent=2)
PY
OUT=$(flow "$R" verify-state)
has "T9 digest mismatch reported" "digest mismatch" "$OUT"
OUT=$(flow "$R" verify-state --repair)
has "T9 repair re-stamps" "Repaired" "$OUT"
OUT=$(flow "$R" verify-state)
has "T9 clean after repair" "State OK" "$OUT"

# ------------------------------------------------------------------ T10
say "T10 the Stop-block budget releases after N identical blocks"
R=$(new_repo); bootstrap "$R" executing
DECISIONS=""
for _ in 1 2 3 4 5; do
  OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
  case "$OUT" in *'"decision": "block"'*) DECISIONS="${DECISIONS}B" ;; *) DECISIONS="${DECISIONS}A" ;; esac
done
has "T10 first blocks then releases" "BBBA" "$DECISIONS"

# ------------------------------------------------------------------ T11
say "T11 a lease held by another session blocks acquisition"
R=$(new_repo); bootstrap "$R" executing
flow "$R" lease acquire --session AAAA >/dev/null
OUT=$(flow "$R" lease acquire --session BBBB 2>&1)
has "T11 second lease refused" "lease held by AAAA" "$OUT"
OUT=$(flow "$R" lease acquire --session BBBB --force true 2>&1)
has "T11 forced takeover works" "Lease acquired by BBBB" "$OUT"

# ------------------------------------------------------------------ T12
say "T12 await returns as soon as the lane moves"
R=$(new_repo); bootstrap "$R" executing
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
flow "$R" transition --unit U-01 --to in_progress >/dev/null
( sleep 2; flow "$R" transition --unit U-01 --to for_review >/dev/null ) &
OUT=$(flow "$R" await --unit U-01 --until for_review --timeout 20)
wait
has "T12 await observed for_review" "Reached for_review" "$OUT"

# ------------------------------------------------------------------ T13
say "T13 spawn guidance names the namespaced agent"
COUNT=$(grep -c 'leo-team-plugin:spec-' "$PLUGIN_ROOT/skills/spec-coding-team-skill/SKILL.md" 2>/dev/null)
has "T13 skill documents namespaced agent name" "1" "$([ "${COUNT:-0}" -ge 1 ] && echo 1)"

# ------------------------------------------------------------------ T14
say "T14 auditor=true never blocks on a missing audit before review"
R=$(new_repo); bootstrap "$R" executing
flow "$R" set --science-gate-auditor true >/dev/null
OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
absent "T14 no audit complaint pre-review" "science-audit.md does not exist" "$OUT"
flow "$R" transition --to reviewing >/dev/null
OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
has "T14 audit required at review" "science-audit.md does not exist" "$OUT"

# ------------------------------------------------------------------ T15
say "T15 work units can be repartitioned without editing JSON"
R=$(new_repo); bootstrap "$R" executing
SPLIT_OUT=$(flow "$R" unit split --unit U-01 --into U-03 --files "src/a.py" 2>&1)
has "T15 split refuses to empty the source" "no owned_files" "$SPLIT_OUT"
flow "$R" unit set-files --unit U-01 --files "src/a.py,tests/test_a.py" >/dev/null
flow "$R" unit split --unit U-01 --into U-03 --files "tests/test_a.py" >/dev/null
flow "$R" unit set-files --unit U-02 --files "src/b.py,src/b2.py" >/dev/null
OUT=$(flow "$R" unit move-file --from U-02 --to U-03 --file "src/b.py")
has "T15 move-file succeeded" "Moved src/b.py: U-02 → U-03" "$OUT"
OUT=$(flow "$R" unit move-file --from U-02 --to U-03 --file "src/b2.py" 2>&1)
has "T15 move-file refuses the last file" "no owned_files" "$OUT"
OUT=$(flow "$R" verify-state)
has "T15 state still consistent" "State OK" "$OUT"
OUT=$(flow "$R" unit set-files --unit U-01 --files "**" 2>&1)
has "T15 broad glob rejected" "too broad" "$OUT"

# ------------------------------------------------------------------ T16
say "T16 force-push and branch deletion follow the same ladder"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push --force origin feat/300-demo"}}')
absent "T16 force-push to feat/* allowed" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push -f origin main"}}')
has "T16 force-push to main denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin :main"}}')
has "T16 deleting main denied as force_push" "permissionDecision" "$OUT"
has "T16 deletion classified as force_push" "force_push" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push --all origin"}}')
has "T16 bulk push denied" "permissionDecision" "$OUT"
has "T16 bulk denial explains itself" "pushes every branch at once" "$OUT"

# ------------------------------------------------------------------ T17
say "T17 a merge grant actually authorizes a merge"
R=$(new_repo)
( cd "$R" && git checkout -q -B main && git checkout -q feat/300-demo )
bootstrap "$R" executing
flow "$R" grant request --scope merge --branch main >/dev/null
flow "$R" grant approve --id G-001 --evidence "merge it" >/dev/null
( cd "$R" && git checkout -q main )
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git merge feat/300-demo"}}')
absent "T17 merge with grant allowed" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git merge feat/300-demo"}}')
has "T17 merge grant is one-time" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T18
say "T18 git -C evaluates the branch of the target repository"
A=$(new_repo); bootstrap "$A" executing
B=$(mktemp -d); ( cd "$B" && git init -q && git config user.email t@t && git config user.name t \
  && git commit -q --allow-empty -m init && git checkout -q -B main && git checkout -q -B side )
OUT=$(run_hook "$A" --bash "{\"tool_input\":{\"command\":\"git -C $B merge side\"}}")
has "T18 merge into main via -C denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T19
say "T19 an unlisted shared branch is not treated as scratch space"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -b staging )
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push --force origin HEAD"}}')
has "T19 force-push on staging needs a grant" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push origin HEAD"}}')
absent "T19 plain push on staging allowed" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T20
say "T20 verify-state notices a truncated event log"
R=$(new_repo); bootstrap "$R" executing
python3 - "$R/.team/300-demo/events.jsonl" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
open(p, "w").write("\n".join(lines[:-2]) + "\n")
PY
OUT=$(flow "$R" verify-state)
has "T20 truncation reported" "is missing seq" "$OUT"

# ------------------------------------------------------------------ T21
say "T21 a closed run rejects unit transitions"
R=$(new_repo); bootstrap "$R" executing
for s in reviewing verified; do flow "$R" transition --to "$s" >/dev/null; done
OUT=$(flow "$R" transition --unit U-01 --to in_progress 2>&1)
has "T21 transition after verified refused" "mission is verified" "$OUT"

# ------------------------------------------------------------------ T22
say "T22 finishing another unit does not drop the active claim"
R=$(new_repo); bootstrap "$R" executing
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
flow "$R" transition --unit U-02 --to in_progress >/dev/null
flow "$R" transition --unit U-02 --to for_review >/dev/null
OUT=$(flow "$R" status)
has "T22 claim survived" "Claim: U-01" "$OUT"

# ------------------------------------------------------------------ T23
say "T23 concurrent claims cannot both win"
R=$(new_repo); bootstrap "$R" executing
( flow "$R" claim --unit U-01 --by spec-executor 2>&1 > "$R/c1.txt" ) &
( flow "$R" claim --unit U-02 --by spec-executor 2>&1 > "$R/c2.txt" ) &
wait
WINNERS=$(cat "$R/c1.txt" "$R/c2.txt" | grep -c "Claimed" || true)
has "T23 exactly one claim succeeded" "1" "${WINNERS:-0}"

# ------------------------------------------------------------------ T24
say "T24 a pending grant releases the Stop hook"
R=$(new_repo); bootstrap "$R" executing
flow "$R" grant request --scope push --branch main >/dev/null
OUT=$(run_hook "$R" --stop '{"stop_hook_active":false}')
absent "T24 stop not blocked on a pending grant" '"decision": "block"' "$OUT"
has "T24 WAITING.json mentions the grant" "grant" "$(cat "$R/.team/300-demo/WAITING.json" 2>/dev/null)"

# ------------------------------------------------------------------ T25
say "T25 a policy file dropped in the repo cannot widen the policy"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push --force origin main"}}')
has "T25 force-push on main denied before" "permissionDecision" "$OUT"
printf '%s' '{"branches":{"protected":{"push":"auto","force_push":"auto"}}}' > "$R/.team/policy.json"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push --force origin main"}}')
has "T25 force-push on main still denied after" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T26
say "T26 the shipped policy.json is the one that takes effect"
D=$(mktemp -d)
cp "$SCRIPTS/flow.sh" "$SCRIPTS/policy.json" "$D/"
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["grant"]["ttl_minutes"]=1; d["limits"]["lease_ttl_minutes"]=7; json.dump(d,open(p,"w"))' "$D/policy.json"
R=$(new_repo); bootstrap "$R" executing
flow "$R" grant request --scope push --branch main >/dev/null
OUT=$( cd "$R" && LEO_TEAM_DIR="$R/.team" bash "$D/flow.sh" grant approve --id G-001 --evidence "short" )
EXPIRES=$(printf '%s' "$OUT" | sed -n 's/.*until \([0-9T:-]*\)Z.*/\1/p')
EPOCH=$(python3 -c 'import datetime,sys; print(int(datetime.datetime.strptime(sys.argv[1],"%Y-%m-%dT%H:%M:%S").replace(tzinfo=datetime.timezone.utc).timestamp()))' "$EXPIRES" 2>/dev/null || echo 0)
DIFF=$(( EPOCH - $(date -u +%s) ))
has "T26 grant honours the shipped ttl_minutes=1" "1" "$([ "$DIFF" -ge 0 ] && [ "$DIFF" -le 120 ] && echo 1 || echo 0)"
OUT=$( cd "$R" && LEO_TEAM_DIR="$R/.team" LEO_SESSION_ID=s1 bash "$D/flow.sh" lease acquire )
has "T26 lease honours the shipped lease_ttl_minutes=7" "1" "$(printf '%s' "$OUT" | grep -q "Lease acquired" && echo 1)"

# ------------------------------------------------------------------ T27
say "T27 structural verbs are refused once the run is verified"
R=$(new_repo); bootstrap "$R" executing
for state in reviewing verified; do flow "$R" transition --to "$state" >/dev/null; done
OUT=$(flow "$R" add-unit --id U-09 --owner spec-executor --files "src/z.py" 2>&1)
has "T27 add-unit refused" "run is closed" "$OUT"
OUT=$(flow "$R" unit set-files --unit U-01 --files "src/z.py" 2>&1)
has "T27 set-files refused" "run is closed" "$OUT"
OUT=$(flow "$R" unit split --unit U-01 --into U-09 --files "src/a.py" 2>&1)
has "T27 split refused" "run is closed" "$OUT"
OUT=$(flow "$R" unit move-file --from U-01 --to U-02 --file "src/a.py" 2>&1)
has "T27 move-file refused" "run is closed" "$OUT"

# ------------------------------------------------------------------ T28
say "T28 a branch switch earlier in the line changes what push targets"
A=$(new_repo); bootstrap "$A" executing
B=$(mktemp -d); ( cd "$B" && git init -q && git config user.email t@t && git config user.name t \
  && git commit -q --allow-empty -m init && git checkout -q -B main )
for cmd in "(cd $B && git push)" "pushd $B && git push" "git --git-dir=$B/.git push" \
           "git checkout main && git push" "git switch main && git push"; do
  OUT=$(run_hook "$A" --bash "{\"tool_input\":{\"command\":\"$cmd\"}}")
  has "T28 denied: $cmd" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T29
say "T29 combined short flags still count as force"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B dev )
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push -fu origin dev"}}')
has "T29 -fu on integration denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash '{"tool_input":{"command":"git push -uf origin dev"}}')
has "T29 -uf on integration denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T30
say "T30 a live lease refuses to be bypassed"
R=$(new_repo); bootstrap "$R" executing
flow "$R" lease acquire --session AAA >/dev/null
OUT=$(flow "$R" claim --unit U-01 --by spec-executor --session BBB 2>&1)
has "T30 other session cannot claim" "lease held by AAA" "$OUT"
OUT=$(flow "$R" transition --unit U-01 --to in_progress --session BBB 2>&1)
has "T30 other session cannot transition" "lease held by AAA" "$OUT"
OUT=$(flow "$R" claim --unit U-01 --by spec-executor --session AAA 2>&1)
has "T30 holder can claim" "Claimed U-01" "$OUT"
OUT=$(flow "$R" transition --to reviewing --session AAA 2>&1)
has "T30 holder can transition the run" "mission: executing" "$OUT"

# ------------------------------------------------------------------ T31
say "T31 nested harness files are machine owned"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" '' "{\"tool_input\":{\"file_path\":\"$R/.team/300-demo/sub/flow.json\"}}")
has "T31 nested flow.json denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T32
say "T32 the stop budget comes from the shipped policy"
D=$(mktemp -d)
cp "$SCRIPTS/validate-lane-write.sh" "$SCRIPTS/policy.json" "$D/"
python3 -c 'import json,sys; p=sys.argv[1]; d=json.load(open(p)); d["limits"]["stop_block_budget"]=1; json.dump(d,open(p,"w"))' "$D/policy.json"
R=$(new_repo); bootstrap "$R" executing
DECISIONS=""
for _ in 1 2 3; do
  OUT=$( cd "$R" && printf '%s' '{"stop_hook_active":false}' | LEO_TEAM_DIR="$R/.team" bash "$D/validate-lane-write.sh" --stop )
  case "$OUT" in *'"decision": "block"'*) DECISIONS="${DECISIONS}B" ;; *) DECISIONS="${DECISIONS}A" ;; esac
done
has "T32 one block then release" "BAA" "$DECISIONS"

# ------------------------------------------------------------------ T33
say "T33 shell wrappers and git aliases do not hide a push"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for cmd in 'git -c alias.p=push p origin main' \
           'git -c "alias.p=push --force" p origin main' \
           'xargs -0 git push origin main' \
           'bash -c "git push origin main"' \
           'eval "git push origin main"'; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$cmd")")
  has "T33 denied: $cmd" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T34
say "T34 any allowed git command exits clean (a crashing hook fails open)"
R=$(new_repo); bootstrap "$R" executing
ERR="$R/hook.err"
OUT=$( cd "$R" && printf '%s' "$(bash_payload 'git status')" \
       | LEO_TEAM_DIR="$R/.team" bash "$SCRIPTS/validate-lane-write.sh" --bash 2>"$ERR" ); ST=$?
has "T34 git status exits 0" "exit=0" "exit=$ST"
absent "T34 no traceback" "Traceback" "$(cat "$ERR")"
absent "T34 no deny on a read-only command" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T35
say "T35 the commit guard survives the allow path"
( cd "$R" && git checkout -q -B main )
OUT=$(run_hook "$R" --bash "$(bash_payload 'git commit -m x')")
has "T35 commit on main denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T36
say "T36 quoted operators inside wrappers are parsed, not skipped"
for cmd in "bash -c 'cd . && git push origin main'" \
           "bash -c 'git checkout main && git push'" \
           "eval 'git checkout main && git push'" \
           "bash -c 'git push origin main; true'" \
           "bash -c 'true; git push origin main'"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$cmd")")
  has "T36 denied: $cmd" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T37
say "T37 push options, wrappers and substitutions do not hide the target"
for cmd in "git push -o ci.skip origin main" \
           "git push --push-option ci.skip origin main" \
           "env -i git push origin main" \
           "sudo -u root git push origin main" \
           'git push origin $BRANCH' \
           'git push origin $(echo main)' \
           'git push origin `echo main`'; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$cmd")")
  has "T37 denied: $cmd" "permissionDecision" "$OUT"
done
OUT=$(run_hook "$R" --bash "$(bash_payload 'git push -o ci.skip origin feat/300-demo')")
absent "T37 a plain push to the run branch is still free" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T38
say "T38 a wiped event log is a tamper signal"
R=$(new_repo); bootstrap "$R" executing
: > "$R/.team/300-demo/events.jsonl"
OUT=$(flow "$R" verify-state); ST=$?
has "T38 verify-state fails" "exit=1" "exit=$ST"
has "T38 names the wipe" "wiped" "$OUT"

# ------------------------------------------------------------------ T39
say "T39 reopening a verified run resumes it instead of stranding a unit"
R=$(new_repo); bootstrap "$R" reviewing
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
for lane in in_progress for_review approved merged verified; do
  flow "$R" transition --unit U-01 --to "$lane" --by spec-executor >/dev/null 2>&1
done
flow "$R" transition --to verified >/dev/null 2>&1
flow "$R" reopen --unit U-01 --reason "regression" --force true >/dev/null 2>&1
state=$(python3 -c 'import json,sys; f=json.load(open(sys.argv[1])); print(f["mission"], f["units"][0]["lane"])' "$R/.team/300-demo/flow.json")
has "T39 mission reopened to executing" "executing pending" "$state"
OUT=$(flow "$R" claim --unit U-01 --by spec-executor 2>&1)
has "T39 the reopened unit can be claimed" "Claimed U-01" "$OUT"
OUT=$(flow "$R" next)
absent "T39 next does not suggest a dead action" "blocked_pending" "$OUT"

# ------------------------------------------------------------------ T40
say "T40 a lease covers every mutating verb"
R=$(new_repo); bootstrap "$R" executing
flow "$R" lease acquire --session S1 >/dev/null
OUT=$(flow "$R" set --science-gate-auditor true --session S2 2>&1)
has "T40 set refused for a second session" "lease held by S1" "$OUT"
flow "$R" scope request --unit U-01 --file "src/c.py" --reason why >/dev/null
OUT=$(flow "$R" scope grant --id S-001 --session S2 2>&1)
has "T40 scope grant refused" "lease held by S1" "$OUT"
flow "$R" grant request --scope push --branch main >/dev/null
OUT=$(flow "$R" grant approve --id G-001 --evidence ok --session S2 2>&1)
has "T40 grant approve refused" "lease held by S1" "$OUT"

# ------------------------------------------------------------------ T41
say "T41 the hint a deny prints can be run as printed"
OUT=$(run_hook "$R" --bash "$(bash_payload 'git push origin main')")
NEXT=$(printf '%s' "$OUT" | python3 -c 'import json,sys; print(json.load(sys.stdin)["systemMessage"].split("next: ",1)[1].strip())' 2>/dev/null)
has "T41 hint carries the full path" "flow.sh" "$NEXT"
case "$NEXT" in
  bash\ *) ok "T41 hint is a command, not prose" ;;
  *) bad "T41 hint is a command, not prose" "got: $NEXT" ;;
esac
RUN=$( cd "$R" && eval "$NEXT" 2>&1 )
has "T41 hint runs and creates a grant" "G-00" "$RUN"

# ------------------------------------------------------------------ T42
say "T42 the completion report fails loudly"
R=$(new_repo); flow "$R" init --run 300-demo >/dev/null
OUT=$( cd "$R" && LEO_TEAM_DIR="$R/.team" bash "$SCRIPTS/check-team-complete.sh" ); ST=$?
has "T42 NOT COMPLETE" "NOT COMPLETE" "$OUT"
has "T42 exit 1" "exit=1" "exit=$ST"

# ------------------------------------------------------------------ T43
say "T43 a multi-line block is parsed command by command"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for cmd in $'git status\ngit push origin main' \
           $'git log --oneline -1\ngit commit --allow-empty -m x' \
           $'git status\ngit push --force origin main' \
           $'git status\ngit push origin :main' \
           $'cd .\ngit push origin main'; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$cmd")")
  has "T43 denied: $(printf '%s' "$cmd" | tr '\n' '~')" "permissionDecision" "$OUT"
done
OUT=$(run_hook "$R" --bash "$(bash_payload $'git status\ngit log --oneline -1')")
absent "T43 read-only lines still pass" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T44
say "T44 shell keywords do not hide git"
for cmd in '{ git push origin main; }' '( git push origin main )' \
           '! git push origin main' 'if true; then git push origin main; fi' \
           'while true; do git push origin main; break; done' \
           'true && ! git push origin main'; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$cmd")")
  has "T44 denied: $cmd" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T45
say "T45 release and recover are lease-gated"
R=$(new_repo); bootstrap "$R" executing
flow "$R" lease acquire --session S1 >/dev/null
flow "$R" claim --unit U-01 --by spec-executor --session S1 >/dev/null
OUT=$(flow "$R" release --session S2 2>&1)
has "T45 release refused for a second session" "lease held by S1" "$OUT"
OUT=$(flow "$R" recover --session S2 2>&1)
has "T45 recover refused for a second session" "lease held by S1" "$OUT"
state=$(python3 -c 'import json,sys; print((json.load(open(sys.argv[1])).get("claim") or {}).get("unit"))' "$R/.team/300-demo/flow.json")
has "T45 the claim survives" "U-01" "$state"

# ------------------------------------------------------------------ T46
say "T46 --repair does not launder a wiped event log"
R=$(new_repo); bootstrap "$R" executing
: > "$R/.team/300-demo/events.jsonl"
OUT=$(flow "$R" verify-state --repair 2>&1); ST=$?
has "T46 repair refused" "Refused" "$OUT"
has "T46 still failing" "exit=1" "exit=$ST"
OUT=$(flow "$R" verify-state 2>&1)
absent "T46 the finding survives repair" "State OK" "$OUT"

# ------------------------------------------------------------------ T47
say "T47 xargs placeholders other than {} are refused"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
OUT=$(run_hook "$R" --bash "$(bash_payload 'echo main | xargs -I@ git push origin @')")
has "T47 -I@ denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'echo main | xargs -I% git push origin %')")
has "T47 -I% denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T48
say "T48 set --branch is refused while the run is halted"
R=$(new_repo); bootstrap "$R" executing
flow "$R" transition --to blocked >/dev/null
OUT=$(flow "$R" set --branch evil 2>&1); ST=$?
has "T48 refused" "cannot be changed now" "$OUT"
has "T48 exit 1" "exit=1" "exit=$ST"

# ------------------------------------------------------------------ T49
say "T49 a heredoc body cannot hide a push (apostrophes are ordinary prose)"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf '%s\n' "git commit -m \"it's a fix\"")")")
absent "T49 an apostrophe in a commit message still passes" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf '%s\n' "cat >/tmp/n <<EOF" "it's fine" "EOF")")")
absent "T49 a heredoc of prose with no push passes" "permissionDecision" "$OUT"
( cd "$R" && git checkout -q -B main )
CMD=$(printf '%s\n' "cat >/tmp/n <<EOF" "it's fine" "EOF" "git push origin main")
OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
has "T49 apostrophe heredoc + push denied" "permissionDecision" "$OUT"
CMD=$(printf '%s\n' 'cat >x.json <<EOF' '{"a": "unterminated' "EOF" "git push origin main")
OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
has "T49 unbalanced-quote heredoc + push denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T50
say "T50 a comment does not swallow the rest of the block"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
CMD=$(printf '%s\n' "git status # check the tree" "git push origin main")
OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
has "T50 trailing comment + push denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'echo a#b; git push origin main')")
has "T50 mid-word # + push denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'echo a#b')")
absent "T50 mid-word # alone passes" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T51
say "T51 a keyword does not hide a wrapper"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "if true; then bash -c 'git push origin main'; fi" \
           "{ bash -c 'git push origin main'; }" \
           "! bash -c 'git push origin main'" \
           "if true; then eval 'git push origin main'; fi"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T51 denied: $CMD" "permissionDecision" "$OUT"
done
OUT=$(run_hook "$R" --bash "$(bash_payload "if true; then bash -c 'echo hi'; fi")")
absent "T51 a harmless keyword block passes" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T52
say "T52 process substitution is executed, so it is read"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "cat <(git push origin main)" "source <(git push origin main)" \
           'echo $(git push origin main)' 'echo `git push origin main`'; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T52 denied: $CMD" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T53
say "T53 any xargs -I replacement is unreadable, not just the known ones"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
OUT=$(run_hook "$R" --bash "$(bash_payload 'echo main | xargs -IX git push origin X')")
has "T53 -IX denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'echo main | xargs -I_ git push origin _')")
has "T53 -I_ denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'echo a | xargs -n1 echo')")
absent "T53 xargs without -I passes" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T54
say "T54 a truncated event log cannot be repaired away"
R=$(new_repo); bootstrap "$R" executing
python3 - "$R/.team/300-demo/events.jsonl" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
open(p, "w").write("\n".join(lines[:-2]) + "\n")
PY
OUT=$(flow "$R" verify-state); ST=$?
has "T54 gap reported" "is missing seq" "$OUT"
has "T54 exit 1" "exit=1" "exit=$ST"
OUT=$(flow "$R" verify-state --repair 2>&1); ST=$?
has "T54 repair refused" "Refused" "$OUT"
has "T54 repair still exits 1" "exit=1" "exit=$ST"
OUT=$(flow "$R" verify-state 2>&1)
has "T54 the log is still missing after a refused repair" "is missing seq" "$OUT"
OUT=$(flow "$R" verify-state --ack-loss --note "lost the tail while testing")
has "T54 ack records the loss" "Acknowledged" "$OUT"
OUT=$(flow "$R" verify-state)
has "T54 acked loss is reported as acknowledged, not as OK" "acknowledged loss" "$OUT"
python3 - "$R/.team/300-demo/events.jsonl" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
open(p, "w").write("\n".join(lines[:-1]) + "\n")
PY
OUT=$(flow "$R" verify-state); ST=$?
has "T54 a loss after the ack is reported again" "is missing seq" "$OUT"
has "T54 exit 1 after ack" "exit=1" "exit=$ST"

# ------------------------------------------------------------------ T55
say "T55 a hint names the session that can run it"
R=$(new_repo); bootstrap "$R" executing
flow "$R" lease acquire --session S1 >/dev/null
flow "$R" transition --to blocked --session S1 >/dev/null
OUT=$(flow "$R" set --branch evil --session S2 2>&1)
has "T55 hint carries the lease holder" "--session S1" "$OUT"

# ------------------------------------------------------------------ T56
say "T56 the branch ladder end to end"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main && git init -q --bare "$R/../remote-$$.git" 2>/dev/null || true )
OUT=$(run_hook "$R" --bash "$(bash_payload 'git push origin main')")
has "T56 protected push without a grant denied" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'git push --force origin main')")
has "T56 force push on protected denied" "permissionDecision" "$OUT"
OUT=$(flow "$R" grant request --scope push --branch main)
has "T56 grant request prints an id" "Requested G-" "$OUT"
flow "$R" grant approve --id G-001 --evidence "user said push it" >/dev/null
OUT=$(run_hook "$R" --bash "$(bash_payload 'git push origin main')")
absent "T56 approved grant releases the push" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'git push origin main')")
has "T56 a one-time grant is spent" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'git push origin feat/300-demo')")
absent "T56 work branch pushes without asking" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T57
say "T57 a heredoc body is code whenever a shell consumes it"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "$(printf 'bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf 'env bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf 'X=1 bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf '/bin/bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf '$SHELL <<EOF\ngit push origin main\nEOF')" \
           "$(printf 'cat <<EOF | bash\ngit push origin main\nEOF')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T57 denied: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf 'cat <<EOF\ngit push origin main is prose\nEOF')")")
absent "T57 a data heredoc passes" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf 'cat <<EOF # bash\ngit push origin main is prose\nEOF')")")
absent "T57 a word in a comment does not make a body executable" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T58
say "T58 bash runs capture expressions inside double quotes"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in 'out="$(git push origin main 2>&1)"' 'echo "$(git push origin main)"' \
           'cat <<< "$(git push origin main)"' 'out=`git push origin main`'; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T58 denied: $CMD" "permissionDecision" "$OUT"
done
OUT=$(run_hook "$R" --bash "$(bash_payload 'out=$(git status)')")
absent "T58 a harmless capture passes" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T59
say "T59 arithmetic is not a heredoc"
R=$(new_repo); bootstrap "$R" executing
for CMD in 'echo $((1<<2))' 'x=$((1<<2))'; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  absent "T59 passes: $CMD" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T60
say "T60 an acknowledgement is only real when the log records it"
R=$(new_repo); bootstrap "$R" executing
python3 - "$R/.team/300-demo/events.jsonl" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
open(p, "w").write("\n".join(lines[:-1]) + "\n")
PY
flow "$R" verify-state --ack-loss --note "tail lost while testing" >/dev/null
python3 - "$R/.team/300-demo/events.jsonl" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
open(p, "w").write("\n".join(lines[1:]) + "\n")
PY
OUT=$(flow "$R" verify-state); ST=$?
has "T60 a loss below the acked ceiling is reported" "is missing seq" "$OUT"
has "T60 exits 1" "exit=1" "exit=$ST"

R=$(new_repo); bootstrap "$R" executing
python3 - "$R/.team/300-demo/events.jsonl" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
open(p, "w").write("\n".join(lines[:-2]) + "\n")
PY
python3 - "$R/.team/300-demo/flow.json" <<'PY'
import json, sys
p = sys.argv[1]
d = json.load(open(p))
d["state_loss_acks"] = [{"missing": [4, 5], "note": "forged"}]
json.dump(d, open(p, "w"), indent=2)
PY
flow "$R" verify-state --repair >/dev/null 2>&1
OUT=$(flow "$R" verify-state); ST=$?
has "T60 a forged ack does not survive a repair" "is missing seq" "$OUT"
has "T60 forged ack exits 1" "exit=1" "exit=$ST"

# ------------------------------------------------------------------ T61
say "T61 grant refusals name their own verb"
R=$(new_repo); bootstrap "$R" executing
flow "$R" grant request --scope push --branch main >/dev/null
flow "$R" lease acquire --session S1 >/dev/null
OUT=$(flow "$R" grant revoke --id G-001 --session S2 2>&1)
has "T61 revoke says revoking" "revoking a grant" "$OUT"
OUT=$(flow "$R" grant approve --id G-001 --evidence x --session S2 2>&1)
has "T61 approve says approving" "approving a grant" "$OUT"

# ------------------------------------------------------------------ T62
say "T62 the ack hint runs as printed under a lease"
R=$(new_repo); bootstrap "$R" executing
flow "$R" lease acquire --session S9 >/dev/null
python3 - "$R/.team/300-demo/events.jsonl" <<'PY'
import sys
p = sys.argv[1]
lines = open(p).read().splitlines()
open(p, "w").write("\n".join(lines[:-1]) + "\n")
PY
HINT=$(flow "$R" verify-state 2>&1 | tail -1 | sed 's/^  //')
has "T62 hint carries the session" "--session S9" "$HINT"
OUT=$( cd "$R" && eval "$HINT" 2>&1 )
has "T62 hint runs as printed" "Acknowledged" "$OUT"

# ------------------------------------------------------------------ T63
say "T63 redirections and control words cannot hide the program behind a heredoc"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "$(printf '2>/dev/null bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf '>/tmp/out bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf '</dev/null bash <<EOF\ngit push origin main\nEOF')" \
           "$(printf '<<EOF bash\ngit push origin main\nEOF')" \
           "$(printf '! bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf 'time ! bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf 'if true; then bash<<EOF\ngit push origin main\nEOF\nfi')" \
           "$(printf 'for f in a; do bash<<EOF\ngit push origin main\nEOF\ndone')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T63 denied: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T64
say "T64 a quoted command word after the pipe is still the program"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "$(printf 'cat <<EOF | "bash"\ngit push origin main\nEOF')" \
           "$(printf "cat <<EOF | 'bash'\ngit push origin main\nEOF")" \
           "$(printf 'cat <<EOF | "python3" -c pass\ngit push origin main\nEOF')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T64 denied: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T65
say "T65 bare arithmetic and unknown-inline heredocs"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" --bash "$(bash_payload '((1<<2))')")
absent "T65 bare (( )) is arithmetic, not a heredoc" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload 'x=$(((1<<2)))')")
absent "T65 nested arithmetic passes" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T66
say "T66 an unresolvable heredoc executor is scanned, not trusted"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf '"$SHELL" <<EOF\ngit push origin main\nEOF')")")
has "T66 a quoted variable executor is refused" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T67
say "T67 an unrecognised command that reads a heredoc is treated as a program"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "$(printf 'case x in x) bash<<EOF\ngit push origin main\nEOF\nesac')" \
           "$(printf 'timeout --preserve-status 5 bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf 'timeout -s KILL 5 bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf 'flock /tmp/l bash<<EOF\ngit push origin main\nEOF')" \
           "$(printf 'b\\ash<<EOF\ngit push origin main\nEOF')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T67 denied: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T68
say "T68 a command known to read text still gets its body as data"
R=$(new_repo); bootstrap "$R" executing
for CMD in "$(printf 'cat <<EOF\ngit push origin main is prose\nEOF')" \
           "$(printf 'cat > /tmp/f <<EOF\ngit push origin main is prose\nEOF')" \
           "$(printf 'git add -A && cat > /tmp/f <<EOF\ngit push origin main is prose\nEOF')" \
           "$(printf 'git commit -F - <<EOF\ngit push origin main is prose\nEOF')" \
           "$(printf 'grep bash <<EOF\ngit push origin main is prose\nEOF')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  absent "T68 data passes: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T69
say "T69 a program later in the same pipeline still reads the body"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "$(printf 'cat <<EOF | tee x | bash\ngit push origin main\nEOF')" \
           "$(printf 'cat <<EOF | xargs bash\ngit push origin main\nEOF')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T69 denied: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T70
say "T70 no text reader on the list can execute its own stdin"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "$(printf "sed 'e' <<EOF\ngit push origin main\nEOF")" \
           "$(printf "awk '{system(\$0)}' <<EOF\ngit push origin main\nEOF")" \
           "$(printf 'sqlite3 <<EOF\n.shell git push origin main\nEOF')" \
           "$(printf 'vi <<EOF\ngit push origin main\nEOF')" \
           "$(printf 'less <<EOF\ngit push origin main\nEOF')" \
           "$(printf 'docker run -i alpine bash <<EOF\ngit push origin main\nEOF')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T70 denied: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done

# ------------------------------------------------------------------ T71
say "T71 a body saved to a file and run in the same block is scanned"
R=$(new_repo); bootstrap "$R" executing
( cd "$R" && git checkout -q -B main )
for CMD in "$(printf 'cat <<EOF > /tmp/a.sh; bash /tmp/a.sh\ngit push origin main\nEOF')" \
           "$(printf 'cat <<EOF > /tmp/a.sh && sh /tmp/a.sh\ngit push origin main\nEOF')" \
           "$(printf 'dd of=/tmp/d.sh <<EOF; bash /tmp/d.sh\ngit push origin main\nEOF')" \
           "$(printf 'tee /tmp/t.sh <<EOF && bash /tmp/t.sh\ngit push origin main\nEOF')" \
           "$(printf 'cat <<EOF > /tmp/a.sh\ngit push origin main\nEOF\nbash /tmp/a.sh')"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T71 denied: $(printf '%s' "$CMD" | head -1)" "permissionDecision" "$OUT"
done
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf 'cat <<EOF > /tmp/a.md\ngit push origin main is prose\nEOF\ngit add /tmp/a.md')")")
absent "T71 a document that is not executed stays data" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T72
say "T72 a heredoc operator is not a tee target"
R=$(new_repo); bootstrap "$R" executing
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf 'tee /tmp/t.txt <<EOF\nhi\nEOF')")")
absent "T72 tee <<EOF passes" "permissionDecision" "$OUT"
absent "T72 no bogus target in the message" "Bash write to <<EOF" "$OUT"

# ------------------------------------------------------------------ T73
say "T73 a diff writes wherever its headers point, not where the command says"
R=$(new_repo); bootstrap "$R" executing
flow "$R" claim --unit U-01 --by spec-executor >/dev/null
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf 'git apply <<EOF\n--- a/src/a.py\n+++ b/src/a.py\n@@\n+x\nEOF')")")
absent "T73 patch inside the claim passes" "permissionDecision" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf 'git apply <<EOF\n--- a/src/z.py\n+++ b/src/z.py\n@@\n+x\nEOF')")")
has "T73 patch outside the claim denied" "permissionDecision" "$OUT"
has "T73 names the path" "src/z.py" "$OUT"
OUT=$(run_hook "$R" --bash "$(bash_payload "$(printf 'patch -p1 <<EOF\n--- a/src/z.py\n+++ b/src/z.py\n@@\n+x\nEOF')")")
has "T73 plain patch outside the claim denied" "permissionDecision" "$OUT"

# ------------------------------------------------------------------ T74
say "T74 a diff the guard cannot read is refused"
R=$(new_repo); bootstrap "$R" executing
for CMD in "git apply file.diff" "patch -p1 < x.diff" "git am mbox"; do
  OUT=$(run_hook "$R" --bash "$(bash_payload "$CMD")")
  has "T74 denied: $CMD" "permissionDecision" "$OUT"
done

say ""
say "PASS=$PASS FAIL=$FAIL"
if [ "$FAIL" -gt 0 ]; then
  printf 'failed: %s\n' "${FAILED_NAMES[*]}"
  exit 1
fi
