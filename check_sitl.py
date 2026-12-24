import subprocess
from telemetry import Receiver
import time
rx=Receiver(14540)
proc=subprocess.Popen(["bash","sitl.sh"],stdout=open(".work/sitl.log","w"),stderr=subprocess.STDOUT)
try:
    deadline=time.monotonic()+28
    while time.monotonic()<deadline:
        sample=rx.read()
        if sample:
            print(sample)
            break
        if proc.poll() is not None:
            raise RuntimeError("PX4 terminated")
        time.sleep(.05)
    else:
        raise TimeoutError("No NED telemetry")
finally:
    proc.terminate()
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()
