"""Local file adapter for Unity Scenario Studio. No server or network writes."""
import itertools
import json
import os
import sys
import tempfile

import scenario
from simulation import Simulation

FIELDS = ("id", "ned", "heading", "speed", "pitch", "roll", "path_ne", "control", "sensors")
ENV = dict(wind_speed=0, wind_direction=0, wave_height=0, current_speed=0,
           current_direction=0, visibility=565,temperature_c=10,salinity_ppt=35,ph=8)


def unpack(raw, name):
    # Preserve omitted profile defaults as references across edit/save.
    entries = []
    for original in raw["entities"]:
        item = original.copy()
        base = {k: item.pop(k) for k in FIELDS if k in item}
        base["kind"] = item.pop("kind", None)
        base["platform"] = item.pop("platform", None)
        base["inherit"] = "sensors" not in original
        base.setdefault("control", "route" if base.get("path_ne") else "manual")
        entries.append(dict(**base, options=json.dumps(item, indent=2)))
    return dict(origin=raw.get("origin",[30,120]),depth=raw["depth"], seed=raw.get("seed", 42),
                terrain=raw.get("terrain", name if name in scenario.TERRAINS else "offshore"),
                prefab=raw.get("prefab", ""), environment={**ENV, **raw.get("environment", {})},
                entities=entries)


def pack(draft):
    raw = {k: draft[k] for k in ("depth", "terrain", "seed", "environment")}
    raw["origin"]=draft.get("origin",[30,120])
    if draft.get("prefab"):
        raw["prefab"] = draft["prefab"]
    raw["entities"] = []
    for entry in draft["entities"]:
        options = scenario.record(json.loads(entry["options"]))
        if options.keys() & (set(FIELDS) | {"kind", "platform"}):
            raise ValueError("duplicate editor field in resource settings")
        if entry.get("platform"):
            options["platform"] = entry["platform"]
        else:
            options["kind"] = entry.get("kind") or "obstacle"
        if entry.get("inherit"):
            entry = {k:v for k,v in entry.items() if k!="sensors"}
        raw["entities"].append({**options, **{k: entry[k] for k in FIELDS if k in entry}})
    return raw


def check(name, raw):
    sim = Simulation(name, raw=raw)
    for a,b in itertools.combinations(sim.entities.values(),2):
        if a.kind == b.kind == "obstacle":
            continue
        if a.shape.gap(b.shape, a.shape.center-b.shape.center) < -1e-6:
            raise ValueError(f"initial overlap: {a.id} / {b.id}")
    return sim


def save(name, raw, root=scenario.WORLDS):
    path = root / (scenario.identifier(name)+".json")
    check(name, raw)
    data = json.dumps(raw, indent=2, allow_nan=False)+"\n"
    with tempfile.NamedTemporaryFile(dir=root, delete=False, mode="w") as f:
        try:
            f.write(data)
            os.fchmod(f.fileno(), path.stat().st_mode & 0o777 if path.exists() else 0o644)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, path)
        finally:
            if os.path.exists(f.name):
                os.unlink(f.name)


if __name__ == "__main__":
    try:
        op, name = sys.argv[1:]
        path = scenario.WORLDS / (scenario.identifier(name)+".json")
        if op == "open":
            raw = scenario.read(path)
            check(name, raw)
            print(json.dumps(unpack(raw, name)))
        elif op == "save":
            save(name, pack(json.load(sys.stdin)))
            print("Saved "+name)
        elif op == "check":
            check(name, pack(json.load(sys.stdin)))
            print("Valid configuration and clear initial positions")
        else:
            raise ValueError("unknown operation")
    except Exception as exc:
        sys.exit(str(exc))
