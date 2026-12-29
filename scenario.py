"""Resolve local resource references before constructing a live simulation."""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent
WORLDS = BASE / "worlds"
PLATFORMS = BASE / "platforms"
KINDS = {"USV", "UAV", "UUV"}
DEVICES = {"gps", "imu", "radar", "sonar", "dvl", "lidar", "sidescan"}
TERRAINS = ("harbor", "offshore", "islands", "underwater", "custom")
DEFAULTS = {"USV": "usv/monohull_01", "UAV": "uav/quadrotor_01", "UUV": "uuv/torpedo_01"}


def number(x, low, high):
    if type(x) not in (float, int) or not low <= x <= high:
        raise ValueError(f"expected number in [{low},{high}]")
    return float(x)


def vector(a, size=3, low=-10000, high=10000):
    if not isinstance(a, list) or len(a) != size:
        raise ValueError(f"expected {size} coordinates")
    return [number(x, low, high) for x in a]


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch('[a-zA-Z0-9_-]{1,48}', value):
        raise ValueError(f"invalid identifier: {value!r}")
    return value


def resource(value):
    if not isinstance(value, str) or len(value) > 160:
        raise ValueError("invalid resource path")
    return "/".join(identifier(part) for part in value.split("/"))


def record(value):
    if not isinstance(value, dict):
        raise ValueError("expected JSON object")
    return value


def read(path):
    return record(json.loads(path.read_text(encoding="utf-8-sig")))


def catalog(root=WORLDS):
    return sorted(p.stem for p in root.glob("*.json")
                  if re.fullmatch('[a-zA-Z0-9_-]{1,48}', p.stem) and p.is_file())


def profile(key):
    path = (PLATFORMS / (resource(key) + ".json")).resolve()
    if not path.is_relative_to(PLATFORMS) or not path.is_file():
        raise ValueError(f"unknown platform {key}")
    p = read(path)
    if p["kind"] not in KINDS or not key.startswith(p["kind"].lower()+"/"):
        raise ValueError("inconsistent platform type")
    return p


def dynamics(p):
    kind = p["kind"]
    if kind not in KINDS:
        return
    phys = record(p["physics"])
    number(phys["mass"], .1, 1e7)
    g = record(p["geometry"])
    for name in ("length", "width", "height"):
        number(g[name], .01, 1000)
    d = record(p["dynamics"])
    if kind == "USV":
        if d["type"] != "fossen_6dof":
            raise ValueError("USV requires fossen_6dof")
        number(g["draft"], .01, g["height"])
        vector(phys["inertia"], 3, .001, 1e10)
        vector(phys["center_of_gravity"])
        act = record(p["actuators"])
        if act.get("type")!="dual_thruster":
            raise ValueError("expected dual_thruster")
        number(act["max_thrust"], .1, 1e7)
        number(act["spacing"], .01, g["width"])
        for k in ("linear_damping", "quadratic_damping", "added_mass"):
            if k in d:
                vector(d[k], 6, 0, 1e8)
    elif kind=="UAV" and d.get("type")=="multirotor_6dof":
        vector(phys["inertia"],3,.000001,100)
        vector(d["linear_drag"],3,0,100)
        vector(d["velocity_ki"],3,0,100)
        vector(d["velocity_kp"],3,.001,100)
        for k in ("max_thrust","arm_length","max_tilt_deg","max_speed","max_vertical_speed","max_yaw_rate_deg","attitude_time_constant"):
            number(d[k],.001,1000)
    elif kind=="UUV" and d.get("type")=="fossen_6dof":
        vector(phys["inertia"],3,.000001,100)
        for k in ("linear_damping","quadratic_damping","added_mass"):
            vector(d[k],6,0,1e5)
        for k in ("max_thruster_force","max_yaw_moment","buoyancy_newtons","max_speed","max_vertical_speed","max_yaw_rate_deg"):
            number(d[k],.001,1e5)

        vector(d["velocity_kp"],3,.001,100)
    elif d.get("type")=="reduced_"+kind.lower():
        for k in ("acceleration","yaw_rate","drag"):
            number(d[k],.0001,1000)
    else:
        raise ValueError("unsupported dynamics model")


def geometry(c):
    c = record(c)
    result = {"type": c["type"], "offset": vector(c.get("offset", [0, 0, 0]))}
    if c["type"] == "box":
        for key in ("length", "width", "height"):
            result[key] = number(c[key], .01, 10000)
    elif c["type"] in ("sphere", "cylinder"):
        result["radius"] = number(c["radius"], .01, 5000)
        if c["type"] == "cylinder":
            result["height"] = number(c["height"], .01, 10000)
    else:
        raise ValueError("unknown collision shape")
    return result


def mounts(items, cameras=False):
    seen = set()
    out = []
    if not isinstance(items, list):
        raise ValueError("expected mounts array")
    for m in items:
        name = identifier(record(m)["name"])
        if name in seen or (not cameras and name not in DEVICES):
            raise ValueError(f"unknown or duplicate mount {name}")
        seen.add(name)
        mount = dict(name=name, offset=vector(m.get("offset", [0, 0, 0])),
                     rpy_deg=vector(m.get("rpy_deg", [0, 0, 0]), 3, -360, 360))
        if cameras:
            mount["fov"] = number(m.get("fov", 60), 5, 160)
        elif name in ("lidar", "radar", "sonar", "sidescan"):
            mount["range"] = number(m.get("range", {"lidar":150,"sonar":200,"radar":5000,"sidescan":45}[name]), 1, 10000)
            mount["fov"] = number(m.get("fov", 130 if name=="sonar" else 360), 1, 360)
            if name=="radar":
                mount["rpm"]=number(m.get("rpm",24),3,60)
                mount["frequency_hz"]=number(m.get("frequency_hz",9.4e9),1e8,1e11)
            elif name in ("sonar","sidescan"):
                mount["frequency_hz"]=number(m.get("frequency_hz",150000 if name=="sonar" else 600000),1000,1e6)
            if name=="lidar":
                beams = m.get("beams",180)
                if type(beams) is not int or not 4 <= beams <= 720:
                    raise ValueError("lidar beams must be 4..720")
                mount["beams"] = beams
        out.append(mount)
    return out


