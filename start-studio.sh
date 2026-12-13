#!/usr/bin/env bash
# Linux, Python 3.11–3.13, Node 22.12+, Blender 5.2, FFmpeg and FFprobe.
set -euo pipefail
cd "$(dirname "$0")"
mkdir -p temp tools/studio
export TMPDIR="$PWD/temp" PIP_CACHE_DIR="$PWD/temp/studio-pip" npm_config_cache="$PWD/temp/studio-npm"
export BLENDER_USER_RESOURCES="${BLENDER_USER_RESOURCES:-$PWD/temp/studio-blender}"
python_bin=tools/studio/venv/bin/python
stamp=tools/studio/built-linux
deps=tools/studio/venv/installed
if [[ ! -x "$python_bin" ]]; then
    python3 -m venv tools/studio/venv
fi
if [[ ! -f "$deps" || studio/requirements.txt -nt "$deps" ]]; then
    "$python_bin" -m pip install --only-binary=:all: -r studio/requirements.txt
    touch "$deps"
fi
if [[ ! -f "$stamp" || ! -f studio/ui/dist/index.html || -n "$(find studio/ui/{src,public,package*.json,tsconfig.json,index.html} -newer "$stamp" -print -quit)" ]]; then
    npm --prefix studio/ui ci --include=dev --no-audit --no-fund
    npm --prefix studio/ui run build
    touch "$stamp"
fi
exec "$python_bin" -B -m studio "$@"
