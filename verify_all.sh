#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p .work
python3 -m unittest discover -s tests -q
bash sitl.sh >.work/sitl.log 2>&1 &
px=$!
trap 'kill "$px" 2>/dev/null || true' EXIT
SEA_MAVLINK=1 bash verify_unity.sh
kill -0 "$px"
python3 vision.py
