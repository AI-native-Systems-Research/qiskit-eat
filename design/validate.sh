#!/usr/bin/env bash
# Reproduce the benchmark and timing numbers of the commuting-groups Sabre change
# ("Sabre: route groups of commuting gates in any order, in 1 of 32 routing trials").
#
# It runs benchpress-compare (bpc main e56bafe) on the full profile -- 142 weighted circuits x 3 targets
# (square, heavy-hex, fake_torino) x levels 2 and 3 = 852 cases, 3 seeds, master seed 20261109 -- and then
# benchpress_timing on a finished bpc run. With EXECUTOR unset, each bpc run uses the executor its reported run
# used (see below), so the commands are the ones the reported runs used; only the paths are placeholders. The bpc
# comparisons (NAME: baseline -> evolve):
#
#   main-vs-maincommuting-local   main 1298f960b7         -> this PR on main (30bae05765)     [the PR's headline]
#   pr1-vs-ophir                  wait-time PR 1056668b7  -> stacked variant (9b50b12d29)
#   pr1-vs-main                   main 1298f960b7         -> stacked variant (9b50b12d29)
#   ophir-vs-main                 main 1298f960b7         -> wait-time PR 1056668b7           [context]
#
# Timing: benchpress_timing run --from-run <bpc run>, local executor, 30 workers. Blocks B E E B / E B B E on one
# host; CPU time of pass-manager construction + PassManager.run. The two finished timing runs used exactly this
# command on pr1-vs-ophir and pr1-vs-main. The on-main timing run (job 588915) used the same command
# on main-vs-maincommuting-local.
#
# This is not a laptop script: a bpc full run took about 10.6 h of compute per arm. On the CCC cluster the reported
# runs were submitted as one LSF job each. main-vs-maincommuting-local and both timing runs used the local executor
# with 30 workers inside a single-host 32-slot job (bsub -n 32 -R 'span[hosts=1]' ..., -x for timing), because LSF
# was too slow that day for the LSF executor. The three stacked-variant bpc runs used the LSF executor
# (LSF_CONFIG=<site.toml>). With EXECUTOR unset, this script does the same per run: local for
# main-vs-maincommuting-local, lsf for pr1-vs-ophir, pr1-vs-main and ophir-vs-main. Setting EXECUTOR uses that one
# executor for every run of the invocation.
#
# A run whose results root already exists (or, for timing, whose bpc run is missing) is skipped with a message; the
# other runs go on, and the script exits 1 at the end if any run was skipped.
#
# Needs: a benchpress-compare checkout with its venv in $BPC/.venv (benchpress_timing ships with it); the
# Benchpress corpus; the Qiskit trees named below; rustup on PATH, because bpc builds each tree with the toolchain
# its rust-toolchain.toml names (Rust 1.89). A store holds a lease while a run is active, so runs that share one
# STORE run one after the other (this script does that); use separate stores to run in parallel.
#
# Usage:
#   BPC=/path/to/benchpress-compare CORPUS=/path/to/benchpress RESULTS=/path/to/results STORE=/path/to/store \
#   MAIN=/path/to/qiskit-main-1298f96 ONMAIN=/path/to/qiskit-sabre-commuting-groups-on-main \
#   OPHIR=/path/to/qiskit-wait-time-1056668b7 STACKED=/path/to/qiskit-sabre-commuting-groups \
#     bash validate.sh bpc    [NAME ...]   # default: the four runs above, in that order
#     bash validate.sh timing [NAME ...]   # default: main-vs-maincommuting-local pr1-vs-ophir pr1-vs-main
#   SRC=/path/to/checkout PY=/path/to/python-with-that-build bash validate.sh tests   # fmt check + Sabre suites
# Optional: EXECUTOR=local|lsf (default: per run, as above), WORKERS (default 30), LSF_CONFIG (for lsf runs),
#           RUSTUP_HOME and CARGO_HOME (CARGO_HOME/bin is put first on PATH).
set -euo pipefail

usage() {
  echo "usage: validate.sh bpc|timing|tests [NAME ...]   (paths come from environment variables; see the header)" >&2
  exit 2
}

MODE=${1:-}
if [ $# -gt 0 ]; then
  shift
fi

EXECUTOR=${EXECUTOR:-}
WORKERS=${WORKERS:-30}
if [ -n "${CARGO_HOME:-}" ]; then
  export PATH="$CARGO_HOME/bin:$PATH"
fi
if [ -n "${RUSTUP_HOME:-}" ]; then
  export RUSTUP_HOME
fi

# Set BASE and EVO for a run name.
set_arms() {
  case $1 in
    main-vs-maincommuting-local) BASE=${MAIN:?set MAIN}; EVO=${ONMAIN:?set ONMAIN} ;;
    pr1-vs-ophir)                BASE=${OPHIR:?set OPHIR}; EVO=${STACKED:?set STACKED} ;;
    pr1-vs-main)                 BASE=${MAIN:?set MAIN}; EVO=${STACKED:?set STACKED} ;;
    ophir-vs-main)               BASE=${MAIN:?set MAIN}; EVO=${OPHIR:?set OPHIR} ;;
    *) echo "unknown run name: $1" >&2; return 1 ;;
  esac
}

# The executor a bpc run uses: EXECUTOR if set, else the one the reported run used.
executor_for() {
  if [ -n "$EXECUTOR" ]; then
    echo "$EXECUTOR"
  elif [ "$1" = main-vs-maincommuting-local ]; then
    echo local
  else
    echo lsf
  fi
}

