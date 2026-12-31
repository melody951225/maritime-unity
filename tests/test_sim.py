import asyncio
import json
import unittest
from unittest.mock import patch
from server import Server, Simulation, encode


class Core(unittest.TestCase):
    def test_navigation(self):
        s = Simulation("offshore")
        boat = s.entities["boat"]
        s.command(dict(op="drive", id="boat", heading=120, speed=2))
        for _ in range(500):
            s.step()
        self.assertGreater(boat.p[1], -52)
        self.assertLess(boat.p[0], 0)
        self.assertAlmostEqual(boat.snapshot()["rpy_deg"][2], 120, delta=10)

    def test_sensors(self):
        s = Simulation()
        for _ in range(13):
            s.step()
        frame = json.loads(encode(s.frame()))
        ticks = {d["sensor"]: d["tick"] for o in frame["entities"] for d in o["samples"]}
        self.assertEqual(ticks, dict(gps=10, radar=10, sidescan=10, sonar=10, dvl=10, imu=13))

    def test_invalid_load(self):
        s = Simulation()
        before = s.frame()
        with patch("pathlib.Path.read_text", return_value='{"depth":1,"entities":[]}'):
            with self.assertRaises(ValueError):
                s.load("bad")
        self.assertEqual(s.frame(), before)
        with self.assertRaises(ValueError):
            s.load("../escape")


class Link(unittest.IsolatedAsyncioTestCase):
    async def test_loopback(self):
        service = Server()
        async with await asyncio.start_server(service.connect, "127.0.0.1", 0) as listener:
            task = asyncio.create_task(service.run())
            reader, writer = await asyncio.open_connection(*listener.sockets[0].getsockname())

            async def receive(kind):
                async with asyncio.timeout(2):
                    while True:
                        msg = json.loads(await reader.readline())
                        if msg["type"] == kind:
                            return msg

            async def send(ok=True, **msg):
                writer.write(encode(msg))
                self.assertEqual((await receive("ack"))["ok"], ok)

            try:
                await receive("state")
                await send(op="pause", value=True)
                first = await receive("state")
                second = await receive("state")
                self.assertGreater(second.pop("elapsed"), first.pop("elapsed"))
                self.assertEqual(first, second)
                await send(False, op="drive", id="boat", speed=-1, heading=10)
                await send(op="load", world="offshore")
                await send(op="drive", id="escort", heading=25, speed=5)
                state = await receive("state")
                self.assertEqual(state["world"], "offshore")
                self.assertEqual(state["entities"][1]["speed_cmd"], 5)
                self.assertGreater(state["tick"], 0)
            finally:
                writer.close()
                await writer.wait_closed()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
