"""Fixed-step NED simulation. Only this process integrates motion."""
import math
import scenario
from scenario import number, identifier
from geometry import Shape, rotation, Lidar, visible, echoes
from mission import plan, guide


import numpy as np

from maritime_sim.dynamics.usv_dynamics import USVDynamics
from maritime_sim.sensors.dvl_sim import DVLSensor
from maritime_sim.sensors.gps_sim import GPSSensor
from maritime_sim.sensors.imu_sim import IMUSensor
from maritime_sim.sensors.radar_sim import RadarSensor
from maritime_sim.sensors.sonar_sim import SonarSensor
from algorithm_manager import AlgorithmManager
from maritime_sim.dynamics.sixdof_state import SixDOFState
from maritime_sim.dynamics.marine6dof import Marine6DOF
from maritime_sim.sensors.sidescan_sim import SideScanSonar

ROOT = scenario.WORLDS
HZ = 50
DEVICES = {"lidar": (Lidar, 10), "sidescan": (SideScanSonar, 5), "gps": (GPSSensor, 5), "imu": (IMUSensor, 50),
           "radar": (RadarSensor, 10), "sonar": (SonarSensor, 5), "dvl": (DVLSensor, 10)}
VEHICLES = scenario.KINDS
PROFILES = {"UAV","UUV"}


