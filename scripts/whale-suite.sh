#!/bin/sh
# A release's full suite on whale (desk #793): run from the suite clone, after `release-tail.py suite` checked out
# the commit. Started detached by `release-tail.py suite`, which prints the `detached-run.py wait` line.
#
#   sh scripts/whale-suite.sh 0.38.6
#
# 1. `uv sync --group dev --extra server --extra compat`: whale has no AVX2, so a plain sync installs a polars
#    that dies with SIGILL, and a plain `uv run` syncs the extras away. Every run below is `uv run --no-sync`.
# 2. A private copy of the box's snapshot lanes ($CACHE, rsync, so a second run copies only what moved): the tests
#    read real lanes, and a fresh clone with none failed 31 tests on 2026-12-14. The boxes' own cache is never
#    written. AlphaGenome's and Open Targets' lanes and `*.pre-*` leftovers are not read by the suite.
#    Upstream's examples come from a clone of `just-dna-format` at the locked release (public, about a minute), which
#    `JUST_DNA_FORMAT_CHECKOUT` names: without it four tests skipped here and ran only on the workstation (V51).
# 3. ruff, then a queue of test files that $WORKERS processes take from, one file each, at nice 18, the slowest first
#    by the last run's times ($TIMES). Four fixed shards took 102, 52, 49 and 50 minutes (0.39.0): most of the wait
#    was one shard. Each file has its own REGISTRY_DB_PATH: importing api/app.py runs init_db on the clone's
#    data/registry.db, and four processes collecting at once raced to "database is locked" (2026-12-19).
# 4. A test that failed in the queue runs again alone, once: test_publish_recovery's 0.3 s deadline fails on a
#    loaded box and passes alone (2026-12-19). A test that passes alone is named as flaky in the result, never hidden.
# 5. $RUN/result: `green <trees>` or `red <trees>`, the trees being `git rev-parse HEAD:src HEAD:tests
#    HEAD:pyproject.toml HEAD:uv.lock`. `release-tail.py publish` reads it and refuses a commit whose trees differ,
#    so docs-only commits after the suite do not need a second one. Exit 0 only when green.
#
# A preview of an upstream minor not cut yet: WHEELS=DIR installs that folder's wheels over the synced environment, and
# FORMAT_REF=COMMIT names the upstream commit they were built from, for the examples. Its result reads `preview-green` or
# `preview-red`, which `release-tail.py publish` never takes for a release's suite. This is the one place `uv pip install`
# is used: preview wheels carry the released version number, so no pin or lock can name them, and any plain `uv sync`
# or `uv run` puts PyPI's back without a word. PROBE=module:name is imported first and stops the run where that happened.
#
# $RUN (default ~/lead-run-VERSION) keeps the logs; the cache copy is removed at the end unless KEEP_CACHE=1, since
# whale is shared (17 GB).
set -u
VERSION=${1:?usage: whale-suite.sh VERSION}
CLONE=$(pwd)
RUN=${RUN:-$HOME/lead-run-$VERSION}
CACHE=${CACHE:-$HOME/lead-cache}
LANES=${LANES:-/data/seats/dna-cache}
WORKERS=${WORKERS:-6}
TIMES=${TIMES:-$HOME/lead-suite-times.txt}

[ -f "$CLONE/pyproject.toml" ] && [ -d "$CLONE/tests" ] || { echo "run from the suite clone's root"; exit 2; }
mkdir -p "$RUN" "$CACHE"
rm -rf "$RUN"/files "$RUN"/result "$RUN"/rerun.* "$RUN"/failed.txt
mkdir -p "$RUN/files"
trees=$(git -C "$CLONE" rev-parse HEAD:src HEAD:tests HEAD:pyproject.toml HEAD:uv.lock | tr '\n' ' ')
WHEELS=${WHEELS:-}
kind=""
[ -n "$WHEELS" ] && kind="preview-"
echo "suite $VERSION on $(git -C "$CLONE" rev-parse --short HEAD), $(date -u +%FT%TZ)"

