"""Arguments: VRX WAM-V-Base mesh directory and PX4-gazebo-models models directory."""

from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
import trimesh as tm
from PIL import Image
from mesh_io import save

vrx, px = map(Path, sys.argv[1:])
scene = tm.load_scene(vrx / "WAM-V-Base.dae")
g = next(iter(scene.geometry.values()))
# Local vertices already in metres, center longitudinally on waterline.
v = g.vertices.copy()
v[:, 0] -= g.bounds[:, 0].mean()
save("WamV", [(v[:, [1, 2, 0]] * [-1, 1, 1], g.faces[:, ::-1], [1, 1, 1], g.visual.uv)])
Image.open(vrx / "WAM-V_Albedo.png").resize((1024, 1024)).save(
    Path(__file__).resolve().parents[1] / "unity/Assets/Resources/Survey/WamVColor.png"
)


def pose(node):
    a = list(map(float, node.findtext("pose", "0 0 0 0 0 0").split()))
    m = tm.transformations.euler_matrix(*a[3:])
    m[:3, 3] = a[:3]
    return m


for folder, key in [("x500_base", "X500"), ("uuv_bluerov2_heavy", "BlueROV2")]:
    parts = []
    cache = {}
    for link in ET.parse(px / folder / "model.sdf").findall(".//link"):
        for visual in link.findall("visual"):
            uri = visual.findtext("geometry/mesh/uri")
            if not uri:
                continue
            path = px / folder / "meshes" / Path(uri).name
            if path not in cache:
                cache[path] = []
                scene = tm.load_scene(path)
                for node in scene.graph.nodes_geometry:
                    transform, name = scene.graph[node]
                    g = scene.geometry[name].copy()
                    g.apply_transform(transform)
                    color = (
                        np.asarray(
                            getattr(
                                getattr(g.visual, "material", None),
                                "main_color",
                                [52, 59, 65],
                            )
                        )[:3]
                        / 255.0
                    )
                    if "Carbon" in name:
                        color = [0.12, 0.15, 0.18]
                    if len(g.faces) > 3500:
                        g = g.copy()
                        g.merge_vertices(merge_tex=True, merge_norm=True)
                        g = g.simplify_quadric_decimation(face_count=3500)
                    cache[path].append((g, color))
            for g, color in cache[path]:
                scale = list(
                    map(float, visual.findtext("geometry/mesh/scale", "1 1 1").split())
                )
                v = tm.transform_points(g.vertices * scale, pose(link) @ pose(visual))
                parts.append(
                    (v[:, [1, 2, 0]] * [-1, 1, 1], g.faces[:, ::-1], color, None)
                )
    print(
        key,
        np.vstack([p[0] for p in parts]).min(0),
        np.vstack([p[0] for p in parts]).max(0),
    )
    save(key, parts)