class Entity:
    def __init__(self, item, depth, rng=None, origin=(30,120)):
        self.params = item
        self.shape = Shape(item["collision"])
        self.perception = item["perception"]
        self.mounts = {m["name"]:m for m in item["mounts"]}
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
        self.radius = self.shape.radius
        self.drive(item.get("speed", 0), item.get("heading", 0))
        if self.kind == "obstacle" and self.speed:
            raise ValueError("obstacles are static")
        self.att = np.radians([item["roll"], item["pitch"], self.heading])
        self.shape.update(self.p,self.att[2])
        self.v = np.zeros(3)
        self.omega = np.zeros(3)
        self.sixdof = SixDOFState(self.p, self.att, 1 / HZ)
        self.boat = None
        self.vehicle = Marine6DOF(item,self.p,self.att,1/HZ) if self.kind in ("UAV","UUV") and item["dynamics"]["type"] in ("multirotor_6dof","fossen_6dof") else None
        if self.kind == "USV":
            g, phys = item["geometry"], item["physics"]
            self.boat = USVDynamics(self.id, position=self.p.tolist(),
                                    mass=phys["mass"], length=g["length"], beam=g["width"], draft=g["draft"],
                                    gravity_center=phys["center_of_gravity"], inertia=phys["inertia"],
                                    actuators=item["actuators"], hydro=item["dynamics"],
                                    orientation=self.att.tolist(), dt=1/HZ)
        self.level = float(d)
        self.contacts = []
        self.route = []
        if item["control"]=="route":
            path = item["path_ne"]
            self.route = [path[i:i+2] for i in range(0,len(path),2)]
        self.progress = "running" if self.route else "manual"
        self.devices = {}
        self.samples = {}
        self.disabled = set()
        for name in item.get("sensors", []):
            if name in self.devices or self.kind not in VEHICLES:
                raise ValueError("invalid sensor assignment")
            cls, rate = DEVICES[name]
            m = self.mounts[name]
            if name=="sidescan":
                self.devices[name] = SideScanSonar(m,rng=rng)
            elif name=="lidar":
                self.devices[name] = Lidar(m)
            else:
                options = dict(ref_lat=origin[0],ref_lon=origin[1]) if name=="gps" else {}
                if name in ("radar","sonar"):
                    options = dict(horizontal_fov=m["fov"],max_range=m["range"],min_range=.3,frequency=m["frequency_hz"])
                    if name=="radar": options["rpm"]=m["rpm"]
                self.devices[name] = cls(self.id + "/" + name, update_rate=rate, rng=rng, **options)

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
        elif self.vehicle:
            self.p,self.att,self.v,self.omega=self.vehicle.step(self.speed,self.heading,self.level)
            self.sixdof.sync(self.p,self.att,self.v,self.omega)
        elif self.kind in PROFILES:
            # Backward-compatible reduced-order legacy profile.
            d = self.params["dynamics"]
            mass = self.params["physics"]["mass"]
            limit, rate, drag = d["acceleration"],d["yaw_rate"],d["drag"]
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
        self.sixdof.sync(self.p, self.att, self.v, self.omega)

    def world_velocity(self):
        if self.boat:
            return self.boat.jacobian()[:3, :3] @ self.v
        if self.vehicle:
            return rotation(self.att)@self.v
        return np.array([self.v[0]*math.cos(self.att[2]), self.v[0]*math.sin(self.att[2]), self.v[2]])

    def stop_at(self, position):
        self.p[:] = position
        self.v.fill(0)
        self.omega.fill(0)
        self.speed = 0.
        if self.vehicle:
            self.vehicle.integral.fill(0)
            self.vehicle.acceleration.fill(0)
        self.level = float(position[2])
        if self.boat:
            self.boat.eta[:3] = position
            self.boat.nu.fill(0)

    def sense(self, tick, depth, objects, environment=None):
        for name, sensor in self.devices.items():
            rate = DEVICES[name][1]
            if name in self.disabled or tick % (HZ // rate):
                continue
            pairs = []

            def compare(label, measured, truth, unit):
                pairs.append(dict(label=label, measured=float(measured), truth=float(truth), unit=unit))

            mount = self.mounts[name]
            body = rotation(self.att)
            local = rotation(np.radians(mount["rpy_deg"]))
            axes = body @ local
            pos = self.p + body @ mount["offset"]
            velocity = body.T @ self.world_velocity() + np.cross(self.omega, mount["offset"])
            gyro = local.T @ self.omega
            if name=="sidescan":
                sensor.temperature=float((environment or {}).get("temperature_c",10))
                sensor.salinity=float((environment or {}).get("salinity_ppt",35))
                sensor.ph=(environment or {}).get("ph",8)
                data_hits,row=sensor.ping(pos,axes,[o for o in objects if o is not self],depth)
                data=dict(detections=data_hits,image_row=row,range_max=sensor.range,sound_speed_m_s=sensor.sound_speed,absorption_db_km=sensor.absorption,fov=0.0,origin_ned=pos.tolist())
                self.samples[name]=dict(sensor=name,tick=tick,pairs=[],**data)
                continue
            if name in ("radar", "sonar", "lidar"):
                candidates = [o for o in objects if o is not self and visible(o,name)]
                if name=="lidar":
                    hits = sensor.scan(pos, axes, candidates)
                    data = dict(detections=hits,fov=sensor.horizontal_fov,origin_ned=pos.tolist())
                    if hits:
                        nearest = min(h["range"] for h in hits)
                        compare("nearest",nearest,nearest,"m")
                else:
                    points, targets = echoes(pos, axes, candidates, name)
                    if name=="sonar" and environment:
                        sensor.temperature=float(environment.get("temperature_c",10))
                        sensor.salinity=float(environment.get("salinity_ppt",35))
                        sensor.water_depth=max(0,pos[2])
                        sensor.ph=environment.get("ph",8)
                    zero = np.zeros(3)
                    if name=="radar":
                        sensor.set_clutter((environment or {}).get("wave_height",0))
                        hits = sensor.scan(zero,zero,points,[o.perception["rcs"] for o in targets],render_ppi=False,
                                           beam_center=sensor.current_angle,beam_width=sensor.step_angle)
                        sensor.current_angle=(sensor.current_angle+sensor.step_angle)%(2*math.pi)
                    else:
                        hits = sensor.scan(zero,zero,points,[o.perception["reflectivity"] for o in targets],depth-pos[2])
                    data = dict(detections=hits,fov=sensor.horizontal_fov,origin_ned=pos.tolist())
                    for hit in hits:
                        j = hit["target_index"]
                        target, delta = targets[j],points[j]
                        az = math.atan2(delta[1],delta[0])
                        hit.update(target=target.id,material=target.perception["material"],
                                   true_position=(pos+axes@delta).tolist(),
                                   true_range=float(np.linalg.norm(delta)),true_azimuth=az)
                        if "estimated_position" in hit:
                            hit["estimated_position"] = (pos+axes@hit["estimated_position"]).tolist()
                        compare(target.id+".range",hit["range"],hit["true_range"],"m")
                        compare(target.id+".bearing",math.degrees(az+math.remainder(hit["azimuth"]-az,math.tau)),math.degrees(az),"deg")
            elif name == "gps" and pos[2] > .5:
                data = {"valid": False}
            else:
                if name == "gps":
                    sensor.update(pos, body @ velocity, self.att, dt=1/rate)
                elif name == "imu":
                    sensor.update(pos, local.T @ velocity, np.zeros(3), gyro,
                                  world_acceleration=axes.T @ (np.array([0,0,sensor.gravity])+(self.vehicle.acceleration if self.vehicle else 0))-[0,0,sensor.gravity], dt=1/rate)
                elif name == "dvl":
                    sensor.update(pos, local.T @ velocity, self.att, seabed_depth=depth, dt=1/rate)
                data = sensor.get_state()
                if name == "gps":
                    coords = sensor._ned_to_geodetic(*pos)
                    for i, key in enumerate(("latitude","longitude","altitude")):
                        compare(key,data[key],coords[i],"m" if i==2 else "deg")
                    for i, axis in enumerate("NED"):
                        compare("V"+axis,data["velocity_ned"][i],(body @ velocity)[i],"m/s")
                elif name == "imu":
                    for i, axis in enumerate("XYZ"):
                        compare("A"+axis,data["acceleration"][i],sensor.ideal_accel[i],"m/s2")
                        compare("G"+axis,data["angular_velocity"][i],gyro[i],"rad/s")
                elif name == "dvl" and data["bottom_lock"]:
                    compare("altitude",data["altitude"],depth-pos[2],"m")
                    for i, axis in enumerate("XYZ"):
                        compare("V"+axis,data["velocity"][i],(local.T @ velocity)[i],"m/s")
            if name=="radar":
                data["scan_azimuth_deg"]=float(math.degrees(sensor.current_angle-sensor.step_angle/2)%360)
                data["range_max"]=sensor.max_range
                data["rotation_period_s"]=sensor.rotation_period_s
            if name=="sonar":
                data["range_max"]=sensor.max_range
                data["sound_speed_m_s"]=float(sensor.sound_speed)
                data["absorption_db_km"]=float(sensor.absorption_coeff*1000)
            self.samples[name] = dict(sensor=name, tick=tick, pairs=pairs, **data)

    def snapshot(self):
        p = self.params
        model = p.get("dynamics",{}).get("type","kinematic")
        assets = {k:p[k] for k in ("model","collision","perception","mounts","cameras","platform","embedded","geometry") if k in p}
        return dict(**assets, id=self.id, mission=self.progress, route=self.route.copy(), path_ne=[x for point in self.route for x in point], dynamics=self.sixdof.frame(model), kind=self.kind, radius=self.radius, ned=self.p.tolist(),
                    rpy_deg=np.degrees(self.att).tolist(), velocity_ned=self.world_velocity().tolist(),
                    devices=list(self.devices), disabled=sorted(self.disabled), contacts=self.contacts.copy(), level_cmd=self.level, speed_cmd=self.speed, heading_cmd=self.heading, samples=list(self.samples.values()))


class Simulation:
    def __init__(self, world="harbor", *, raw=None):
        self.generation = 0
        self.mode = "simulation"
        self.time_scale = 1.0
        self.control_mode = "manual"
        self.defaults = {
            "wind_speed": 0.0, "wind_direction": 0.0,
            "wave_height": 0.0, "current_speed": 0.0, "temperature_c":10., "salinity_ppt":35., "ph":8.,
            "current_direction": 0.0, "visibility": 565.0,
        }
        self.algorithm = AlgorithmManager()
        if raw is None:
            self.load(world)
        else:
            self.apply(world, raw)

    def load(self, world):
        self.apply(world,scenario.read(ROOT/(identifier(world)+".json")))

    def apply(self, world, raw):
        identifier(world)
        spec = scenario.prepare(raw,world)
        depth = spec["depth"]
        rng = np.random.default_rng(spec["seed"])
        entities = {}
        for item in spec["entities"]:
            try:
                obj = Entity(item, depth, rng,spec["origin"])
            except (KeyError, ValueError, TypeError, np.linalg.LinAlgError) as exc:
                raise ValueError(f"{item['id']}: {exc}") from exc
            entities[obj.id] = obj
        self.set_environment(spec["environment"], entities)
        self.spec = spec
        self.algorithm.stop()
        self.entities, self.depth, self.world = entities, depth, world
        self.tick, self.paused = 0, False
        self.generation += 1

    def set_environment(self, values, entities=None):
        limits = dict(temperature_c=(-2,40), salinity_ppt=(0,42), ph=(6,9),
                      wind_speed=(0, 20), wind_direction=(0, 360),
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
        objects = list(self.entities.values())
        for o in objects:
            o.shape.update(o.p,o.att[2])
        centers = {o.id:o.shape.center for o in objects}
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
            obj.shape.update(obj.p,obj.att[2])
        for obj in objects:
            if obj.kind not in VEHICLES:
                continue
            for other in objects:
                if obj is not other and obj.shape.swept(other.shape,centers[obj.id]-centers[other.id]):
                    obj.contacts.append(other.id)
        for obj in self.entities.values():
            if obj.contacts:
                obj.stop_at(previous[obj.id])
                obj.shape.update(obj.p,obj.att[2])
                obj.route.clear()
                obj.progress = "blocked"
        for obj in self.entities.values():
            obj.sixdof.sync(obj.p,obj.att,obj.v,obj.omega)
            obj.sense(self.tick, self.depth, objects, self.environment)

    def frame(self):
        return dict(type="state", protocol=1, world=self.world, generation=self.generation,
                    worlds=scenario.catalog(ROOT), origin=self.spec["origin"], terrain=self.spec["terrain"], prefab=self.spec["prefab"], seed=self.spec["seed"],
                    tick=self.tick, time=self.tick/HZ, paused=self.paused, depth=self.depth,
                    mode=self.mode, time_scale=self.time_scale, environment=self.environment.copy(),
                    control_mode=self.control_mode,
                    algorithm=self.algorithm.frame(),
                    entities=[o.snapshot() for o in self.entities.values()])
