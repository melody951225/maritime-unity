"""Fixed-step NED simulation. Only this process integrates motion."""
import json
import math
import re
from pathlib import Path

import numpy as np

from maritime_sim.dynamics.usv_dynamics import USVDynamics
from maritime_sim.sensors.dvl_sim import DVLSensor
from maritime_sim.sensors.gps_sim import GPSSensor
from maritime_sim.sensors.imu_sim import IMUSensor
from maritime_sim.sensors.radar_sim import RadarSensor
from maritime_sim.sensors.sonar_sim import SonarSensor

ROOT = Path(__file__).parent / "worlds"
HZ = 50
DEVICES = {"gps": (GPSSensor, 5), "imu": (IMUSensor, 50),
           "radar": (RadarSensor, 10), "sonar": (SonarSensor, 5), "dvl": (DVLSensor, 10)}
VEHICLES = {"USV", "UAV", "UUV"}


def number(x, low, high):
    if type(x) not in (float, int) or not low <= x <= high:
        raise ValueError(f"expected number in [{low},{high}]")
    return float(x)


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch('[a-zA-Z0-9_-]{1,48}', value):
        raise ValueError("invalid identifier")
    return value


class Entity:
    def __init__(self, item, depth):
        self.id = identifier(item["id"])
        self.kind = item["kind"]
        if self.kind not in VEHICLES | {"target", "obstacle"}:
            raise ValueError("unknown kind")
        n, e, d = item["ned"]
        self.p = np.array([number(n, -1e6, 1e6), number(e, -1e6, 1e6),
                           number(d, -10000, depth)])
        if ((self.kind == "USV" and d != 0) or (self.kind == "UAV" and d >= 0)
                or (self.kind == "UUV" and d <= 0)):
            raise ValueError("invalid vehicle depth")
        self.radius = number(item.get("radius", 2), .1, 500)
        self.drive(item.get("speed", 0), item.get("heading", 0))
        if self.kind == "obstacle" and self.speed:
            raise ValueError("obstacles are static")
        self.att = np.array([0., 0., math.radians(self.heading)])
        self.v = np.zeros(3)
        self.omega = np.zeros(3)
        self.boat = None
        if self.kind == "USV":
            self.boat = USVDynamics(self.id, position=self.p.tolist(),
                                    orientation=self.att.tolist(), dt=1/HZ)
        self.devices = {}
        self.samples = {}
        for name in item.get("sensors", []):
            if name in self.devices or self.kind not in VEHICLES:
                raise ValueError("invalid sensor assignment")
            cls, rate = DEVICES[name]
            self.devices[name] = cls(self.id + "/" + name, update_rate=rate)

    def drive(self, speed, heading):
        self.speed, self.heading = number(speed, 0, 12), number(heading, 0, 360) % 360

    def step(self):
        yaw = math.radians(self.heading)
        if self.boat:
            b = self.boat
            error = math.remainder(yaw - b.eta[5], math.tau)
            # Port thrust produces positive yaw in the inherited NED model.
            thrust = 50 * (self.speed - b.nu[0])
            turn = 160 * error - 470 * b.nu[5]
            b.set_thruster_commands(thrust + turn, thrust - turn)
            b.step()
            self.p, self.att, self.v, self.omega = b.position, b.orientation, b.velocity, b.angular_velocity
        else:
            self.att[2] = yaw
            self.v[0] = self.speed
            self.p += self.world_velocity() / HZ

    def world_velocity(self):
        if self.boat:
            return self.boat.jacobian()[:3, :3] @ self.v
        return self.speed * np.array([math.cos(self.att[2]), math.sin(self.att[2]), 0.])

    def sense(self, tick, depth, objects):
        for name, sensor in self.devices.items():
            rate = DEVICES[name][1]
            if tick % (HZ // rate):
                continue
            if name in ("radar", "sonar"):
                sensor.update(self.p, self.att, [o.p for o in objects])
                data = {"detections": sensor.get_detections()}
            elif name == "gps" and self.p[2] > .5:
                data = {"valid": False}
            else:
                if name == "gps":
                    sensor.update(self.p, self.world_velocity(), self.att, dt=1/rate)
                elif name == "imu":
                    sensor.update(self.p, self.v, self.att, self.omega, dt=1/rate)
                elif name == "dvl":
                    sensor.update(self.p, self.v, self.att, seabed_depth=depth, dt=1/rate)
                data = sensor.get_state()
            self.samples[name] = dict(sensor=name, tick=tick, **data)

    def snapshot(self):
        return dict(id=self.id, kind=self.kind, radius=self.radius, ned=self.p.tolist(),
                    rpy_deg=np.degrees(self.att).tolist(), velocity_ned=self.world_velocity().tolist(),
                    speed_cmd=self.speed, heading_cmd=self.heading, samples=list(self.samples.values()))


class Simulation:
    def __init__(self, world="harbor"):
        self.generation = 0
        self.load(world)

    def load(self, world):
        spec = json.loads((ROOT / (identifier(world) + ".json")).read_text())
        depth = number(spec["depth"], 1, 11000)
        entities = {}
        for item in spec["entities"]:
            obj = Entity(item, depth)
            if obj.id in entities:
                raise ValueError("duplicate id")
            entities[obj.id] = obj
        if not entities:
            raise ValueError("empty world")
        self.entities, self.depth, self.world = entities, depth, world
        self.tick, self.paused = 0, False
        self.generation += 1

    def command(self, msg):
        op = msg["op"]
        if op == "load":
            self.load(msg["world"])
        elif op == "pause" and type(msg["value"]) is bool:
            self.paused = msg["value"]
        elif op == "drive":
            obj = self.entities[msg["id"]]
            if obj.kind not in VEHICLES:
                raise ValueError("not a vehicle")
            obj.drive(msg["speed"], msg["heading"])
        else:
            raise ValueError("invalid command")

    def step(self):
        if self.paused:
            return
        self.tick += 1
        objects = [o for o in self.entities.values() if o.kind not in VEHICLES]
        for obj in self.entities.values():
            obj.step()
        for obj in self.entities.values():
            obj.sense(self.tick, self.depth, objects)

    def frame(self):
        return dict(type="state", protocol=1, world=self.world, generation=self.generation,
                    tick=self.tick, time=self.tick/HZ, paused=self.paused, depth=self.depth,
                    entities=[o.snapshot() for o in self.entities.values()])
