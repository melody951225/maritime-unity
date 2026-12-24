"""Inspect Unity RGB/range captures with local weights."""
import argparse
import json
from pathlib import Path
import numpy as np
from ultralytics import YOLO

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--weights", default="../weights/yolov8n_maritime.pt")
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--folder", type=Path, default=Path(".work/images"))
    args = parser.parse_args()
    model = YOLO(args.weights, task="detect")
    for path in args.folder.glob("*.png"):
        depth = np.fromfile(path.with_suffix(".f32"), dtype="<f4").reshape(90, 160)
        state = json.loads(path.with_suffix(".json").read_text())
        result = model.predict(str(path), device=args.device, verbose=False)[0]
        summary = dict(tick=state["tick"], valid_ranges=int((depth>0).sum()),
                       boxes=result.boxes.data.cpu().tolist(), inference_ms=result.speed["inference"])
        path.with_suffix(".detections.json").write_text(json.dumps(summary))
        print(path, summary)