def resolve(item):
    identifier(record(item)["id"])
    allowed = {"id","kind","platform","model","ned","roll","pitch","heading","speed","embedded",
               "collision","radius","geometry","physics","dynamics","actuators","perception",
               "sensors","mounts","cameras","path_ne","control"}
    if item.keys()-allowed:
        raise ValueError(f"unknown entity fields: {sorted(item.keys()-allowed)}")
    key = item.get("platform", "")
    kind = item.get("kind")
    p = profile(key) if key else profile(DEFAULTS[kind]) if kind in KINDS else {}
    if p and "kind" in item and kind != p["kind"]:
        raise ValueError("kind conflicts with platform")
    if not p and kind not in ("target", "obstacle"):
        raise ValueError("unknown kind")
    for k, v in item.items():
        if k in ("geometry", "physics", "actuators", "dynamics", "perception"):
            p[k] = {**p.get(k, {}), **record(v)}
        else:
            p[k] = v
    kind = p["kind"]
    p["ned"] = vector(p["ned"],3,-1e6,1e6)
    dynamics(p)
    p["model"] = resource(p.get("model", kind))
    g = p.get("geometry")
    if "collision" in item and "radius" in item:
        raise ValueError("choose collision or legacy radius")
    if "collision" in item:
        c = item["collision"]
    elif "radius" in item or (not key and "geometry" not in item):
        c = dict(type="sphere", radius=item.get("radius", 2))
    elif "collision" in p:
        c = p["collision"]
    else:
        c = dict(type="box", **{k:g[k] for k in ("length","width","height")})
        if kind=="USV":
            c["offset"] = [0,0,g["draft"]-g["height"]/2]
    p["collision"] = geometry(c)
    defaults = dict(material="steel", radar_visible=True, sonar_visible=True, lidar_visible=True,
                    rcs=10, reflectivity=.8)
    perception = record(p.get("perception", {}))
    if perception.keys()-defaults.keys():
        raise ValueError("unknown perception field")
    defaults.update(perception)
    identifier(defaults["material"])
    number(defaults["rcs"], 0, 1e6)
    number(defaults["reflectivity"], 0, 1)
    if any(type(v) is not bool for k,v in defaults.items() if k.endswith("_visible")):
        raise ValueError("visibility flags must be booleans")
    p["perception"] = defaults
    sensors = p.get("sensors", []) if key else item.get("sensors", [])
    if not isinstance(sensors, list) or any(s not in DEVICES for s in sensors) or len(set(sensors))!=len(sensors):
        raise ValueError("invalid or duplicate sensor")
    if kind not in KINDS and sensors:
        raise ValueError("invalid sensor assignment")
    p["sensors"] = sensors
    by_name = {m["name"]:m for m in mounts(p.get("mounts", []) if key else item.get("mounts", []))}
    p["mounts"] = mounts([by_name.get(s,dict(name=s)) for s in sensors])
    fallback = [dict(name="front", offset=[3,0,-4], rpy_deg=[0,-8,0])] if kind in KINDS else []
    p["cameras"] = mounts(p.get("cameras",fallback) if key else item.get("cameras",fallback), True)
    if kind in KINDS and not p["cameras"]:
        raise ValueError("at least one RGB camera required")
    p["roll"] = number(p.get("roll",0),-180,180)
    p["pitch"] = number(p.get("pitch",0),-89,89)
    points = p.get("path_ne", [])
    if not isinstance(points,list) or len(points)%2 or (kind=="obstacle" and points):
        raise ValueError("path_ne must contain N,E pairs for a moving entity")
    p["path_ne"] = vector(points,len(points))
    mode = p.get("control","route" if points else "manual")
    if mode not in ("manual","route") or (mode=="route" and not points):
        raise ValueError("route control requires waypoints")
    p["control"] = mode
    if type(p.get("embedded",False)) is not bool or (p.get("embedded") and kind!="obstacle"):
        raise ValueError("only static world proxies can be embedded")
    return p


def prepare(spec, world):
    record(spec)
    unknown = spec.keys()-{"depth","seed","terrain","prefab","environment","entities","origin"}
    if unknown:
        raise ValueError(f"unknown scene fields: {sorted(unknown)}")
    depth = number(spec["depth"], 1, 11000)
    origin=vector(spec.get("origin",[30,120]),2,-180,180)
    number(origin[0],-90,90)
    seed = spec.get("seed", 42)
    if type(seed)!=int or not 0<=seed<=2147483647:
        raise ValueError("invalid seed")
    terrain = spec.get("terrain",world if world in TERRAINS else "offshore")
    if terrain not in TERRAINS:
        raise ValueError("unknown terrain")
    prefab = resource(spec.get("prefab") or world)
    items = spec["entities"]
    if not isinstance(items,list) or not items:
        raise ValueError("empty world")
    entities = {}
    for index, item in enumerate(items):
        try:
            p = resolve(item)
            if p["id"] in entities:
                raise ValueError("duplicate id")
            entities[p["id"]] = p
        except (ValueError, TypeError, KeyError, OSError) as e:
            raise ValueError(f"object {index+1}: {e}") from e
    return dict(terrain=terrain,prefab=prefab,seed=seed,depth=depth,origin=origin,
                environment=spec.get("environment",{}),entities=list(entities.values()))
