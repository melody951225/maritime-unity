"""Fixed-step NED simulation. Only this process integrates motion."""
import json
import math
import re
from mission import plan, guide
from pathlib import Path

import numpy as np

from maritime_sim.dynamics.usv_dynamics import USVDynamics
from maritime_sim.sensors.dvl_sim import DVLSensor
from maritime_sim.sensors.gps_sim import GPSSensor
from maritime_sim.sensors.imu_sim import IMUSensor
from maritime_sim.sensors.radar_sim import RadarSensor
from maritime_sim.sensors.sonar_sim import SonarSensor
from algorithm_manager import AlgorithmManager
from maritime_sim.dynamics.sixdof_state import SixDOFState

ROOT = Path(__file__).parent / "worlds"
HZ = 50
DEVICES = {"gps": (GPSSensor, 5), "imu": (IMUSensor, 50),
           "radar": (RadarSensor, 10), "sonar": (SonarSensor, 5), "dvl": (DVLSensor, 10)}
# mass (kg), acceleration limit, yaw limit (rad/s), drag coefficient
PROFILES = {"UAV": (2., 5., 1.6, .035), "UUV": (85., 1.4, .55, 3.)}
VEHICLES = {"USV", *PROFILES}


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
        self.sixdof = SixDOFState(self.p, self.att, 1 / HZ)
        self.boat = None
        if self.kind == "USV":
            self.boat = USVDynamics(self.id, position=self.p.tolist(),
                                    orientation=self.att.tolist(), dt=1/HZ)
        self.level = float(d)
        self.contacts = []
        self.route = []
        self.progress = "manual"
        self.devices = {}
        self.samples = {}
        self.disabled = set()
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
        elif self.kind in PROFILES:
            # Reduced surge, heave and yaw dynamics with quadratic drag.
            mass, limit, rate, drag = PROFILES[self.kind]
            err = math.remainder(yaw - self.att[2], math.tau)
            self.omega[2] += (np.clip(2*err, -rate, rate)-self.omega[2])*5/HZ
            self.att[2] = math.remainder(self.att[2]+self.omega[2]/HZ, math.tau)
            desired = np.array([self.speed, 0, np.clip(self.level-self.p[2], -2, 2)])
            force = 3*mass*(desired-self.v) + drag*desired*abs(desired)
            self.v += (np.clip(force,-mass*limit,mass*limit)-drag*self.v*abs(self.v))/(mass*HZ)
            self.p += self.world_velocity()/HZ
        else:
            self.att[2] = yaw
            self.v[0] = self.speed
            self.p += self.world_velocity() / HZ
        self.sixdof.sync(self.p, self.att, self.world_velocity(), self.omega)

    def world_velocity(self):
        if self.boat:
            return self.boat.jacobian()[:3, :3] @ self.v
        return np.array([self.v[0]*math.cos(self.att[2]), self.v[0]*math.sin(self.att[2]), self.v[2]])

    def stop_at(self, position):
        self.p[:] = position
        self.v.fill(0)
        self.omega.fill(0)
        self.speed = 0.
        self.level = float(position[2])
        if self.boat:
            self.boat.eta[:3] = position
            self.boat.nu.fill(0)

    def sense(self, tick, depth, objects):
        for name, sensor in self.devices.items():
            rate = DEVICES[name][1]
            if name in self.disabled or tick % (HZ // rate):
                continue
            pairs = []

            def compare(label, measured, truth, unit):
                pairs.append(dict(label=label, measured=float(measured), truth=float(truth), unit=unit))

            if name in ("radar", "sonar"):
                sensor.update(self.p, self.att, [o.p for o in objects])
                data = {"detections": sensor.get_detections(), "fov": sensor.horizontal_fov}
                for hit in data["detections"]:
                    target = objects[hit["target_index"]]
                    delta = target.p-self.p
                    az = math.remainder(math.atan2(delta[1],delta[0])-self.att[2],math.tau)
                    hit.update(target=target.id, true_range=float(np.linalg.norm(delta)), true_azimuth=az)
                    compare(target.id+".range",hit["range"],hit["true_range"],"m")
                    compare(target.id+".bearing",math.degrees(az+math.remainder(hit["azimuth"]-az,math.tau)),math.degrees(az),"deg")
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
                if name == "gps":
                    coords = sensor._ned_to_geodetic(*self.p)
                    for i, key in enumerate(("latitude","longitude","altitude")):
                        compare(key,data[key],coords[i],"m" if i==2 else "deg")
                    for i, axis in enumerate("NED"):
                        compare("V"+axis,data["velocity_ned"][i],self.world_velocity()[i],"m/s")
                elif name == "imu":
                    for i, axis in enumerate("XYZ"):
                        compare("A"+axis,data["acceleration"][i],sensor.ideal_accel[i],"m/s2")
                        compare("G"+axis,data["angular_velocity"][i],self.omega[i],"rad/s")
                elif name == "dvl" and data["bottom_lock"]:
                    compare("altitude",data["altitude"],depth-self.p[2],"m")
                    for i, axis in enumerate("XYZ"):
                        compare("V"+axis,data["velocity"][i],self.v[i],"m/s")
            self.samples[name] = dict(sensor=name, tick=tick, pairs=pairs, **data)

    def snapshot(self):
        model = "fossen_6dof" if self.kind == "USV" else "platform_6dof_contract"
        return dict(id=self.id, mission=self.progress, route=self.route.copy(), path_ne=[x for point in self.route for x in point], dynamics=self.sixdof.frame(model), kind=self.kind, radius=self.radius, ned=self.p.tolist(),
                    rpy_deg=np.degrees(self.att).tolist(), velocity_ned=self.world_velocity().tolist(),
                    devices=list(self.devices), disabled=sorted(self.disabled), contacts=self.contacts.copy(), level_cmd=self.level, speed_cmd=self.speed, heading_cmd=self.heading, samples=list(self.samples.values()))


class Simulation:
    def __init__(self, world="harbor"):
        self.generation = 0
        self.mode = "simulation"
        self.time_scale = 1.0
        self.control_mode = "manual"
        self.defaults = {
            "wind_speed": 0.0, "wind_direction": 0.0,
            "wave_height": 0.0, "current_speed": 0.0,
            "current_direction": 0.0, "visibility": 565.0,
        }
        self.algorithm = AlgorithmManager()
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
        self.set_environment(spec.get("environment", {}), entities)
        self.entities, self.depth, self.world = entities, depth, world
        self.tick, self.paused = 0, False
        self.generation += 1

    def set_environment(self, values, entities=None):
        limits = dict(wind_speed=(0, 20), wind_direction=(0, 360),
                      wave_height=(0, 2), current_speed=(0, 3),
                      current_direction=(0, 360), visibility=(10, 5000))
        if not isinstance(values, dict) or values.keys() - limits.keys():
            raise ValueError("invalid environment parameters")
        env = (self.defaults if entities is not None else self.environment).copy()
        for key, value in values.items():
            env[key] = number(value, *limits[key])
        for obj in (entities if entities is not None else self.entities).values():
            if obj.boat:
                obj.boat.set_environment(wind_speed=env["wind_speed"],
                    wind_direction=math.radians(env["wind_direction"]),
                    wave_height=env["wave_height"], current_speed=env["current_speed"],
                    current_direction=math.radians(env["current_direction"]))
        self.environment = env

    def command(self, msg):
        if "generation" in msg and msg["generation"] != self.generation:
            raise ValueError("stale scene")
        op = msg["op"]
        if op == "load":
            self.load(msg["world"])
        elif op == "pause" and type(msg["value"]) is bool:
            self.paused = msg["value"]
        elif op == "step":
            if not self.paused:
                raise ValueError("pause before stepping")
            self.step(force=True)
        elif op == "mode":
            mode = msg.get("value")
            if mode not in {"simulation", "hybrid"}:
                raise ValueError("invalid synchronization mode")
            self.mode = mode
        elif op == "control_mode":
            value = msg.get("value")
            if value not in {"manual", "autonomous", "px4"}:
                raise ValueError("invalid control mode")
            self.control_mode = value
        elif op == "time_scale":
            value = msg.get("value")
            if type(value) not in (float, int) or value not in {0.5, 1.0, 2.0, 5.0}:
                raise ValueError("time scale must be 0.5, 1, 2 or 5")
            self.time_scale = float(value)
        elif op == "environment":
            self.set_environment(msg["values"])
        elif op == "stop":
            self.load(self.world)
            self.paused = True
        elif op == "waypoint":
            self.command(dict(op="mission", goals={identifier(msg["id"]): [msg["north"], msg["east"]]}))
        elif op == "algorithm":
            action = msg.get("action")
            if action == "load":
                self.algorithm.load(msg.get("name"))
            elif action == "start":
                self.algorithm.start(self)
            elif action == "stop":
                self.algorithm.stop()
            else:
                raise ValueError("algorithm action must be load, start or stop")
        elif op == "sensor":
            obj = self.entities[msg["id"]]
            name = msg["sensor"]
            if name not in obj.devices or type(msg["enabled"]) is not bool or msg["generation"] != self.generation:
                raise ValueError("invalid sensor or stale scene")
            if msg["enabled"]:
                obj.disabled.discard(name)
            else:
                obj.disabled.add(name)
                obj.samples.pop(name,None)
        elif op == "mission":
            routes = {}
            if not isinstance(msg["goals"],dict) or not msg["goals"]:
                raise ValueError("missing goals")
            for key, goal in msg["goals"].items():
                obj = self.entities[key]
                if obj.kind not in VEHICLES or len(goal) != 2:
                    raise ValueError("invalid assignment")
                routes[key] = plan(obj,[number(x,-10000,10000) for x in goal],self.entities.values())
            for key, route in routes.items():
                self.entities[key].route = route
                self.entities[key].progress = "running"
        elif op == "drive":
            obj = self.entities[msg["id"]]
            if obj.kind not in VEHICLES:
                raise ValueError("not a vehicle")
            level = obj.level
            if "down" in msg:
                if obj.kind not in PROFILES:
                    raise ValueError("no heave control")
                bounds = (-10000, -.1) if obj.kind == "UAV" else (.1, self.depth)
                level = number(msg["down"], *bounds)
            obj.drive(msg["speed"], msg["heading"])
            obj.level = level
            obj.route.clear()
            obj.progress = "manual"
        else:
            raise ValueError("invalid command")

    def step(self, force=False):
        if self.paused and not force:
            return
        self.tick += 1
        self.algorithm.step(self)
        objects = [o for o in self.entities.values() if o.kind not in VEHICLES]
        previous = {o.id:o.p.copy() for o in self.entities.values()}
        for obj in self.entities.values():
            obj.contacts.clear()
            guide(obj)
            obj.step()
            if obj.kind in PROFILES:
                low, high = (-10000, -.01) if obj.kind == "UAV" else (.01, self.depth)
                if not low <= obj.p[2] <= high:
                    obj.p[2] = np.clip(obj.p[2],low,high)
                    obj.v[2] = 0
        # Swept spheres prevent tunnelling across small obstacles.
        for obj in self.entities.values():
            if obj.kind not in VEHICLES:
                continue
            for other in self.entities.values():
                if other is obj:
                    continue
                start = previous[obj.id]-previous[other.id]
                delta = obj.p-other.p-start
                t = min(1.,max(0.,-float(start@delta)/max(1e-12,float(delta@delta))))
                if np.linalg.norm(start+t*delta) < obj.radius+other.radius:
                    if start@delta > 0:
                        continue
                    obj.contacts.append(other.id)
        for obj in self.entities.values():
            if obj.contacts:
                obj.stop_at(previous[obj.id])
                obj.route.clear()
                obj.progress = "blocked"
        for obj in self.entities.values():
            obj.sense(self.tick, self.depth, objects)

    def frame(self):
        return dict(type="state", protocol=1, world=self.world, generation=self.generation,
                    tick=self.tick, time=self.tick/HZ, paused=self.paused, depth=self.depth,
                    mode=self.mode, time_scale=self.time_scale, environment=self.environment.copy(),
                    control_mode=self.control_mode,
                    algorithm=self.algorithm.frame(),
                    entities=[o.snapshot() for o in self.entities.values()])
