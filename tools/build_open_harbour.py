"""Helsinki Kaisaniemenlahti / Hakaniemi. Input © OpenStreetMap contributors, ODbL."""

from pathlib import Path
from itertools import groupby
import json, math
import osmium
from shapely import Polygon, LineString, box, constrained_delaunay_triangles
from shapely.geometry.polygon import orient
from mesh_io import save

root = Path(__file__).resolve().parents[1]
area = box(-235, -210, 225, 85)
parts = []
world = {
    "terrain": "custom",
    "prefab": "HelsinkiHarbor",
    "depth": 24,
    "seed": 2026,
    "environment": {
        "visibility": 550,
        "wave_height": 0.15,
        "temperature_c": 12,
        "salinity_ppt": 5,
        "ph": 8,
    },
    "entities": [
        {
            "id": "wamv",
            "platform": "usv/wamv_01",
            "ned": [-85, -42, 0],
            "heading": 320,
            "speed": 0,
            "sensors": ["gps", "imu", "radar", "sidescan"],
        },
        {
            "id": "blue",
            "platform": "uuv/bluerov2_heavy",
            "ned": [-95, -62, 9],
            "heading": 80,
            "speed": 0.5,
            "sensors": ["imu", "dvl", "sonar", "sidescan"],
        },
        {
            "id": "x500",
            "platform": "uav/x500_01",
            "ned": [-100, 0, -18],
            "heading": 50,
            "speed": 0.5,
            "sensors": ["gps", "imu", "lidar"],
        },
        {
            "id": "ferry",
            "kind": "target",
            "model": "Targets/Ferry",
            "ned": [-85, 0, 0],
            "heading": 85,
            "speed": 0,
            "radius": 4,
        },
        {
            "id": "survey_pipe",
            "kind": "obstacle",
            "ned": [-104, -53, 23],
            "heading": 80,
            "collision": {"type": "box", "length": 18, "width": 2, "height": 2},
            "perception": {"reflectivity": 0.98},
        },
    ],
    "origin": [60.1777, 24.945],
}


def prism(p, lo, hi, color):
    p = orient(p, 1)
    v = []
    f = []

    def face(points):
        i = len(v)
        v.extend(points)
        f.append([i, i + 1, i + 2])
        if len(points) == 4:
            f.append([i, i + 2, i + 3])

    for t in constrained_delaunay_triangles(p).geoms:
        face([(x, hi, z) for x, z in list(orient(t, -1).exterior.coords)[:3]])
    for (x, z), (u, w) in zip(p.exterior.coords, list(p.exterior.coords)[1:]):
        face([(x, hi, z), (u, hi, w), (u, lo, w), (x, lo, z)])
    parts.append((v, f, color, None))


def proxy(key, p, lo, hi):
    a, b, c, _ = list(p.minimum_rotated_rectangle.exterior.coords)[:4]
    x, z = p.minimum_rotated_rectangle.centroid.coords[0]
    yaw = math.degrees(math.atan2(b[0] - a[0], b[1] - a[1])) % 360
    world["entities"].append(
        dict(
            id=key,
            kind="obstacle",
            embedded=True,
            ned=[round(z, 3), round(x, 3), -(lo + hi) / 2],
            heading=round(yaw, 4),
            collision=dict(
                type="box",
                length=round(math.dist(a, b), 3),
                width=round(math.dist(b, c), 3),
                height=hi - lo,
            ),
            perception=dict(material="concrete", rcs=60, reflectivity=0.65),
        )
    )


for o in osmium.FileProcessor(
    str(root / "third_party/models/helsinki-harbour.osm.pbf")
).with_locations():
    if not o.is_way():
        continue
    tags = dict(o.tags)
    pier = tags.get("man_made") == "pier"
    if not (pier or "building" in tags or o.id == 24629633):
        continue
    runs = [
        [
            (round((n.lon - 24.945) * 55500, 3), round((n.lat - 60.1777) * 111400, 3))
            for n in nodes
        ]
        for ok, nodes in groupby(o.nodes, lambda n: n.location.valid())
        if ok
    ]
    if o.id == 24629633:
        # Both missing stretches lie beyond the clip. Close each land mass outside it.
        for i, line in enumerate(runs):
            extra = (
                [(-310, 175), (-310, -300), (500, -300)]
                if i == 0
                else [(500, 240), (-13, 240)]
            )
            land = Polygon(line + extra).buffer(0).intersection(area)
            prism(land, -24, 1.2, [0.50, 0.53, 0.43])
            path = LineString(line).intersection(area).simplify(3)
            for j, (a, b) in enumerate(zip(path.coords, list(path.coords)[1:])):
                wall = LineString([a, b]).buffer(0.65, cap_style="square")
                prism(wall, -24, 1.45, [0.47, 0.45, 0.42])
                proxy(f"quay_{i}_{j}", wall, -24, 1.45)
    elif len(runs) == 1 and len(runs[0]) >= 4 and runs[0][0] == runs[0][-1]:
        p = Polygon(runs[0]).buffer(0).simplify(0.65)
        if p.geom_type != "Polygon" or not area.covers(p) or p.area < 6:
            continue
        if pier:
            prism(p, -1, 0.85, [0.62, 0.46, 0.31])
            proxy(f"pier_{o.id}", p, -1, 0.85)
        else:
            h = float(tags.get("height", float(tags.get("building:levels", 3)) * 3.25))
            prism(
                p, 1.2, h + 1.2, [0.79, 0.71, 0.59] if o.id % 2 else [0.71, 0.48, 0.33]
            )
            prism(
                p.buffer(0.28, join_style="mitre"), h + 1.2, h + 1.7, [0.23, 0.29, 0.32]
            )
            proxy(f"house_{o.id}", p, 1.2, h + 1.7)
            for (x, z), (u, w) in zip(p.exterior.coords, list(p.exterior.coords)[1:]):
                count = int(math.hypot(u - x, w - z) / 3.4)
                for j in range(count):

                    def at(k):
                        return (
                            x + (u - x) * (j + k) / count,
                            z + (w - z) * (j + k) / count,
                        )

                    window = LineString([at(0.25), at(0.75)]).buffer(
                        0.08, cap_style="flat"
                    )
                    for level in range(2, int(h), 3):
                        prism(window, level + 0.3, level + 1.9, [0.23, 0.35, 0.41])
save("HelsinkiHarbor", parts)
(root / "worlds/helsinki_harbor.json").write_text(json.dumps(world, indent=2) + "\n")
print(len(parts), len(world["entities"]))
