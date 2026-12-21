#!/bin/sh
# Run a command; kill its process tree if any process exceeds LIMIT_MB or it passes T seconds,
# and always say why on a line a log file can carry.
# Usage: memguard.sh <limit_mb> <timeout_s> <command...>
#        [--abort-on-timeout[=GRACE_S]] may appear before or after <timeout_s>
# Env:   MEMGUARD_RECEIPT=<path>   also append the final line to <path> (use it when you redirect
#                                 the child's stdout: the child's log then explains its own death).
#        MEMGUARD_QUIET=1          keep the receipt off stderr (it is still written to the file).
#        MEMGUARD_RECEIPTS=<path>  where the one-line JSON run record goes (default below).
#        MEMGUARD_KIT=<target>    the kit verb this run is (`make quick` -> `quick`), recorded as the
#                                 row's `kit`; null when nothing names one. The Makefile sets it as
#                                 `MEMGUARD_KIT=$@` (KIT_GUARD), so the row names the target make ran.
#                                 Not `TDT_`-prefixed: `Settings` refuses unknown `TDT_` names and
#                                 the child builds it (16 Dec: the old TDT_-prefixed spelling killed collection).
#        MEMGUARD_LANE=<name>     the lane this run belongs to, recorded as the row's `lane`, with
#                                 `lane_source` saying where it came from: `env` here, else the
#                                 branch (`lane/<name>` -> `<name>`, any other branch -> its own
#                                 name), else `detached:<short-sha>` on a headless checkout. Nothing
#                                 to set: a lane that only has a branch still names itself, because
#                                 a receipt nobody can attribute is a trial with no denominator.
#                                 The row's `wait_s` is how long the capacity queue held the run
#                                 (0 when it never queued, null when the helper never ran).
#        MEMGUARD_WEIGHT=<cores>  how many cores this run holds in the capacity queue (default 2).
#        MEMGUARD_LABEL=<name>    what the queue calls this run in other lanes' waiting lines.
#        MEMGUARD_CAPACITY=0      do not queue: run at once and record capacity=off (legal, counted).
#        MEMGUARD_CAPACITY_NOWAIT=1  do not wait for a core: record bypass=true in the receipt.
#        MEMGUARD_CLASS=<lane|review|gate|build>  what kind of run this is, recorded as the row's
#                                 `class`. Unset means the guard writes the fact it measured: `gate`
#                                 when the capacity policy put this run behind the gate rung, else
#                                 `lane`. A class nobody set and nothing measured is not guessed.
#
# The row also carries `bytes_out`: what the child printed, measured on the stream it wrote to. See
# `record_row` for why a terminal or piped run writes null instead of the 0 that would read as
# "printed nothing".
#
# Two records, two questions. The text line is the guard's *explanation*: what it measured, why it
# killed, what to type next. The JSON line is the run's *record* -- peak, seconds, cap, exit, sha,
# command -- appended to <runs>/receipts.jsonl so the visibility lake can fold a suite run that
# never went through `observe run` (`scripts/tests_cmd.py` folds its own; `observe ingest` the
# rest). ON by default: an env-gated record nobody sets had 0 files (measured 14 Dec).
# A receipt is evidence that something ran, never evidence of *what* passed: it carries no per-test
# rows, so `make verdict` cannot read it as an executed owner test.
#
# **One CPU reservation before the child starts** (`harness/core/capacity.py`). The guard hands its
# command to that module's `guard` verb, which takes a `flock` slot (the kernel, never a metadata
# file, decides whether a slot is free), holds it for the child's whole life, and measures the
# child with `wait4` -- the only way a POSIX shell can learn `cpu_s`. That process is also what
# caps `pytest -n` at the policy's `max_njobs`, so the argv the receipt records is the argv that
# ran. The child's exit code is untouched (0, 3, 24 stay 0, 3, 24; a kill at the cap is still
# 137), and when the queue cannot be used the run happens anyway and says so: `capacity=inert`
# (a read-only checkout cannot write a lock file), `capacity=off` (`MEMGUARD_CAPACITY=0`) or
# `capacity=bypass` (`MEMGUARD_CAPACITY_NOWAIT=1`). A guard that failed because it could not get a
# core would be a guard that fails instead of measuring, which is the one thing it may never do.
# Decisions reach this file through a flat `KEY=VALUE` side-channel in $TMPDIR, because the reader
# here is a shell and a command line full of quotes is not JSON's business.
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
# `run_root`): VISIBILITY_HOME when set, else this checkout's .cache. MEMGUARD_RECEIPTS moves
# the file (a test must not write the real lake); it is never the switch that turns recording on.
RECEIPTS=${MEMGUARD_RECEIPTS:-}
RECEIPTS_OVERRIDE=${MEMGUARD_RECEIPTS:-}
top=$(git rev-parse --show-toplevel 2>/dev/null) || top=""
# The checkout that owns this script: `guard_env.py` lives there even when the caller's cwd is not
# a worktree (the guard's own unqueued tests run from a throwaway directory).
GUARD_ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." 2>/dev/null && pwd) || GUARD_ROOT=${top:-.}
# The interpreter the helper and the lake resolver use: the venv's when this checkout has one, else
# `uv run python` (which provisions the lock's interpreter), else `python3` from PATH. Defined here
# because two decisions below need it and neither may start a second interpreter of its own.
#
# Why not just `python3`: `.worktreeinclude` deliberately omits `.venv` (a virtualenv stores absolute
# paths), so a fresh `git coworktree add` tree has none, and `python3` on PATH is a lottery -- the
# second one here is `/usr/bin/python3` 3.9, which cannot `import tomllib`, so the helper died on
# import and the guard blamed the child for a command it never started:
#
#     ModuleNotFoundError: No module named 'tomllib'
#     MEMGUARD: child failed: peak 0 MB …, exit 1; command: uv run python -m harness.core.selftest
#
# Three lanes lost time to that (17 Dec) and the habit it taught was `uv run python -c pass` first, to
# create the venv the guard would not. The Makefile already spells the choice
# `$(or $(wildcard .venv/bin/python),uv run python)`; this is that idiom, and `CAP_PICK` is the name
# of what was picked, printed whenever it is not the plain venv -- a silent 3.9 may not happen again.
CPY=; PYRUN=; CAP_PICK=
cap_python() {
  if [ -x "${top:-.}/.venv/bin/python" ]; then
    CPY="${top:-.}/.venv/bin/python"; PYRUN=; CAP_PICK=.venv/bin/python
  elif command -v uv >/dev/null 2>&1; then
    CPY=uv; PYRUN="run --quiet python"; CAP_PICK="uv run python, no .venv here (uv provisions one)"
  else
    CPY=python3; PYRUN=; CAP_PICK="python3 $(python3 -V 2>&1 | cut -d' ' -f2) (no .venv, no uv on PATH)"
  fi
}
cap_python
# $PYRUN is words, not one path (`run --quiet python` for uv, empty otherwise): unquoted on purpose
# (shellcheck SC2086 by design), so the helper and the lake resolver take one spelling of the pick.
if [ -z "$RECEIPTS" ]; then
  # ONE OWNER for "which checkout's lake": `home.run_root()`
  # (`harness/bin/tdt_test_visibility/home.py`), the resolver the observer and every reader of the
  # lake already use. The shell used to guess `${top}/.cache`, which in a linked worktree is the
  # WORKTREE's: measured 15 Dec, `sh scripts/memguard.sh 512 20 true` run in a lane worktree wrote
  # its row to `/tmp/wt-adopt/.cache/...`, a file that dies with the worktree -- so every lane
  # that runs where lanes run recorded into a lake nobody reads. `VISIBILITY_HOME` still wins
  # (run_root reads it first), and an unresolvable module falls back to the old path rather than
  # failing the run: a guard that refuses to measure is the one thing it may never be.
  RUNS=$(PYTHONPATH="${top:-.}${PYTHONPATH:+:$PYTHONPATH}" "$CPY" $PYRUN -c \
    'from harness.bin.tdt_test_visibility.home import run_root; print(run_root())' 2>/dev/null) \
    || RUNS=""
  RECEIPTS=${RUNS:-${top:-.}/.cache/tdt-visibility/runs}/receipts.jsonl
