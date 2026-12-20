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
# 3. ruff, then 4 shards at nice 18, each with its own REGISTRY_DB_PATH: importing api/app.py runs init_db on the
#    clone's data/registry.db, and four processes collecting at once raced to "database is locked" (2026-12-19).
# 4. A test that failed in its shard runs again alone, once: test_publish_recovery's 0.3 s deadline fails on a
#    loaded box and passes alone (2026-12-19). A test that passes alone is named as flaky in the result, never hidden.
# 5. $RUN/result: `green <trees>` or `red <trees>`, the trees being `git rev-parse HEAD:src HEAD:tests
#    HEAD:pyproject.toml HEAD:uv.lock`. `release-tail.py publish` reads it and refuses a commit whose trees differ,
#    so docs-only commits after the suite do not need a second one. Exit 0 only when green.
#
# $RUN (default ~/lead-run-VERSION) keeps the logs; the cache copy is removed at the end unless KEEP_CACHE=1, since
# whale is shared (17 GB).
set -u
VERSION=${1:?usage: whale-suite.sh VERSION}
CLONE=$(pwd)
RUN=${RUN:-$HOME/lead-run-$VERSION}
CACHE=${CACHE:-$HOME/lead-cache}
LANES=${LANES:-/data/seats/dna-cache}
SHARDS=4

[ -f "$CLONE/pyproject.toml" ] && [ -d "$CLONE/tests" ] || { echo "run from the suite clone's root"; exit 2; }
mkdir -p "$RUN" "$CACHE"
rm -f "$RUN"/*.rc "$RUN"/result "$RUN"/rerun.*
trees=$(git -C "$CLONE" rev-parse HEAD:src HEAD:tests HEAD:pyproject.toml HEAD:uv.lock | tr '\n' ' ')
echo "suite $VERSION on $(git -C "$CLONE" rev-parse --short HEAD), $(date -u +%FT%TZ)"

nice -n 18 uv sync -q --group dev --extra server --extra compat || { echo "uv sync failed"; exit 3; }

for d in "$LANES"/*; do
  case "$(basename "$d")" in alphagenome_avi|opentargets|*.pre-*) continue ;; esac
  nice -n 18 rsync -a --delete "$d" "$CACHE"/ || { echo "copy failed: $d"; exit 4; }
done
echo "lanes copied: $(du -sh "$CACHE" | cut -f1)"

uv run --no-sync ruff check . > "$RUN/ruff.log" 2>&1 || { tail -n 20 "$RUN/ruff.log"; echo "red $trees" > "$RUN/result"; exit 1; }

ls tests/test_*.py | sort > "$RUN/tests.txt"
i=0
while [ $i -lt $SHARDS ]; do
  files=$(awk -v s=$i -v n=$SHARDS 'NR % n == s' "$RUN/tests.txt" | tr '\n' ' ')
  mkdir -p "$RUN/db$i"
  # shellcheck disable=SC2086
  ( REGISTRY_DB_PATH="$RUN/db$i/registry.db" JUST_DNA_PIPELINES_CACHE_DIR="$CACHE" nice -n 18 \
      uv run --no-sync pytest -q -rfE -p no:cacheprovider --basetemp="$RUN/bt$i" $files > "$RUN/$i.log" 2>&1
    echo $? > "$RUN/$i.rc" ) &
  i=$((i + 1))
done
n=0
while [ "$(ls "$RUN"/*.rc 2>/dev/null | wc -l)" -lt $SHARDS ]; do
  sleep 60; n=$((n + 1))
  [ $((n % 5)) -eq 0 ] && echo "$n min, $(ls "$RUN"/*.rc 2>/dev/null | wc -l) of $SHARDS shards done"
done
for i in $(seq 0 $((SHARDS - 1))); do echo "shard $i: rc $(cat "$RUN/$i.rc"), $(tail -n 1 "$RUN/$i.log")"; done

# rc 1 is "tests failed"; anything else (collection, usage, internal error) is red without a rerun.
verdict=green
for i in $(seq 0 $((SHARDS - 1))); do
  case "$(cat "$RUN/$i.rc")" in 0) ;; 1) ;; *) verdict=red ;; esac
done
grep -h -E '^(FAILED|ERROR) ' "$RUN"/[0-9]*.log | sed -E 's/^(FAILED|ERROR) //; s/ - .*$//' | sort -u > "$RUN/failed.txt"
# A shard that failed with no test named (a fixture at session scope, say) has nothing to rerun: red.
for i in $(seq 0 $((SHARDS - 1))); do
  [ "$(cat "$RUN/$i.rc")" = 1 ] && [ ! -s "$RUN/failed.txt" ] && verdict=red
done
flaky=""
if [ $verdict = green ] && [ -s "$RUN/failed.txt" ]; then
  echo "rerunning alone: $(wc -l < "$RUN/failed.txt") failed test(s)"
  while read -r node; do
    if REGISTRY_DB_PATH="$RUN/db0/registry.db" JUST_DNA_PIPELINES_CACHE_DIR="$CACHE" nice -n 18 \
        uv run --no-sync pytest -q -p no:cacheprovider --basetemp="$RUN/btr" "$node" >> "$RUN/rerun.log" 2>&1; then
      flaky="$flaky $node"
    else
      verdict=red; echo "failed again alone: $node"
    fi
  done < "$RUN/failed.txt"
fi
[ -n "$flaky" ] && echo "flaky (failed in a shard, passed alone):$flaky"
echo "$verdict $trees" > "$RUN/result"
[ -n "$flaky" ] && echo "flaky$flaky" >> "$RUN/result"
[ "${KEEP_CACHE:-0}" = 1 ] || rm -rf "$CACHE"
rm -rf "$RUN"/bt[0-9] "$RUN"/btr
echo "result: $verdict"
[ $verdict = green ]
