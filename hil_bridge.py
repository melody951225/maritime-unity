"""Optional PX4 control bridge.

The default telemetry path remains read-only. This bridge sends local NED
velocity setpoints only when an operator explicitly creates the object.
"""
import time


class PX4ControlBridge:
    def __init__(self, port=14540, system=1, component=1):
        from pymavlink import mavutil
        self.link = mavutil.mavlink_connection(f"udpout:127.0.0.1:{port}")
        self.system = system
        self.component = component

    def send_velocity_ned(self, north, east, down, yaw=0.0):
        mask = 0b000011111000
        msg = self.link.mav.set_position_target_local_ned_encode(
            int(time.time() * 1000) & 0xFFFFFFFF, self.system, self.component,
            self.link.mavlink.MAV_FRAME_LOCAL_NED, mask,
            0, 0, 0, north, east, down, 0, 0, 0, yaw, 0)
        self.link.mav.send(msg)
