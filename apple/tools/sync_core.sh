#!/bin/zsh
# Copy the shared TG-ASCII core (tg_ascii package) from the desktop repository
# at a fixed git ref, so mobile builds use exactly the tested desktop code.
# Also writes the publisher's app credentials (never printed, never committed).
set -euo pipefail
here=${0:A:h:h}
desktop=${TG_ASCII_DESKTOP:-$here/../desktop}
[[ -d "$desktop" ]] || desktop=${TG_ASCII_DESKTOP:-$here/../escritorio}
ref=${TG_ASCII_CORE_REF:-aedf198e099bc4ee19568fcc9dc775fe3d33db4e}
# Stage both packages first. Even a bad revision must leave the working pair intact.
mkdir -p "$here/build"
stage=$(mktemp -d "$here/build/.sync-core.XXXXXXXX")
trap 'if [[ ! -e "$stage/backup" ]]; then rm -rf -- "$stage"; fi' EXIT
repository=$(git -C "$desktop" rev-parse --show-toplevel)
git -C "$repository" archive "$ref" tg_ascii | tar -x -C "$stage"
git -C "$desktop" rev-parse --short "$ref" > "$stage/tg_ascii/CORE_REVISION"
# Tk modules cannot run on Android, iOS or the watches: leave them out (3.0.0.2).
/usr/bin/python3 "$here/tools/prune_core.py" "$stage/tg_ascii"
umask 077
/usr/bin/python3 - "$stage/tg_ascii/_app_credentials.py" <<'PY'
import json, os, pathlib, sys
identity = os.environ.get('TELEGRAPH_API_CONFIG') or pathlib.Path.home() / '.tg-ascii-lite' / 'api.json'
data = json.loads(pathlib.Path(identity).expanduser().read_text())
api_id, api_hash = int(data['id']), str(data['hash'])
if api_id <= 0 or len(api_hash) != 32:
    raise SystemExit('Invalid application configuration')
pathlib.Path(sys.argv[1]).write_text(f'API_ID = {api_id}\nAPI_HASH = {api_hash!r}\n')
PY
# PyTgCalls 3.0.0 (LGPL-3.0, pure Python) for group calls and conferences, the
# exact copy the desktop build tests. Its native engine (ntgcalls) has no
# Android wheel: tg_ascii_mobile.ntgcalls_android provides it from the AAR.
venv=${TG_ASCII_DESKTOP_PYTHON:-$desktop/.build-macos/bin/python}
# Isolate imports from PYTHONPATH, which can include the mobile destination.
"$venv" -I - "$here/src/pytgcalls" "$stage" <<'PY'
import importlib.metadata as metadata, pathlib, shutil, sys
dist = metadata.distribution('py-tgcalls')
if dist.version != '3.0.0':
    raise SystemExit('py-tgcalls 3.0.0 is required')
source = pathlib.Path(dist.locate_file('pytgcalls')).resolve()
target = pathlib.Path(sys.argv[1])
if not (source / '__init__.py').is_file() or source == target.resolve():
    raise SystemExit('Expected an independent py-tgcalls installation')
licence = next(path for path in dist.files if path.name == 'LICENSE')
stage = pathlib.Path(sys.argv[2])
shutil.copytree(source, stage / 'pytgcalls', ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
shutil.copyfile(licence.locate(), stage / 'pytgcalls' / 'LICENSE')
if not (stage / 'tg_ascii' / '__init__.py').is_file():
    raise SystemExit('Incomplete shared core')
# Keep backups available if a filesystem error prevents rollback itself.
backup = stage / 'backup'
backup.mkdir()
moves = []
try:
    for name in ('tg_ascii', 'pytgcalls'):
        live = target.parent / name
        if live.exists() or live.is_symlink():
            live.rename(backup / name)
            moves.append((backup / name, live))
        (stage / name).rename(live)
        moves.append((live, stage / name))
except BaseException:
    for new, old in reversed(moves):
        new.rename(old)
    backup.rmdir()
    raise
shutil.rmtree(backup)
PY
echo "core $ref @ $(cat "$here/src/tg_ascii/CORE_REVISION") synced"
