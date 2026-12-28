"""Shared six degree of freedom state contract.

The USV uses the full Fossen integrator today. UAV and UUV use their existing
platform specific integrators while exposing the same eta/nu state arrays. A
future vehicle model can replace the integrator without changing the state
stream or Unity client.
"""
import numpy as np


class SixDOFState:
    def __init__(self, position, attitude, dt):
        self.dt = float(dt)
        self.eta = np.zeros(6, dtype=float)
        self.nu = np.zeros(6, dtype=float)
        self.eta[:3] = position
        self.eta[3:] = attitude

    def sync(self, position, attitude, velocity, angular_velocity):
        self.eta[:3] = position
        self.eta[3:] = attitude
        self.nu[:3] = velocity
        self.nu[3:] = angular_velocity

    def frame(self, model):
        return {"model": model, "eta": self.eta.tolist(), "nu": self.nu.tolist()}
