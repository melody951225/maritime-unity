#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p .work/edge/examples
cp vision.py .work/edge/
cp ../weights/yolov8n_maritime.pt .work/edge/
cp validation/harbor-* .work/edge/examples/
cat >.work/edge/run.sh <<'RUN'
#!/bin/bash
set -eu
cd "$(dirname "$0")"
python3 vision.py --weights yolov8n_maritime.pt --folder examples --device "${DEVICE:-0}"
RUN
tar czf .work/edge.tar.gz -C .work edge
