import unittest
import numpy as np
from simulation import Simulation


class Motion(unittest.TestCase):
    def test_level(self):
        sim = Simulation()
        for obj in sim.entities.values():
            obj.devices.clear()
        for name, down in [('air',-12),('sub',16)]:
            sim.command(dict(op='drive',id=name,heading=90,speed=2,down=down))
        for _ in range(600):
            sim.step()
        for name, down in [('air',-12),('sub',16)]:
            obj = sim.entities[name]
            self.assertAlmostEqual(obj.p[2],down,delta=.05)
            self.assertAlmostEqual(obj.world_velocity()[1],2,delta=.05)

    def test_collision(self):
        s = Simulation()
        sub = s.entities['sub']
        sub.p[:] = [17.9,12,8]
        for _ in range(30):
            s.step()
        self.assertGreaterEqual(np.linalg.norm(sub.p-s.entities['reef'].p),7)
        self.assertEqual(sub.speed,0)
