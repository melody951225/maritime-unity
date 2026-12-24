"""Print a live snapshot or send a command and wait for the next state."""
import argparse
import json
import socket

parser = argparse.ArgumentParser()
parser.add_argument("--port", type=int, default=8765)
parser.add_argument("--watch", action="store_true")
parser.add_argument("command", nargs="?")
args = parser.parse_args()
with socket.create_connection(("127.0.0.1", args.port), timeout=3) as conn:
    if args.command:
        conn.sendall((json.dumps(json.loads(args.command)) + "\n").encode())
    waiting = bool(args.command)
    try:
        for line in conn.makefile("rb"):
            frame = json.loads(line)
            if frame["type"] == "ack":
                if not frame["ok"]:
                    raise SystemExit(frame["error"])
                waiting = False
            elif not waiting:
                if not args.watch:
                    print(json.dumps(frame, indent=2))
                    break
                print(frame["world"], frame["time"], *[
                    f"{o['id']} {tuple(round(v,1) for v in o['ned'])}"
                    for o in frame["entities"]])
    except KeyboardInterrupt:
        pass
