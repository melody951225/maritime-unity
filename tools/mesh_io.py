"""Little endian Unity mesh bundle. Inputs are Unity XYZ, CCW."""

import struct
from pathlib import Path
import numpy as np


def save(name, parts):
    dest = (
        Path(__file__).resolve().parents[1]
        / "unity/Assets/Resources/Survey"
        / (name + ".bytes")
    )
    dest.parent.mkdir(parents=True, exist_ok=True)
    groups = {}
    for v, f, c, uv in parts:
        vertices, faces, coords = groups.setdefault(tuple(c), ([], [], []))
        faces.extend(np.asarray(f) + len(vertices))
        vertices.extend(v)
        coords.extend(uv if uv is not None else np.zeros((len(v), 2)))
    parts = [(v, f, c, u) for c, (v, f, u) in groups.items()]
    with dest.open("wb") as f:
        f.write(struct.pack("<i", len(parts)))
        for vertices, faces, color, uv in parts:
            f.write(struct.pack("<ii3f", len(vertices), len(faces), *color))
            f.write(np.asarray(vertices, dtype="<f4").tobytes())
            f.write(
                np.asarray(
                    uv if uv is not None else np.zeros((len(vertices), 2)), dtype="<f4"
                ).tobytes()
            )
            f.write(np.asarray(faces, dtype="<i4").tobytes())
