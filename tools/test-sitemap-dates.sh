#!/usr/bin/env bash
# test-sitemap-dates.sh: the sitemap's lastmod dates come from this repository's own history only, so the public
# export (its own commits, made on other days in UTC) finds the committed sitemap.xml up to date.
#   tools/test-sitemap-dates.sh [--repo PATH]    (PATH: the product checkout, as for tools/build.py)
# 1. "export": the committed tree, with this checkout's tools/build.py, in a scratch git repository of two commits
#    dated a later day in UTC: tools/build.py --check must not list sitemap.xml (it keeps the committed dates).
# 2. "clone": a clone of this repository, with this checkout's tools/build.py: the same check (dates from history).
# Exit: 0 pass; 1 fail; 2 setup error.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
WEB=$(cd "$HERE/.." && pwd)
REPO_ARGS=()
if [ "${1:-}" = --repo ]; then
  [ -d "${2:-}" ] || { echo "test-sitemap-dates: --repo needs a folder" >&2; exit 2; }
  REPO_ARGS=(--repo "$(cd "$2" && pwd)")
fi
T=$(mktemp -d "${TMPDIR:-/tmp}/omk-sitemap-dates.XXXXXX") || exit 2
trap 'rm -rf "$T"' EXIT
fail=0

check() { # NAME DIR: build.py --check in DIR must report and must not list sitemap.xml
  local out
  out=$(cd "$2" && python3 tools/build.py --check ${REPO_ARGS[@]+"${REPO_ARGS[@]}"} 2>&1) || true
  if ! grep -q -E '^(up to date|out of date: )' <<<"$out"; then
    echo "FAIL $1: build.py --check gave no verdict: $(tail -n 2 <<<"$out")"; fail=1
  elif grep -q -E '^out of date: .*sitemap\.xml' <<<"$out"; then
    echo "FAIL $1: $(grep -E '^out of date: ' <<<"$out")"; fail=1
  else
    echo "ok   $1: sitemap.xml up to date"
  fi
}

g() { git -C "$T/export" -c user.name=test -c user.email=test@example.invalid -c commit.gpgsign=false \
  -c core.hooksPath=/dev/null "$@"; }
mkdir "$T/export"
git -C "$WEB" archive HEAD | tar -x -f - -C "$T/export" || exit 2
cp "$WEB/tools/build.py" "$T/export/tools/build.py"
g init -q && g add -A -f . || exit 2
GIT_AUTHOR_DATE=2031-03-04T01:00:00+0000 GIT_COMMITTER_DATE=2031-03-04T01:00:00+0000 g commit -q -m one || exit 2
echo two >"$T/export/.second"
g add -f .second || exit 2
GIT_AUTHOR_DATE=2031-03-04T02:00:00+0000 GIT_COMMITTER_DATE=2031-03-04T02:00:00+0000 g commit -q -m two || exit 2
check export "$T/export"

git clone -q "$WEB" "$T/clone" || exit 2
cp "$WEB/tools/build.py" "$T/clone/tools/build.py"
check clone "$T/clone"

[ "$fail" = 0 ] && echo "test-sitemap-dates: ok" || echo "test-sitemap-dates: FAILED"
exit "$fail"
