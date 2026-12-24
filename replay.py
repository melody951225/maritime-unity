"""Serve a JSONL snapshot stream at its recorded cadence."""
import argparse
import asyncio
import json
from pathlib import Path


async def replay(reader, writer, path):
    try:
        previous = None
        with path.open("rb") as stream:
            for line in stream:
                state = json.loads(line)
                now = state["elapsed"]
                if previous is not None:
                    await asyncio.sleep(max(0, now-previous))
                previous = now
                writer.write(line)
                await writer.drain()
            await reader.read(1)
    except ConnectionError:
        pass
    finally:
        writer.close()


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    async with await asyncio.start_server(lambda r,w: replay(r,w,args.file),
                                          "127.0.0.1", args.port) as server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
