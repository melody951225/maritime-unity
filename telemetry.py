"""Read-only local MAVLink input. No packets are sent to a flight controller."""
import time
import math

class Tracker:
    def __init__(self):
        self.last = {}

    def ingest(self, system, stamp, ned, now):
        if not all(math.isfinite(v) and abs(v)<1e6 for v in ned):
            return
        old = self.last.get(system)
        if old and now-old[0]<2 and stamp<=old[1]:
            return
        self.last[system]=(now,stamp,ned)

    def samples(self, now):
        return [dict(system=k,boot_ms=t,ned=p,age=now-r)
                for k,(r,t,p) in self.last.items() if now-r<2]


class Receiver(Tracker):
    def __init__(self, port):
        super().__init__()
        from pymavlink import mavutil
        self.link=mavutil.mavlink_connection("udpin:127.0.0.1:"+str(port))

    def read(self):
        for _ in range(256):
            m=self.link.recv_match(blocking=False)
            if m is None:
                break
            if m.get_type()=="LOCAL_POSITION_NED":
                self.ingest(m.get_srcSystem(),m.time_boot_ms,[m.x,m.y,m.z],time.monotonic())
        return self.samples(time.monotonic())
