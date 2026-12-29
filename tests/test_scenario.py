import unittest

import numpy as np

import scenario
from simulation import Simulation
from geometry import Shape, echoes


class ScenarioResources(unittest.TestCase):
    def test_profile_reference_and_overrides(self):
        spec = scenario.prepare({
            "terrain": "harbor", "depth": 50, "seed": 9,
            "entities": [
                {"id": "cat", "platform": "usv/catamaran_01", "ned": [0, 0, 0],
                 "heading": 0, "sensors": ["gps", "radar"]},
                {"id": "rov", "platform": "uuv/rov_01", "ned": [2, 0, 12]},
                {"id": "pier", "kind": "obstacle", "ned": [30, 0, 0],
                 "model": "Obstacles/ConcretePier",
                 "collision": {"type": "cylinder", "radius": 2, "height": 20},
                 "perception": {"material": "concrete", "rcs": 200}},
            ]}, "custom")
        cat, rov, pier = spec["entities"]
        self.assertEqual(cat["geometry"]["length"], 4.5)
        self.assertEqual(cat["sensors"], ["gps", "radar"])
        self.assertEqual(rov["dynamics"]["type"], "reduced_uuv")
        self.assertEqual(pier["collision"]["type"], "cylinder")
        self.assertEqual(pier["model"], "Obstacles/ConcretePier")
        self.assertEqual(pier["perception"]["material"], "concrete")

    def test_reject_invalid_or_ambiguous_resources(self):
        base = {"depth": 20, "entities": [{"id": "x", "platform": "usv/missing",
                    "ned": [0, 0, 0]}]}
        with self.assertRaises(ValueError):
            scenario.prepare(base, "harbor")
        base["entities"] = [
            {"id": "x", "kind": "USV", "ned": [0, 0, 0]},
            {"id": "x", "kind": "obstacle", "ned": [2, 0, 0]}]
        with self.assertRaisesRegex(ValueError, "duplicate id"):
            scenario.prepare(base, "harbor")
        base["entities"] = [{"id": "p", "kind": "obstacle", "ned": [0, 0, 0],
                             "perception": {"sonar_vis": True}}]
        with self.assertRaisesRegex(ValueError, "unknown perception"):
            scenario.prepare(base, "harbor")

    def test_shape_ray_and_visibility_properties(self):
        s = Simulation("harbor")
        pier = s.entities["dock"]
        pier.params["collision"] = {"type": "box", "length": 20,
                                    "width": 4, "height": 10, "offset": [0, 0, 0]}
        pier.shape = Shape(pier.params["collision"])
        pier.shape.update(pier.p, 0)
        dist = pier.shape.rays(np.array([0., -30., 0.]), np.array([[1., 0., 0.]]))[0]
        self.assertAlmostEqual(dist, 8, places=5)
        self.assertTrue(s.entities["boat"].perception["radar_visible"])
        self.assertTrue(s.entities["reef"].perception["sonar_visible"])

    def test_active_platforms_are_sensor_targets(self):
        s = Simulation("harbor")
        boat, air = s.entities["boat"], s.entities["air"]
        boat.p[:] = [0, 0, 0]
        air.p[:] = [20, 0, -10]
        for obj in s.entities.values():
            obj.shape.update(obj.p, obj.att[2])
        points, targets = echoes(boat.p, np.eye(3), [air], "radar")
        self.assertEqual(targets, [air])
        self.assertTrue(np.isfinite(points[0]).all())



class EndToEnd(unittest.TestCase):
    def test_shared_surface_and_occlusion(self):
        src=dict(id="src",kind="USV",ned=[0,0,0],sensors=["radar","sonar","lidar"],
                 mounts=[dict(name=s,offset=[1,0,0],rpy_deg=[0,0,90]) for s in ("radar","sonar","lidar")])
        pier=dict(id="pier",kind="obstacle",ned=[1,20,0],
                  collision=dict(type="cylinder",radius=3,height=20))
        boat=dict(id="second",platform="usv/catamaran_01",ned=[1,40,0])
        sim=Simulation("surface",raw=dict(depth=40,entities=[src,pier,boat]))
        def revolution():
            observations={}
            for _ in range(125):
                sim.step()
                for key,sample in sim.entities["src"].samples.items():
                    if sample["tick"]==sim.tick:
                        observations.setdefault(key,[]).extend(sample["detections"])
            return observations
        seen=revolution()
        self.assertEqual(len(seen["radar"]),1)
        for hits in seen.values():
            self.assertEqual({h["target"] for h in hits},{"pier"})
            self.assertAlmostEqual(min(h["true_range"] for h in hits),17)
        sim.entities["pier"].perception["radar_visible"]=False
        self.assertEqual([h["target"] for h in revolution()["radar"]],["second"])

    def test_editor_and_library_roundtrip(self):
        import tempfile
        from pathlib import Path
        import studio
        for name in ("harbor","offshore","islands","underwater"):
            raw=scenario.read(scenario.WORLDS/(name+".json"))
            other=studio.pack(studio.unpack(raw,name))
            a=studio.check(name,raw)
            b=studio.check(name,other)
            for _ in range(10):
                a.step()
                b.step()
            from server import encode
            self.assertEqual(encode(a.frame()),encode(b.frame()))
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"trial.json"
            studio.save("trial",raw,Path(folder))
            before=path.read_bytes()
            raw["entities"].append(dict(raw["entities"][0],id="copy"))
            with self.assertRaisesRegex(ValueError,"overlap"):
                studio.save("trial",raw,Path(folder))
            self.assertEqual(path.read_bytes(),before)

    def test_rotated_box_sweep(self):
        box=Shape(scenario.geometry(dict(type="box",length=20,width=.1,height=1)))
        box.update(np.zeros(3),np.pi/2)
        ball=Shape(scenario.geometry(dict(type="sphere",radius=.2)))
        ball.update(np.array([10.,7.,0.]),0)
        self.assertTrue(ball.swept(box,np.array([-10.,7.,0.])))
        ball.update(np.array([10.,7.,2.]),0)
        self.assertFalse(ball.swept(box,np.array([-10.,7.,2.])))

    def test_invalid_profiles_do_not_replace_live_world(self):
        sim=Simulation()
        for extra in [dict(platform="../outside"),dict(perception=dict(rcs=-1)),
                      dict(collision=dict(type="sphere",radius=0)),dict(cameras=[]),
                      dict(perception=dict(sonar_visible="false")),dict(mounts=[dict(name="unknown")])]:
            entity=dict(id="a",kind="USV",ned=[0,0,0],**extra)
            with self.assertRaises(ValueError):
                sim.apply("bad",dict(depth=30,entities=[entity]))
            self.assertEqual(sim.generation,1)
