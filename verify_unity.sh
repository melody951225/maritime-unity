#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p .work
export SEA_PORT=18765
python3 server.py --port "$SEA_PORT" >.work/server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
timeout 90s xvfb-run -a env LIBGL_ALWAYS_SOFTWARE=1 "${UNITY_EDITOR:-$HOME/.local/bin/unity-editor}" -batchmode -force-glcore -projectPath "$PWD/unity" -executeMethod Verify.Run -logFile "$PWD/.work/check.log"
grep SEA_CHECK .work/check.log
