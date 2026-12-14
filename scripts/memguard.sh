#!/bin/sh
# Run a command; kill its process tree if any process exceeds LIMIT_MB or it passes T seconds,
# and always say why on a line a log file can carry.
# Usage: memguard.sh <limit_mb> <timeout_s> <command...>
#        [--abort-on-timeout[=GRACE_S]] may appear before or after <timeout_s>
# Env:   MEMGUARD_RECEIPT=<path>   also append the final line to <path> (use it when you redirect
#                                 the child's stdout: the child's log then explains its own death).
#        MEMGUARD_QUIET=1          keep the receipt off stderr (it is still written to the file).
#        MEMGUARD_RECEIPTS=<path>  where the one-line JSON run record goes (default below).
#
# Two records, two questions. The text line is the guard's *explanation*: what it measured, why it
# killed, what to type next. The JSON line is the run's *record* -- peak, seconds, cap, exit, sha,
# command -- appended to <runs>/receipts.jsonl so the visibility lake can fold a suite run that
# never went through `observe run` (`scripts/tests_cmd.py` folds its own; `observe ingest` the
# rest). ON by default: an env-gated record nobody sets had 0 files (measured 14 Dec).
# A receipt is evidence that something ran, never evidence of *what* passed: it carries no per-test
# rows, so `make verdict` cannot read it as an executed owner test.
#
# Why the receipt exists: three separate lanes saw exit 137 or 124 with an empty log and had to
# guess whether the memory cap, the timeout, the shell or their own mangled command killed them.
# A guard that kills silently is a guard that teaches people to distrust exit codes.
#
# Exit codes: the child's own; 124 timeout; 137 memory cap; 2 bad usage.
# --abort-on-timeout[=GRACE_S] (default grace 5s): on timeout, SIGABRT the child's process group so
# e.g. faulthandler dumps stacks, wait GRACE_S, then SIGKILL the tree; exit stays 124.
# Kills by PID (the command and its descendants), never by process group: a group kill can land
# on a caller that shares the group (reported 30 Nov: exit 137, empty log, dead shell).
# --abort-on-timeout is the one exception: it starts the child as its own group leader (set -m)
# and verifies pgid == child PID (and != memguard's own pgid) before signalling that group, so
# no ancestor or sibling can be in it; if the check fails it falls back to per-PID SIGABRT.
# A guard that prints `ok` for a command it never started is the failure this file exists to end
# (blind reviewer, 14 Dec: `memguard.sh 900 600 $CMD` with CMD unset printed "ok: peak 0 MB ...
# command:  " and exited 0).
if [ $# -lt 3 ]; then
  echo "usage: memguard.sh [--abort-on-timeout[=GRACE_S]] <limit_mb> <timeout_s> <command...>" >&2
  exit 2
fi
ABORT=0; GRACE=5
RECEIPT=${MEMGUARD_RECEIPT:-}
say() { # one line, to stderr and to the receipt file; the file is what a redirected log keeps
  [ -n "${MEMGUARD_QUIET:-}" ] || printf '%s\n' "$*" 1>&2
  if [ -n "$RECEIPT" ]; then printf '%s\n' "$*" >> "$RECEIPT" 2>/dev/null || :; fi
}
abort_grace() { # print grace seconds for --abort-on-timeout[=N]; exit 2 (in subshell) if malformed
  case "$1" in
    --abort-on-timeout) echo 5;;
    --abort-on-timeout=*)
      g=${1#--abort-on-timeout=}
      case "$g" in ''|*[!0-9]*) echo "MEMGUARD: bad grace in $1 (want integer seconds)" 1>&2; exit 2;; esac
      echo "$g";;
  esac
}
case "${1:-}" in --abort-on-timeout|--abort-on-timeout=*) GRACE=$(abort_grace "$1") || exit 2; ABORT=1; shift;; esac
LIMIT=$1; T=$2; shift 2
case "${1:-}" in --abort-on-timeout|--abort-on-timeout=*) GRACE=$(abort_grace "$1") || exit 2; ABORT=1; shift;; esac
[ $ABORT = 1 ] && set -m # job control: background child gets its own process group, pgid == its PID
CMD=$(printf '%s ' "$@" | cut -c1-160)

# The JSON run record's destination, defaulted to the same runs dir the observer reads (common.py's
# `run_root`): TDT_VISIBILITY_HOME when set, else this checkout's .cache. MEMGUARD_RECEIPTS moves
# the file (a test must not write the real lake); it is never the switch that turns recording on.
RECEIPTS=${MEMGUARD_RECEIPTS:-}
if [ -z "$RECEIPTS" ]; then
  top=$(git rev-parse --show-toplevel 2>/dev/null) || top=""
  RECEIPTS=${TDT_VISIBILITY_HOME:-${top:-.}/.cache/tdt-visibility/runs}/receipts.jsonl
fi
START_TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
SHA=$(git rev-parse HEAD 2>/dev/null) || SHA=""
BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null) || BRANCH=""
# Dirty at run *start*, the same fact the observer records: a receipt from a dirty tree that called
# itself clean would be a lie the merge question could act on later.
if DIRTY_COUNT=$(git status --porcelain --untracked-files=no 2>/dev/null | wc -l | tr -d ' '); then
  if [ "$DIRTY_COUNT" = "0" ]; then DIRTY=false; else DIRTY=true; fi
else
  DIRTY=null
