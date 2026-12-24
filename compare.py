"""Compare NED trajectories recorded together, with explicit reference offsets."""
import argparse
import json
import numpy as np


def evaluate(stream, vehicle, system, offset):
    residuals, times, ages = [], [], []
    for line in stream:
        state = json.loads(line)
        if state["paused"]:
            continue
        target = next((o for o in state["entities"] if o["id"] == vehicle), None)
        track = next((t for t in state["telemetry"] if t["system"] == system), None)
        if target and track and track["age"] <= .5:
            residuals.append(np.array(track["ned"])+offset-target["ned"])
            ages.append(track["age"])
            times.append(state["elapsed"])
    if len(residuals)<2:
        raise ValueError("need at least two matched observations")
    errors = np.linalg.norm(residuals,axis=1)
    return dict(samples=len(errors), span_s=times[-1]-times[0],
                position_rmse_m=float(np.sqrt(np.mean(errors**2))),
                position_p95_m=float(np.percentile(errors,95)),
                receive_age_p95_s=float(np.percentile(ages,95)))


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("file")
    parser.add_argument("--vehicle",required=True)
    parser.add_argument("--system",type=int,default=1)
    parser.add_argument("--offset",nargs=3,type=float,default=[0,0,0])
    args=parser.parse_args()
    with open(args.file) as stream:
        print(json.dumps(evaluate(stream,args.vehicle,args.system,args.offset),indent=2))