nice -n 18 uv sync -q --group dev --extra server --extra compat || { echo "uv sync failed"; exit 3; }
if [ -n "$WHEELS" ]; then
  [ -n "${FORMAT_REF:-}" ] || { echo "WHEELS needs FORMAT_REF, the upstream commit they were built from"; exit 2; }
  uv pip install -q --no-deps --reinstall "$WHEELS"/*.whl || { echo "the preview wheels did not install"; exit 3; }
  probe=${PROBE:-just_dna_format.manifest:module_species}
  uv run --no-sync python -c "import importlib, sys; m, n = sys.argv[1].split(':'); getattr(importlib.import_module(m), n)" \
    "$probe" || { echo "the installed packages are not the preview's: no $probe"; exit 3; }
  echo "preview wheels: $WHEELS"
fi

for d in "$LANES"/*; do
  case "$(basename "$d")" in alphagenome_avi|opentargets|*.pre-*) continue ;; esac
  nice -n 18 rsync -a --delete "$d" "$CACHE"/ || { echo "copy failed: $d"; exit 4; }
done
echo "lanes copied: $(du -sh "$CACHE" | cut -f1)"

FORMAT=${FORMAT:-$HOME/lead-format}
tag=v$(awk '/^name = "just-dna-format"$/ {getline; gsub(/"/, "", $3); print $3; exit}' "$CLONE/uv.lock")
tag=${FORMAT_REF:-$tag}
[ -d "$FORMAT/.git" ] || git clone -q https://github.com/dna-seq/just-dna-format.git "$FORMAT"
git -C "$FORMAT" fetch -q --tags origin && git -C "$FORMAT" checkout -q --detach "$tag" \
  || { echo "no just-dna-format checkout at $tag"; exit 5; }
export JUST_DNA_FORMAT_CHECKOUT="$FORMAT"
echo "just-dna-format examples at $tag"

uv run --no-sync ruff check . > "$RUN/ruff.log" 2>&1 || { tail -n 20 "$RUN/ruff.log"; echo "${kind}red $trees" > "$RUN/result"; exit 1; }

# Slowest first; a file the last run did not time goes to the front, since nothing says it is short.
touch "$TIMES"
ls tests/test_*.py | while read -r f; do
  echo "$(awk -v f="$f" '$2 == f {t = $1} END {print (t == "" ? 999999 : t)}' "$TIMES") $f"
done | sort -k1,1nr -k2 | cut -d' ' -f2 > "$RUN/tests.txt"
total=$(wc -l < "$RUN/tests.txt")
# Each test process sizes its thread pools as half the physical cores over this number (tests/thread_cap.py).
export RUN CACHE REGISTRY_TEST_WORKERS="$WORKERS"
# One file: its log, its exit code and its seconds, each under its own name.
# shellcheck disable=SC2016
xargs -P "$WORKERS" -n 1 sh -c '
  n=$(basename "$1" .py); d="$RUN/files/$n"; mkdir -p "$d"; t=$(date +%s)
  REGISTRY_DB_PATH="$d/registry.db" JUST_DNA_PIPELINES_CACHE_DIR="$CACHE" nice -n 18 \
    uv run --no-sync pytest -q -rfE -p no:cacheprovider --basetemp="$d/bt" "$1" > "$d/log" 2>&1
  rc=$?; echo "$(($(date +%s) - t)) $1" > "$d/seconds"; echo $rc > "$d/rc"
' sh < "$RUN/tests.txt" &
queue=$!
n=0
while kill -0 "$queue" 2>/dev/null; do
  sleep "${POLL:-20}"; n=$((n + 1))
  [ $((n % 15)) -eq 0 ] && echo "$((n / 3)) min, $(ls "$RUN"/files/*/rc 2>/dev/null | wc -l) of $total files done"
done
wait
cat "$RUN"/files/*/seconds | sort -nr > "$RUN/seconds.txt"
cp "$RUN/seconds.txt" "$TIMES"
echo "slowest files (seconds):"; head -n 5 "$RUN/seconds.txt"
echo "$total files: $(cat "$RUN"/files/*/log | grep -oE '[0-9]+ (passed|failed|skipped|error)' \
  | awk '{s[$2] += $1} END {for (k in s) printf "%d %s  ", s[k], k}')"

# rc 1 is "tests failed"; a missing rc, or anything else (collection, usage, internal error), is red without a rerun.
verdict=green
: > "$RUN/failed.txt"
while read -r f; do
  d="$RUN/files/$(basename "$f" .py)"
  rc=$(cat "$d/rc" 2>/dev/null || echo none)
  [ "$rc" = 0 ] && continue
  # rc 5: nothing was collected. A file skipped whole on this box is that, and is said, never hidden.
  if [ "$rc" = 5 ] && grep -q ' skipped' "$d/log"; then echo "$f: skipped whole"; continue; fi
  named=$(grep -h -E '^(FAILED|ERROR) ' "$d/log" | sed -E 's/^(FAILED|ERROR) //; s/ - .*$//' | sort -u)
  # A file that failed with no test named (a fixture at session scope, say) has nothing to rerun: red.
  if [ "$rc" != 1 ] || [ -z "$named" ]; then verdict=red; echo "$f: rc $rc, no rerun"; else echo "$named" >> "$RUN/failed.txt"; fi
done < "$RUN/tests.txt"
flaky=""
if [ $verdict = green ] && [ -s "$RUN/failed.txt" ]; then
  echo "rerunning alone: $(wc -l < "$RUN/failed.txt") failed test(s)"
  while read -r node; do
    if REGISTRY_DB_PATH="$RUN/rerun.db" JUST_DNA_PIPELINES_CACHE_DIR="$CACHE" nice -n 18 \
        uv run --no-sync pytest -q -p no:cacheprovider --basetemp="$RUN/btr" "$node" >> "$RUN/rerun.log" 2>&1; then
      flaky="$flaky $node"
    else
      verdict=red; echo "failed again alone: $node"
    fi
  done < "$RUN/failed.txt"
fi
[ -n "$flaky" ] && echo "flaky (failed in the queue, passed alone):$flaky"
echo "$kind$verdict $trees" > "$RUN/result"
[ -n "$flaky" ] && echo "flaky$flaky" >> "$RUN/result"
[ "${KEEP_CACHE:-0}" = 1 ] || rm -rf "$CACHE"
rm -rf "$RUN"/files/*/bt "$RUN"/btr
echo "result: $kind$verdict"
[ $verdict = green ]
