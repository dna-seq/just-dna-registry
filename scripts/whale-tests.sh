#!/bin/sh
# Selected tests on whale, from this working tree, uncommitted edits included. The whole suite is whale-suite.sh.
#
#   sh scripts/whale-tests.sh tests/test_upgrade.py tests/test_ui.py
#
# The tests are dealt into 24 parts, 8 at a time at nice 18. It uses the last full suite's environment
# (whale-suite.sh leaves it at that release's upstream versions; `VENV=` for another), and the preview's lanes and format
# checkout (paths on whale, set below). Compare `collected` with
# the counts under it: a part whose last line is no result is printed as `NO RESULT` (its log says whether it passed).
set -e
W=$(git rev-parse --show-toplevel)
R=lead-dev-$(date +%s)-$$
rsync -a --delete --exclude=.git --exclude=.venv --exclude=node_modules --exclude=__pycache__ --exclude=/data "$W/" whale-seats:$R/
cat <<'IN' | ssh whale-seats "R=$R FILES='$*' VENV=${VENV:-} CACHE=${CACHE:-} FORMAT=${FORMAT:-} sh -s"
cd ~/$R; VENV=${VENV:-$HOME/lead-suite/.venv}; CACHE=${CACHE:-$HOME/lead-preview-cache}; FORMAT=${FORMAT:-$HOME/lead-preview-format}
export PYTHONPATH=src JUST_DNA_PIPELINES_CACHE_DIR=$CACHE JUST_DNA_FORMAT_CHECKOUT=$FORMAT
export REGISTRY_TEST_WORKERS=8  # the -P below: tests/thread_cap.py divides the physical cores by it
export PY=$VENV/bin/python O=$HOME/$R/.out; mkdir -p $O
$PY -m pytest -q --collect-only -p no:cacheprovider $FILES 2>$O/collect.err | grep '::' > $O/ids || { echo "collection failed"; tail -20 $O/collect.err; $PY -m pytest -q --collect-only $FILES | tail -20; exit 1; }
total=$(wc -l < $O/ids)
split -d -a 3 -n r/24 $O/ids $O/chunk.
ls $O/chunk.* | xargs -P 8 -n 1 sh -c '[ -s "$1" ] || exit 0; d=$1.d; mkdir -p $d; REGISTRY_DB_PATH=$d/registry.db nice -n 18 $PY -m pytest -q -rfE --tb=short -p no:cacheprovider --basetemp=$d/bt "@$1" > $1.log 2>&1' sh || true
echo "collected $total"; cat $O/chunk.*.log | grep -aE "^(FAILED|ERROR|E  )" | head -40
grep -ahE '^[0-9]+ (passed|failed|skipped|error)' $O/chunk.*.log | grep -aoE "[0-9]+ (passed|failed|skipped|error|errors)" | awk '{a[$2]+=$1} END{for(k in a) print a[k], k}'
for l in $O/chunk.???; do [ -s $l ] || continue; tail -20 $l.log | grep -aqE 'passed|failed|skipped' || { echo "NO RESULT: $l"; cat $l; tail -15 $l.log; }; done
rm -rf ~/$R
IN
