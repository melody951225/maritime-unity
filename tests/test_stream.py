import asyncio
import json
import tempfile
import time
import unittest
from pathlib import Path
from replay import replay
from server import Server
from telemetry import Tracker


class Data(unittest.IsolatedAsyncioTestCase):
    def test_dropout(self):
        t=Tracker()
        t.ingest(1,200,[1,2,3],5)
        t.ingest(1,100,[0,0,0],5.1)
        self.assertEqual(t.samples(6)[0]['ned'],[1,2,3])
        self.assertFalse(t.samples(7.1))
        t.ingest(1,10,[1,2,4],8)
        self.assertEqual(t.samples(8)[0]['boot_ms'],10)

    async def test_record(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"run"
            with p.open("xb") as f:
                task=asyncio.create_task(Server(record=f).run())
                await asyncio.sleep(.45)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError):
                    await task
            lines=p.read_bytes().splitlines(True)
            self.assertGreaterEqual(len(lines),2)
            async with await asyncio.start_server(lambda r,w:replay(r,w,p),"127.0.0.1",0) as listener:
                reader, writer=await asyncio.open_connection(*listener.sockets[0].getsockname())
                for line in lines:
                    self.assertEqual(await asyncio.wait_for(reader.readline(),2),line)
                writer.close()
                await writer.wait_closed()

    def test_alignment(self):
        from compare import evaluate
        frames = [json.dumps(dict(paused=False,elapsed=i,entities=[dict(id="air",ned=[i,1,1])],
                  telemetry=[dict(system=1,ned=[i,0,1],age=.02)])) for i in range(3)]
        self.assertEqual(evaluate(frames,"air",1,[0,1,0])["position_rmse_m"],0)
        self.assertEqual(evaluate(frames,"air",1,[0,0,0])["position_rmse_m"],1)
