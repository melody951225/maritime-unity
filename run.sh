#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p .work
source ./gpu.sh
python3 server.py --record ".work/session-$(date +%s).jsonl" "$@" &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
sleep 1
kill -0 "$server"
"${UNITY_EDITOR:-$HOME/.local/bin/unity-editor}" -projectPath "$PWD/unity"