fi
START_TS=$(date -u +%Y-%m-%dT%H:%M:%SZ)
SHA=$(git rev-parse HEAD 2>/dev/null) || SHA=""
BRANCH=$(git rev-parse --abbrev-ref HEAD 2>/dev/null) || BRANCH=""
# The verb this run answers to, and the lane it ran in. `MEMGUARD_KIT` is set by the make recipe that
# started the run (`MEMGUARD_KIT=$@`), so the row names the target make actually ran and not a second
# hand-written string that survives a rename. It lives outside `TDT_` because the guard's child
# builds `Settings`, which refuses every unknown `TDT_` name.
#
# The lane is derived, because asking a lane to announce itself is how the trial's denominator came
# out empty: 671 rows, `make trial-report LANES=blind-01` -> `0 of 0 measured`, and the lane had done
# real work. `MEMGUARD_LANE` wins (source `env`); else the branch it is standing on (`lane/<name>` -> the
# name, any other branch -> its own name, source `branch`); else a detached head, which is named by
# the commit it is at (`detached:<short-sha>`, source `detached`) because `HEAD` is not a lane. The
# row carries `lane_source` so a reader can tell an explicit id from an inferred one, and both are
# JSON null only when there is no git at all. A receipt that guessed `pytest` was `make quick` would
# count a verb the lane never typed, which is the lie the `kit` field exists to end.
KIT=${MEMGUARD_KIT:-}
LANE=${MEMGUARD_LANE:-}
# `class` is captured before the child launches so the row records the class the caller set.
CLS=${MEMGUARD_CLASS:-}
LANE_SRC=
if [ -n "$LANE" ]; then
  LANE_SRC=env
