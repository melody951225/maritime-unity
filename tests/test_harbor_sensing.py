import math
import unittest
import numpy as np
from simulation import Simulation
from maritime_sim.sensors.propagation import radar_snr_db, absorption_db_km, sound_speed


class SurveyTests(unittest.TestCase):
    def test_surface_payloads(self):
        for name in ("harbor", "islands", "offshore", "helsinki_harbor"):
            sim = Simulation(name)
            for _ in range(10):
                sim.step()
            for boat in sim.entities.values():
                if boat.kind != "USV":
                    continue
                with self.subTest(world=name, boat=boat.id):
                    self.assertTrue(boat.params["cameras"])
                    self.assertIn("radar", boat.samples)
                    row = boat.samples["sidescan"]["image_row"]
                    self.assertTrue(any(row[:128]) and any(row[128:]))

    def test_propagation(self):
        self.assertAlmostEqual(radar_snr_db(100, 1) - radar_snr_db(200, 1), 12.0412, 4)
        self.assertEqual(radar_snr_db(100, 0), -math.inf)
        self.assertTrue(1489 < sound_speed(10, 35, 10) < 1491)
        self.assertGreater(absorption_db_km(600000), absorption_db_km(150000))

    def test_combined_step(self):
        for k, z in [("uav/x500_01", -10), ("uuv/bluerov2_heavy", 10)]:
            with self.subTest(platform=k):
                s = Simulation(
                    "trial",
                    raw=dict(
                        depth=40,
                        entities=[
                            dict(id="test", ned=[0, 0, z], platform=k, sensors=[])
                        ],
                    ),
                )
                b = s.entities["test"]
                b.drive(1, 90)
                b.level = z + 2
                for _ in range(750):
                    s.step()
                np.testing.assert_allclose(b.att, [0, 0, math.pi / 2], atol=0.02)
                np.testing.assert_allclose(b.world_velocity(), [0, 1, 0], atol=0.025)
                self.assertAlmostEqual(b.p[2], z + 2, delta=0.01)

    def test_harbour_scan(self):
        s = Simulation("helsinki_harbor")
        seen = []
        for _ in range(125):
            s.step()
            if s.tick % 5 == 0:
                seen.extend(
                    h["target"]
                    for h in s.entities["wamv"].samples["radar"]["detections"]
                )
        self.assertEqual(seen.count("ferry"), 1)
        ping = s.entities["blue"].samples["sidescan"]
        self.assertEqual(len(ping["image_row"]), 256)
        self.assertFalse(any(ping["image_row"][110:146]))
        pipe = next(h for h in ping["detections"] if h["target"] == "survey_pipe")
        self.assertEqual(pipe["side"], 1)
        self.assertAlmostEqual(
            pipe["delay_s"] * ping["sound_speed_m_s"], 2 * pipe["range"]
        )
        self.assertTrue(all(not obj.contacts for obj in s.entities.values()))

    def test_water_column_and_shadow(self):
        s = Simulation("helsinki_harbor")
        device = s.entities["blue"].devices["sidescan"]
        origin = np.array([-104.0, -65.0, 9.0])
        pipe = s.entities["survey_pipe"]
        _, empty = device.ping(origin, np.eye(3), [], 24)
        hits, row = device.ping(origin, np.eye(3), [pipe], 24)
        self.assertEqual(hits[0]["side"], 1)
        self.assertTrue(any(a > 0 and b == 0 for a, b in zip(empty[128:], row[128:])))
        _, deep = device.ping(origin, np.eye(3), [], 100)
        self.assertFalse(any(deep))
