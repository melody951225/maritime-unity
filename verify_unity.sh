#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p .work
source ./gpu.sh
export SEA_PORT=18765
export RUNFILE="$PWD/.work/verification-$(date +%s).jsonl"
python3 server.py --record "$RUNFILE" ${SEA_MAVLINK:+--mavlink 14540} --port "$SEA_PORT" >.work/server.log 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
display=(xvfb-run -a env LIBGL_ALWAYS_SOFTWARE=1)
if [[ -n "${DISPLAY:-}" && "${__NV_PRIME_RENDER_OFFLOAD:-}" == 1 ]]; then display=(); fi
timeout 90s "${display[@]}" "${UNITY_EDITOR:-$HOME/.local/bin/unity-editor}" -batchmode -force-glcore -projectPath "$PWD/unity" -executeMethod Verify.Run -logFile "$PWD/.work/check.log"
if [ -n "${SEA_MAVLINK:-}" ]; then python3 compare.py "$RUNFILE" --vehicle air; fi
grep SEA_CHECK .work/check.log
