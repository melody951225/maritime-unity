"""Bounded reduced multirotor control and Fossen-style ROV 6-DOF force integration."""

import math
import numpy as np
from geometry import rotation


class Marine6DOF:
    def __init__(self, profile, position, attitude, dt):
        self.profile = profile
        self.dt = dt
        d = profile["dynamics"]
        p = profile["physics"]
        self.kind = profile["kind"]
        self.mass = float(p["mass"])
        self.att = np.array(attitude, dtype=float)
        self.pos = np.array(position, dtype=float)
        self.v = np.zeros(3)
        self.omega = np.zeros(3)
        self.integral = np.zeros(3)
        self.acceleration = np.zeros(3)
        self.inertia = np.asarray(p["inertia"], float)
        self.max_speed = float(d["max_speed"])
        self.max_vertical = float(d["max_vertical_speed"])
        self.max_yaw = math.radians(float(d["max_yaw_rate_deg"]))
        self.kv = np.asarray(d["velocity_kp"], float)
        if self.kind == "UUV":
            self.added = np.asarray(d["added_mass"], float)
            self.dlin = np.asarray(d["linear_damping"], float)
            self.dquad = np.asarray(d["quadratic_damping"], float)
            self.maxforce = float(d["max_thruster_force"])
            self.maxmoment = float(d["max_yaw_moment"])
            self.buoyancy = float(d["buoyancy_newtons"])
        else:
            self.maxforce = float(d["max_thrust"])
            self.drag = np.asarray(d["linear_drag"], float)
            self.arm = float(d["arm_length"])
            self.max_tilt = math.radians(float(d["max_tilt_deg"]))
            self.att_tau = float(d["attitude_time_constant"])
            self.ki = np.asarray(d["velocity_ki"], float)

    def step(self, speed, heading_deg, depth_setpoint):
        dt = self.dt
        desired_yaw = math.radians(heading_deg) % math.tau
        R = rotation(self.att)
        speed = min(speed, self.max_speed)
        target = np.array(
            [
                speed * math.cos(desired_yaw),
                speed * math.sin(desired_yaw),
                np.clip(
                    depth_setpoint - self.pos[2], -self.max_vertical, self.max_vertical
                ),
            ]
        )
        yaw_rate = np.clip(
            2 * math.remainder(desired_yaw - self.att[2], math.tau),
            -self.max_yaw,
            self.max_yaw,
        )
        previous = R @ self.v
        if self.kind == "UUV":
            # Diagonal rigid + added inertia. Body momentum balances in FRD.
            nu = np.r_[self.v, self.omega]
            mass = np.r_[self.mass + self.added[:3], self.inertia + self.added[3:]]
            damping = (self.dlin + self.dquad * np.abs(nu)) * nu
            linear, angular = np.split(mass * nu, 2)
            coriolis = np.r_[
                np.cross(self.omega, linear),
                np.cross(self.v, linear) + np.cross(self.omega, angular),
            ]
            desired = R.T @ target
            feedforward = (self.dlin[:3] + self.dquad[:3] * np.abs(desired)) * desired
            weight = R[2, :] * (self.mass * 9.80665 - self.buoyancy)
            force = np.clip(
                feedforward + mass[:3] * self.kv * (desired - self.v) - weight,
                -self.maxforce,
                self.maxforce,
            )
            moment = np.r_[
                np.clip(
                    -6 * np.sin(self.att[:2]) - 1.4 * self.omega[:2] + coriolis[3:5],
                    -self.maxmoment,
                    self.maxmoment,
                ),
                np.clip(
                    2 * (yaw_rate - self.omega[2]), -self.maxmoment, self.maxmoment
                ),
            ]
            nu += dt * (np.r_[force + weight, moment] - damping - coriolis) / mass
            self.v, self.omega = np.split(nu, 2)
        else:
            error = target - previous
            self.integral = np.clip(self.integral + error * dt, -3, 3)
            a = np.clip(
                self.kv * error
                + self.ki * self.integral
                + self.drag * previous / self.mass,
                -5,
                5,
            )
            psi = self.att[2]
            z = 9.80665 - a[2]
            roll = math.atan2(a[1] * math.cos(psi) - a[0] * math.sin(psi), z)
            pitch = math.atan2(-a[0] * math.cos(psi) - a[1] * math.sin(psi), z)
            refs = np.clip([roll, pitch], -self.max_tilt, self.max_tilt)
            rates = np.r_[
                np.clip((refs - self.att[:2]) / self.att_tau, -2.2, 2.2), yaw_rate
            ]
            limit = self.maxforce * self.arm / 2
            moment = np.clip((rates - self.omega) * self.inertia / 0.07, -limit, limit)
            self.omega += (
                dt
                * (moment - np.cross(self.omega, self.inertia * self.omega))
                / self.inertia
            )
            thrust = np.clip(self.mass * z / max(0.25, R[2, 2]), 0, self.maxforce)
            accel = (
                np.array([0.0, 0.0, 9.80665])
                - (R[:, 2] * thrust + self.drag * previous) / self.mass
            )
        # Body angular velocity to ZYX Euler derivatives.
        phi, theta, _ = self.att
        p, q, r = self.omega
        yaw_dot = (q * math.sin(phi) + r * math.cos(phi)) / max(0.05, math.cos(theta))
        self.att += dt * np.array(
            [
                p + yaw_dot * math.sin(theta),
                q * math.cos(phi) - r * math.sin(phi),
                yaw_dot,
            ]
        )
        self.att[1] = np.clip(self.att[1], -1.48, 1.48)
        self.att[2] = math.remainder(self.att[2], math.tau)
        axes = rotation(self.att)
        if self.kind == "UAV":
            self.v = axes.T @ (previous + dt * accel)
        velocity = axes @ self.v
        self.acceleration = (velocity - previous) / dt
        self.pos += dt * velocity
        return self.pos, self.att, self.v, self.omega
