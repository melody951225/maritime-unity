"""Port and starboard returns in equal slant-range bins, one row per ping."""

import numpy as np
from geometry import visible
from .propagation import absorption_db_km, sound_speed


class SideScanSonar:
    def __init__(self, mount, rng=None):
        self.rng = rng if rng is not None else np.random.default_rng()
        self.range = float(mount.get("range", 80))
        self.frequency = mount.get("frequency_hz", 600000)
        self.temperature, self.salinity, self.ph = 10.0, 35.0, 8.0
        a = np.linspace(-np.pi / 2, np.pi / 2, 4096)
        self.fan = np.column_stack((np.zeros_like(a), np.sin(a), np.cos(a)))

    def ping(self, origin, axes, objects, bottom_depth):
        depth = max(0.0, origin[2])
        self.sound_speed = sound_speed(self.temperature, self.salinity, depth)
        self.absorption = absorption_db_km(
            self.frequency, self.temperature, self.salinity, depth, self.ph
        )
        directions = self.fan @ axes.T
        down = directions[:, 2]
        distance = np.where(
            down > 0, (bottom_depth - depth) / np.maximum(down, 1e-9), np.inf
        )
        index = np.full(len(distance), -1)
        for i, obj in enumerate(objects):
            if (
                not visible(obj, "sonar")
                or np.linalg.norm(obj.shape.center - origin)
                > self.range + obj.shape.bound
            ):
                continue
            hit = obj.shape.rays(origin, directions)
            closer = (hit < distance) & (hit <= self.range)
            distance[closer], index[closer] = hit[closer], i
        valid = (distance > 0.2) & (distance < self.range) & (down > 0)
        r, idx = distance[valid], index[valid]
        side = np.sign(self.fan[valid, 1])
        xy = origin[:2] + directions[valid, :2] * r[:, None]
        # Stationary sediment variation in world coordinates, grazing and speckle.
        sediment = (
            0.18
            + 0.04 * np.sin(xy[:, 0] * 0.7 + xy[:, 1])
            + 0.035 * np.cos(xy[:, 1] * 2.9)
        )
        strength = sediment * down[valid] ** 1.4
        for i in np.unique(idx[idx >= 0]):
            strength[idx == i] = objects[i].perception["reflectivity"]
        loss = 20 * np.log10(r) + self.absorption * r / 1000
        snr = 210 - 85 - 2 * loss + 10 * np.log10(np.maximum(strength, 1e-15))
        gain = 24 * np.log10(r / 20)
        intensity = np.where(snr >= 6, np.clip((snr + gain - 10) / 72, 0, 1), 0)
        row = np.zeros(256)
        np.maximum.at(
            row,
            np.floor(128 + side * r * 128 / self.range).astype(int).clip(0, 255),
            intensity,
        )
        row = np.clip(row * self.rng.lognormal(-0.04, 0.24, 256) * 255, 0, 255).astype(
            np.uint8
        )
        hits = []
        for i in np.unique(idx[(idx >= 0) & (intensity > 0)]):
            j = np.argmax(np.where(idx == i, intensity, -1))
            hits.append(
                dict(
                    target=objects[i].id,
                    side=int(side[j]),
                    range=float(r[j]),
                    delay_s=float(2 * r[j] / self.sound_speed),
                    snr_db=float(snr[j]),
                )
            )
        return hits, row.tolist()
