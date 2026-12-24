import unittest
from simulation import Simulation

class Monitor(unittest.TestCase):
    def test_switch_and_sync(self):
        s = Simulation()
        boat = s.entities['boat']
        for _ in range(10):
            s.step()
        gps = boat.samples['gps']
        expected = boat.devices['gps']._ned_to_geodetic(*boat.p)
        for _ in range(5):
            s.step()
        self.assertEqual(gps['tick'], 10)
        self.assertEqual([p['truth'] for p in boat.samples['gps']['pairs'][:3]], list(expected))
        op = dict(op='sensor', sensor='gps', id='boat', generation=s.generation, enabled=False)
        s.command(op)
        for _ in range(10):
            s.step()
        self.assertNotIn('gps',boat.samples)
        self.assertEqual(boat.samples['imu']['tick'],25)
        s.command(dict(op,enabled=True))
        for _ in range(5):
            s.step()
        self.assertEqual(boat.samples['gps']['tick'],30)
        s.load('offshore')
        with self.assertRaises(ValueError):
            s.command(op)
