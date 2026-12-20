#!/bin/sh
# Runs the mobile tests with the Telethon the apps ship (the commit pinned in pyproject.toml), not
# whatever the shared venv has: Telethon from PyPI lacks newer layers (news feed) and those tests
# would fail for the wrong reason. The pinned package goes in build/test-packages (not committed).
#   tools/run_tests.sh [unittest arguments]   (default: discover -s tests)
set -e
here=$(cd "$(dirname "$0")/.." && pwd)
# PYTHON and CORE override the Briefcase venv and the core checkout that sit next to this one.
# A separate git worktree looks next to its main checkout instead.
main=$here
common=$(git -C "$here" rev-parse --path-format=absolute --git-common-dir 2>/dev/null || true)
if [ ! -e "$here/../beeware-venv" ] && [ -n "$common" ]; then main=$(dirname "$common"); fi
python=${PYTHON:-$main/../beeware-venv/bin/python}
core=${CORE:-$main/../../nucleo-5.2.1}
packages="$here/build/test-packages"
pinned=$(sed -n 's/^requires = \["\(Telethon @ [^"]*\)".*/\1/p' "$here/pyproject.toml" | head -1)
profiles=$(sed -n 's/^requires = .*"\(langdetect @ [^"]*\)".*/\1/p' "$here/pyproject.toml" | head -1)
hash=${pinned##*sha256=}
if ! grep -qs "$hash" "$packages"/[Tt]elethon-*.dist-info/direct_url.json; then
  rm -rf "$packages"
  "$python" -m pip install --quiet --no-deps --target "$packages" "$pinned"
fi
if ! grep -qs "${profiles##*sha256=}" "$packages"/langdetect-*.dist-info/direct_url.json; then
  "$python" -m pip install --quiet --upgrade --target "$packages" "$profiles"
fi
cd "$here"
if [ $# -eq 0 ]; then set -- discover -s tests; fi
PYTHONPATH="$packages:src:$core" exec "$python" -m unittest "$@"