elif [ -n "$BRANCH" ] && [ "$BRANCH" != "HEAD" ]; then
  LANE_SRC=branch
  case "$BRANCH" in lane/*) LANE=${BRANCH#lane/} ;; *) LANE=$BRANCH ;; esac
elif [ -n "$SHA" ]; then
  # A detached head is not a lane: name the commit rather than invent a name or write nothing.
  LANE_SRC=detached; LANE="detached:$(printf '%s' "$SHA" | cut -c1-7)"
fi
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
json_label() { # a quoted JSON string, or null: a reader must tell "unnamed" from the word "null"
  if [ -n "$1" ]; then printf '"%s"' "$(json_escape "$1")"; else printf 'null'; fi
}
KIT_JSON=$(json_label "$KIT")
LANE_JSON=$(json_label "$LANE")
LANE_SRC_JSON=$(json_label "$LANE_SRC")

# --- capacity: what the helper decided, and what the child actually cost -------------------------
# Flat `KEY=VALUE` lines from `capacity.py guard`, read best-effort: an absent plan is a guard that
# ran without the queue, which is already printed and already in the row as its own state.
CAP_STATE=unknown; CAP_GATE=false; CAP_BYPASS=false; CAP_NJOBS=null; CAP_WORKERS=null; CAP_NPROC=null; CAP_NICE=null
CAP_WEIGHT=${MEMGUARD_WEIGHT:-2}; CAP_LABEL=${MEMGUARD_LABEL:-$(printf '%s ' "$@" | cut -c1-40)}
# The queue's clock: the helper's own whole seconds before admission (written in the plan), else the
# shell's sighting of `capacity=pending`; null when no helper ran.
CAP_WAIT=null; CAP_PLAN_WAIT=null
CPU_S=null; LOAD_START=null; LOAD_END=null; CHILDREN_PEAK=null
PLAN_DIR=${TMPDIR:-/tmp}/tdt-capacity-$$
PLAN=$PLAN_DIR/plan; STATS=$PLAN_DIR/stats
kv_get() { sed -n "s/^$1=//p" "${2:-$PLAN}" 2>/dev/null | head -1; }
cap_read() { # merge the helper's last word into the row; never a reason to fail the guard
  if [ -f "$PLAN" ]; then
    v=$(kv_get cmd); [ -n "$v" ] && CMD=$v
    v=$(kv_get weight); case "$v" in ''|*[!0-9]*) : ;; *) CAP_WEIGHT=$v ;; esac
    v=$(kv_get label); [ -n "$v" ] && CAP_LABEL=$v
    case "$(kv_get gate)" in true) CAP_GATE=true ;; esac
    case "$(kv_get bypass)" in true) CAP_BYPASS=true ;; esac
    v=$(kv_get capacity); case "$v" in pending|held|gate|bypass|inert|off|refused) CAP_STATE=$v ;; esac
    v=$(kv_get wait_s); case "$v" in ''|*[!0-9]*) : ;; *) CAP_PLAN_WAIT=$v ;; esac
    v=$(kv_get njobs); [ -n "$v" ] && CAP_NJOBS=$v
    v=$(kv_get workers); [ -n "$v" ] && CAP_WORKERS=$v
    v=$(kv_get nproc); [ -n "$v" ] && CAP_NPROC=$v
    v=$(kv_get nice); [ -n "$v" ] && CAP_NICE=$v
    v=$(kv_get load1_start); [ -n "$v" ] && LOAD_START=$v
    v=$(kv_get cpu_s "$STATS"); [ -n "$v" ] && CPU_S=$v
    v=$(kv_get load1_end "$STATS"); [ -n "$v" ] && LOAD_END=$v
    v=$(kv_get children_peak "$STATS"); [ -n "$v" ] && CHILDREN_PEAK=$v
  fi
  LABEL_JSON=$(json_label "$CAP_LABEL")
  return 0
}
record_row() { # one JSON line per run; $1 is the exit code, never a guess at it
  cap_read
  [ "$CAP_PLAN_WAIT" != null ] && CAP_WAIT=$CAP_PLAN_WAIT
  # `class`: what the caller said, else the one fact the guard measured about the run it just
  # watched. `lane` is the fallback and not a claim -- the page prints the class counts, so a value
  # nobody uses shows up as absent instead of being spread over `lane`.
  if [ -z "$CLS" ]; then if [ "$CAP_GATE" = true ]; then CLS=gate; else CLS=lane; fi; fi
  BYTES=null
  if [ -n "$OUT_BYTES_0" ]; then
    OUT_BYTES_1=$(fd_size)
    case "$OUT_BYTES_1" in
      ''|*[!0-9]*) : ;;  # the redirect was closed or replaced under us: unmeasurable, not zero
      *) [ "$OUT_BYTES_1" -ge "$OUT_BYTES_0" ] && BYTES=$((OUT_BYTES_1 - OUT_BYTES_0)) ;;
    esac
  fi
  mkdir -p "$(dirname "$RECEIPTS")" 2>/dev/null || return 0
  ROW=$(printf '{"schema":2,"ts":"%s","seconds":%s,"peak_mb":%s,"cap_mb":%s,"timeout_s":%s,"exit":%s,"sha":"%s","branch":"%s","lane":%s,"lane_source":%s,"kit":%s,"class":"%s","dirty":%s,"cmd":"%s","bytes_out":%s,"weight":%s,"label":%s,"gate":%s,"bypass":%s,"capacity":"%s","wait_s":%s,"njobs":%s,"workers":%s,"children_peak":%s,"cpu_s":%s,"load1_start":%s,"load1_end":%s,"nproc":%s,"nice":%s}' \
    "$START_TS" "$(( $(date +%s) - start ))" "$peak" "$LIMIT" "$T" "$1" "$SHA" "$BRANCH" \
    "$LANE_JSON" "$LANE_SRC_JSON" "$KIT_JSON" "$(json_escape "$CLS")" "$DIRTY" "$(json_escape "$CMD")" "$BYTES" \
    "$CAP_WEIGHT" "$LABEL_JSON" \
    "$CAP_GATE" "$CAP_BYPASS" \
    "$CAP_STATE" "$CAP_WAIT" "$CAP_NJOBS" "$CAP_WORKERS" "$CHILDREN_PEAK" "$CPU_S" "$LOAD_START" "$LOAD_END" \
    "$CAP_NPROC" "$CAP_NICE")
  printf '%s\n' "$ROW" >> "$RECEIPTS" 2>/dev/null || :
  fold_lake
}
fold_lake() {
  [ -n "$KIT" ] || return 0
  [ -z "$RECEIPTS_OVERRIDE" ] || return 0
  LAKE=$(dirname "$RECEIPTS")/../visibility.duckdb
  [ -f "$LAKE" ] || return 0
  "$CPY" $PYRUN -c \
    'import sys
try:
    sys.path.insert(0, sys.argv[1])
    sys.path.insert(1, sys.argv[2])
    from tdt_test_visibility import lake_catchup
    result = lake_catchup.catch_up(full=False)
    for error in result.errors:
        print(f"observer warning: lake ingest failed: {error}", file=sys.stderr)
except Exception as exc:
    print(f"observer warning: lake ingest failed: {type(exc).__name__}: {exc}", file=sys.stderr)' \
    "$GUARD_ROOT" "$GUARD_ROOT/harness/bin" >/dev/null || :
}
# The reservation, taken by the one process that can see both the lock and the child's rusage.
# The helper is the branch's own module (`$CPY`, chosen above with the lake's resolver) and this
# checkout reaches it through `-c` + `sys.path`, **not** through `PYTHONPATH`. The reason is the
# child: the helper forks it, so it inherits the helper's environment, and `harness/bin/harness.py`
# on the import path shadows the `harness` package -- measured 15 Dec, the gate's suite stage under
# the guard reddened on a *clean* tree with `ModuleNotFoundError: No module named 'harness.core'`.
# A guard that changes what its child imports reports on a tree nobody has, and with no rewrite of
# `$@` the receipt's `cmd` keeps saying exactly the command the lane typed.
# --- what the child prints, measured without touching its streams -------------------------------
# `bytes_out` is a measurement taken here, never an inference from the command: a row whose command
# names a tool proves the tool was *started*, and the question the lake is asked ("did it answer, or
# is this a label over nothing?") needs the size of what came back.
#
# The guard may not wrap the child's stdout to count it. A pipe would change what the child sees
# (block buffering, `isatty` false, SIGPIPE on a closed reader), and a guard that changes what its
# child prints reports on a tree nobody has -- the same rule as the helper's argv rewrite below. So
# the only stream this can measure is the one the caller already redirected to a regular file, where
# the byte count is the file's growth. A terminal, a pipe into `tee`, and a /dev/null all write null:
# unmeasurable is a fact, and `0` would be a lie a reader counts.
fd_size() { # bytes written so far to fd 8 (a copy of stdout); empty when not measurable
  # fd 8, not fd 1: this runs inside `$(...)`, where fd 1 is the substitution's pipe and every
  # measurement would describe the pipe instead of the caller's redirect.
  [ -f /dev/fd/8 ] || return 0
  # BSD first (`-f%z`); the GNU fallback needs `-L`, because Linux's /dev/fd/8 is a symlink and
  # GNU stat does not follow one without it (`-c%s` would count the link's own target path).
  stat -f%z /dev/fd/8 2>/dev/null || stat -Lc%s /dev/fd/8 2>/dev/null
}
exec 8>&1   # the copy the measurement reads; closed again for the child on both launch paths
OUT_BYTES_0=$(fd_size)
case "$OUT_BYTES_0" in ''|*[!0-9]*) OUT_BYTES_0="" ;; esac

HELPER=no
HELPER_SRC='import runpy, sys; sys.path.insert(0, sys.argv[1]); sys.argv = [sys.argv[0]] + sys.argv[2:]; runpy.run_module("harness.core.capacity", run_name="__main__")'
SCRUB_SRC='import sys; sys.path.insert(0, sys.argv[1]); from harness.core.guard_env import main; raise SystemExit(main(sys.argv[2:]))'
# Both unqueued launch paths start the child here. The scrub still needs an interpreter that *runs*:
# a PATH `python3` can be a 3.9 (fine -- `guard_env` is stdlib only) or a stub that exits 1 (the
# fresh-tree test's fake 3.9), and a guard that fails instead of measuring is the one thing it may
# never be. Probe once; if no interpreter answers, run the command itself.
launch_child() { # start "$@" as $PID, scrubbed via guard_env when an interpreter runs
  if { [ -x "$CPY" ] || command -v "$CPY" >/dev/null 2>&1; } \
    && "$CPY" $PYRUN -c 'import sys' >/dev/null 2>&1; then
    "$CPY" $PYRUN -c "$SCRUB_SRC" "$GUARD_ROOT" "$@" 8>&- & PID=$!
  else
    "$@" 8>&- & PID=$!   # 8>&-: the measurement's copy of stdout is not part of the child's world
  fi
}
rm -rf "$PLAN_DIR" 2>/dev/null || :; mkdir -p "$PLAN_DIR" 2>/dev/null || :
# Why the helper cannot run, in the one line a lane reads: each cause has a different next command.
CAP_WHY=
if [ ! -f "${top:-.}/harness/core/capacity.py" ]; then
  CAP_WHY="no harness/core/capacity.py on this tree"
elif ! command -v "$CPY" >/dev/null 2>&1; then
  CAP_WHY="$(basename "$CPY") is not on PATH"
elif [ "$CPY" = python3 ] && ! python3 -c 'import tomllib' >/dev/null 2>&1; then
  CAP_WHY="$CAP_PICK cannot import tomllib (capacity.py needs 3.11+); install uv and the guard provisions the venv itself"
fi
if [ -z "$CAP_WHY" ]; then
  HELPER=yes
  [ "$CAP_PICK" = .venv/bin/python ] || say "MEMGUARD: capacity helper: $CAP_PICK"
  NOWAIT=""; [ -n "${MEMGUARD_CAPACITY_NOWAIT:-}" ] && NOWAIT=--nowait
  "$CPY" $PYRUN -c "$HELPER_SRC" "${top:-.}" guard \
    --plan "$PLAN" --stats "$STATS" --root "$(dirname "$RECEIPTS")" \
    --weight "$CAP_WEIGHT" --label "$CAP_LABEL" $NOWAIT -- "$@" 8>&- & PID=$!
else
  say "MEMGUARD: capacity helper unavailable, running without the queue: $CAP_WHY"
  # No hand list: `guard_env.py` pops every `TDT_` name the tree's non-test sources mention that
  # `Settings` does not declare; the helper path applies the same rule in `capacity_guard`.
  launch_child "$@"
fi
plan_wait() { # the queue happens before the clock starts: `seconds` is the run, not the wait
  [ "$HELPER" = yes ] || return 0
  waited=0
  while [ ! -f "$PLAN" ] && kill -0 "$PID" 2>/dev/null && [ "$waited" -lt 50 ]; do
    sleep 0.1; waited=$((waited + 1))
  done
  cap_read
  # The queue's duration, timed here because this is the one place in scope that sees both sides of
  # it: the helper writes `capacity=pending` *before* it asks for a slot and rewrites the plan when
  # admission answers (`held|gate|refused`), so the gap between the two sightings is the wait.
  # Whole seconds (`date +%s` is the only portable clock a POSIX shell has), so a sub-second wait
  # reads as 0; `capacity` says whether the run queued at all, and the pair is what `C3` sums.
  if [ "$CAP_STATE" = pending ]; then
    QUEUED_AT=$(date +%s)
    while [ "$CAP_STATE" = pending ] && kill -0 "$PID" 2>/dev/null; do sleep 0.2; cap_read; done
    CAP_WAIT=$(( $(date +%s) - QUEUED_AT ))
  else
    CAP_WAIT=0
  fi
  return 0
}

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

plan_wait || :
# The helper can still die before it plans (a policy it cannot read, a read-only tree, a broken lock,
# an interpreter that vanished between the check above and here). No child was ever started, and the
# old guard reported that as `child failed: peak 0 MB …, exit 1` for the command a lane typed -- the
# one line three lanes could not tell from their own failure. A guard that fails instead of
# measuring is the one thing it may never be: run the command unqueued and say so.
if [ "$HELPER" = yes ] && [ ! -f "$PLAN" ] && ! kill -0 "$PID" 2>/dev/null; then
  wait "$PID" 2>/dev/null
  say "MEMGUARD: capacity helper died before it could plan (interpreter: $CAP_PICK): running the command without the queue"
  HELPER=no; CAP_STATE=inert
  launch_child "$@"
fi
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