fi
json_escape() { # a JSON string body out of a shell string: backslash, quote, tab
  printf '%s' "$1" | tr '\t' ' ' | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'
}
record_row() { # one JSON line per run; $1 is the exit code, never a guess at it
  mkdir -p "$(dirname "$RECEIPTS")" 2>/dev/null || return 0
  printf '{"ts":"%s","seconds":%s,"peak_mb":%s,"cap_mb":%s,"timeout_s":%s,"exit":%s,"sha":"%s","branch":"%s","dirty":%s,"cmd":"%s"}\n' \
    "$START_TS" "$(( $(date +%s) - start ))" "$peak" "$LIMIT" "$T" "$1" "$SHA" "$BRANCH" \
    "$DIRTY" "$(json_escape "$CMD")" >> "$RECEIPTS" 2>/dev/null || :
}
"$@" & PID=$!

tree() { # print PID and every descendant, breadth first
  out=$1; todo=$1
  while [ -n "$todo" ]; do
    kids=$(for p in $todo; do pgrep -P $p; done)
    out="$out $kids"; todo=$(echo $kids)
  done
  echo $out
}

kill_tree() { # kill the tree as last measured, then once more for anything it forked meanwhile
  todo=$pids
  for _ in 1 2 3; do
    [ -z "$todo" ] && break
    kill -9 $todo 2>/dev/null
    sleep 0.2
    fresh=""
    for p in $todo; do fresh="$fresh $(tree $p)"; done
    todo=$(echo $fresh)
  done
}

abort_tree() { # SIGABRT (signal 6) the child's own process group only, after verifying it is
  # the child's group (pgid == $PID, child is leader) and not memguard's; else per-PID SIGABRT.
  pgid=$(ps -o pgid= -p $PID 2>/dev/null | tr -d ' ')
  mypgid=$(ps -o pgid= -p $$ 2>/dev/null | tr -d ' ')
  if [ "$pgid" = "$PID" ] && [ "$pgid" != "$mypgid" ]; then
    kill -6 -$pgid 2>/dev/null && return 0
  fi
  for p in $(tree $PID); do kill -6 $p 2>/dev/null; done
}

start=$(date +%s); peak=0
while kill -0 $PID 2>/dev/null; do
  # Largest RSS among the command and its descendants only (macOS `ps -g` does not filter by pgid,
  # so it measured other lanes' processes).
  pids=$(tree $PID)
  rss=$(ps -o rss= -p $(echo $pids | tr ' ' ',') 2>/dev/null | sort -n | tail -1)
  rss=$(( ${rss:-0} / 1024 )); [ $rss -gt $peak ] && peak=$rss
  if [ $rss -gt $LIMIT ]; then
    say "MEMGUARD: KILLED FOR MEMORY after $(( $(date +%s) - start ))s: peak ${rss} MB > cap ${LIMIT} MB; exit 137; command: ${CMD}"
    say "MEMGUARD: the child's log holds whatever it printed before the kill. Fix: raise the cap, or run fewer files in one process (memory grows with collected tests, not with their failures)."
    # What happened, then what to type: a lane that has just been killed is the one reader who needs
    # the cost tool, and it will not think of it (hints.md, section 2). Only for this cap, never a timeout.
    say "MEMGUARD: next: make cost CMD='<the command above>' ARGS='--cap <MB>' says whether a higher cap fits before you launch it again."
    kill_tree; wait $PID 2>/dev/null; record_row 137; exit 137
  fi
  if [ $(( $(date +%s) - start )) -gt $T ]; then
    if [ $ABORT = 1 ]; then
      say "MEMGUARD: KILLED FOR TIMEOUT after ${T}s: SIGABRT to process group $PID, grace ${GRACE}s, then SIGKILL tree (peak ${peak} MB); exit 124; command: ${CMD}"
      abort_tree
      waited=0
      while kill -0 $PID 2>/dev/null && [ $waited -lt $((GRACE * 5)) ]; do sleep 0.2; waited=$((waited + 1)); done
      if kill -0 $PID 2>/dev/null; then pids=$(tree $PID); kill_tree; fi
      # Sweep descendants that ignored SIGABRT and escaped the tree when their leader died:
      # still only the verified child group (a pgid outlives its leader while members remain).
      if [ "$pgid" = "$PID" ] && [ "$pgid" != "$mypgid" ]; then kill -9 -$pgid 2>/dev/null; fi
    else
      say "MEMGUARD: KILLED FOR TIMEOUT after ${T}s (peak ${peak} MB); exit 124; command: ${CMD}"
      say "MEMGUARD: a timeout is not a failing test: run the file alone, or raise T if the whole run is legitimately longer."
      kill_tree
    fi
    wait $PID 2>/dev/null; record_row 124; exit 124
  fi
  sleep 0.5
done
wait $PID; rc=$?
# Not "ok" when the child failed: a log scraper reading `MEMGUARD: ok:` beside exit 137 is the
# same trap as a gate that prints success and exits non-zero (red team, 13 Dec).
if [ "$rc" = "0" ]; then
  say "MEMGUARD: ok: peak ${peak} MB (sampled every 0.5 s) of cap ${LIMIT} MB, $(( $(date +%s) - start ))s, exit 0; command: ${CMD}"
else
  say "MEMGUARD: child failed: peak ${peak} MB (sampled every 0.5 s) of cap ${LIMIT} MB, $(( $(date +%s) - start ))s, exit ${rc}; command: ${CMD}"
fi
record_row "$rc"
exit $rc
