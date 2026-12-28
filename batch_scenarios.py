"""Repeat saved experiments in headless mode, recording replayable 10 Hz states."""
import argparse
import json
from pathlib import Path
from datetime import datetime
from server import encode
from simulation import HZ
import scenario
import studio


def run(world, seed, ticks, folder):
    raw = scenario.read(scenario.WORLDS / (scenario.identifier(world)+".json"))
    if seed is not None:
        raw["seed"] = seed
    sim = studio.check(world, raw)
    stem = folder / f"{world}-{sim.spec['seed']}"
    with stem.with_suffix(".json").open("x") as meta:
        json.dump(dict(scene=raw, resolved=sim.spec, ticks=ticks), meta, indent=2)
    with stem.with_suffix(".jsonl").open("xb") as log:
        for _ in range(ticks):
            sim.step()
            if sim.tick % 5 == 0 or sim.tick == ticks:
                log.write(encode(dict(sim.frame(), elapsed=sim.tick/HZ)))
    return stem.with_suffix(".jsonl")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worlds", nargs="+")
    parser.add_argument("--seeds", type=int, nargs="+", default=[None])
    parser.add_argument("--seconds", type=int, default=30)
    args = parser.parse_args()
    if args.seconds < 1:
        parser.error("seconds must be positive")
    folder = scenario.BASE / ".work" / datetime.now().strftime("batch-%Y%m%d-%H%M%S-%f")
    folder.mkdir(parents=True)
    for world in args.worlds:
        for seed in args.seeds:
            print(run(world, seed, args.seconds*HZ, folder))