# One benchpress-compare full run, then its result summary. Returns 1 (and runs nothing) if it cannot start.
# The callers run it as `run_bpc NAME || ...`, so set -e does not apply inside: every failure is handled here.
run_bpc() {
  local name=$1
  local root=$RESULTS/$name
  set_arms "$name" || return 1
  if [ -e "$root" ]; then
    echo "skip $name: $root exists; remove it, or continue it with: benchpress-compare resume --results-root $root" >&2
    return 1
  fi
  local executor
  executor=$(executor_for "$name")
  local exec_args=(--executor "$executor")
  case $executor in
    local) exec_args+=(--workers "$WORKERS") ;;
    lsf)
      if [ -z "${LSF_CONFIG:-}" ]; then
        echo "skip $name: it uses the lsf executor; set LSF_CONFIG, or set EXECUTOR=local" >&2
        return 1
      fi
      exec_args+=(--lsf-config "$LSF_CONFIG") ;;
    *) echo "skip $name: EXECUTOR must be local or lsf" >&2; return 1 ;;
  esac
  echo "== bpc $name: $BASE -> $EVO (executor $executor)"
  (cd "$BPC" && .venv/bin/benchpress-compare run --profile full "${exec_args[@]}" \
      --baseline "$BASE" --evolve "$EVO" --corpus "$CORPUS" --store "$STORE" \
      --results-root "$root" --seeds 3 --master-seed 20261109 \
      --native-threads 1 --worker-memory-gb 16 --wait) > "$RESULTS/$name.run.log" 2>&1 \
    || echo "   benchpress-compare run exited non-zero; see $RESULTS/$name.run.log" >&2
  (cd "$BPC" && .venv/bin/benchpress-compare result --results-root "$root") > "$RESULTS/$name.result.json" 2>&1 \
    || echo "   benchpress-compare result exited non-zero; see $RESULTS/$name.result.json" >&2
  echo "   result: $RESULTS/$name.result.json"
  echo "   report: $root/reports/report.md  (re-render: benchpress-compare report --results-root $root)"
}

# benchpress_timing on a finished bpc run, local executor.
run_timing() {
  local name=$1
  local troot=$RESULTS/$name-timing-local
  if [ ! -d "$RESULTS/$name" ]; then
    echo "skip $name: no bpc run at $RESULTS/$name; run it first: bash validate.sh bpc $name" >&2
    return 1
  fi
  if [ -e "$troot" ]; then
    echo "skip $name: $troot exists; remove it first" >&2
    return 1
  fi
  echo "== timing $name (local executor, $WORKERS workers)"
  (cd "$BPC" && .venv/bin/python -m benchpress_timing run --from-run "$RESULTS/$name" \
      --timing-root "$troot" --executor local --workers "$WORKERS") > "$RESULTS/$name-timing-local.log" 2>&1 \
    || echo "   benchpress_timing run exited non-zero; see $RESULTS/$name-timing-local.log" >&2
  (cd "$BPC" && .venv/bin/python -m benchpress_timing status --timing-root "$troot") \
    > "$RESULTS/$name-timing-local.status.json" 2>&1 || true
  echo "   status: $RESULTS/$name-timing-local.status.json"
  echo "   report: $troot/reports/timing.md"
}

# cargo fmt check and the two Sabre test suites. The tests run from a copy of test/, so that Python imports the
# installed build rather than the source tree's qiskit/ (as in the reported runs). PY needs the test dependencies.
run_tests() {
  local src=${SRC:?set SRC to a checkout of sabre-commuting-groups-on-main}
  local py=${PY:?set PY to a python that has that tree built and installed}
  if (cd "$src" && cargo fmt --all -- --check); then
    echo "cargo fmt --check: clean"
  else
    echo "cargo fmt --check: NOT clean" >&2
  fi
  local tdir rc=0
  tdir=$(mktemp -d)
  cp -r "$src/test" "$tdir/"
  (cd "$tdir" && "$py" -m unittest test.python.transpiler.test_sabre_swap test.python.transpiler.test_sabre_layout) \
    || rc=$?
  rm -rf "$tdir"
  return "$rc"
}

case $MODE in
  bpc)
    : "${BPC:?set BPC}" "${CORPUS:?set CORPUS}" "${RESULTS:?set RESULTS}" "${STORE:?set STORE}"
    command -v rustup > /dev/null || echo "warning: rustup is not on PATH; bpc needs it to build Qiskit" >&2
    mkdir -p "$RESULTS"
    names=("$@")
    [ ${#names[@]} -gt 0 ] || names=(main-vs-maincommuting-local pr1-vs-ophir pr1-vs-main ophir-vs-main)
    skipped=()
    for n in "${names[@]}"; do
      run_bpc "$n" || skipped+=("$n")
    done
    if [ ${#skipped[@]} -gt 0 ]; then
      echo "skipped: ${skipped[*]}" >&2
      exit 1
    fi
    ;;
  timing)
    : "${BPC:?set BPC}" "${RESULTS:?set RESULTS}"
    names=("$@")
    [ ${#names[@]} -gt 0 ] || names=(main-vs-maincommuting-local pr1-vs-ophir pr1-vs-main)
    skipped=()
    for n in "${names[@]}"; do
      run_timing "$n" || skipped+=("$n")
    done
    if [ ${#skipped[@]} -gt 0 ]; then
      echo "skipped: ${skipped[*]}" >&2
      exit 1
    fi
    ;;
  tests)
    run_tests
    ;;
  *)
    usage
    ;;
esac
