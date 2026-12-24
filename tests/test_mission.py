import unittest
import numpy as np
from simulation import Simulation

class Mission(unittest.TestCase):
    def test_detour(self):
        s = Simulation()
        for o in s.entities.values():
            o.devices.clear()
        sub = s.entities["sub"]
        sub.p[:] = [4,12,8]
        s.command(dict(op="mission", goals={"sub":[45,12],"air":[-20,35]}))
        self.assertGreater(len(sub.route),1)
        minimum = 1000
        for i in range(2000):
            s.step()
            minimum = min(minimum,np.linalg.norm(sub.p-s.entities["reef"].p)-7)
            if sub.progress=="arrived":
                break
        self.assertGreater(minimum,0)
        self.assertEqual(sub.progress,"arrived")
        self.assertEqual(s.entities["air"].progress,"arrived")
