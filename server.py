"""Local newline-delimited JSON stream, one writer per connected client."""
import argparse
import asyncio
import json

from simulation import HZ, Simulation


def encode(data):
    return (json.dumps(data, default=lambda x: x.tolist(), allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


class Server:
    def __init__(self, world="harbor", record=None):
        self.record = record
        self.receiver = None
        self.sim = Simulation(world)
        self.clients = set()

    async def connect(self, reader, writer):
        self.clients.add(writer)
        try:
            while line := await reader.readline():
                try:
                    self.sim.command(json.loads(line))
                    reply = dict(type="ack", ok=True)
                except (ValueError, KeyError, TypeError, OSError, RecursionError, OverflowError) as exc:
                    reply = dict(type="ack", ok=False, error=str(exc))
                writer.write(encode(reply))
                await writer.drain()
        except (OSError, ValueError):
            pass
        finally:
            self.clients.discard(writer)
            writer.close()

    async def run(self):
        loop = asyncio.get_running_loop()
        deadline = origin = loop.time()
        sim_credit = 0.0
        counter = 0
        while True:
            counter += 1
            if self.sim.paused:
                sim_credit = 0.0
            else:
                sim_credit += self.sim.time_scale
                while sim_credit >= 1.0:
                    self.sim.step()
                    sim_credit -= 1.0
            telemetry = self.receiver.read() if self.receiver else []
            if counter % 5 == 0 and (self.clients or self.record):
                packet = encode(dict(self.sim.frame(), telemetry=telemetry, mavlink_enabled=self.receiver is not None, elapsed=loop.time()-origin))
                if self.record:
                    self.record.write(packet)
                    self.record.flush()
                for client in self.clients.copy():
                    if client.is_closing():
                        self.clients.discard(client)
                    elif client.transport.get_write_buffer_size() < 131072:
                        client.write(packet)
            deadline = max(deadline + 1/HZ, loop.time())
            await asyncio.sleep(deadline - loop.time())


async def main(args):
    service = Server(args.world, args.record)
    if args.mavlink:
        from telemetry import Receiver
        service.receiver = Receiver(args.mavlink)
    async with await asyncio.start_server(service.connect, "127.0.0.1", args.port):
        print(f"{args.world} | TCP 127.0.0.1:{args.port} | Ctrl+C to exit", flush=True)
        await service.run()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mavlink", type=int)
    parser.add_argument("--record", type=argparse.FileType("xb"))
    parser.add_argument("--world", default="harbor")
    parser.add_argument("--port", type=int, default=8765)
    try:
        asyncio.run(main(parser.parse_args()))
    except KeyboardInterrupt:
        pass
