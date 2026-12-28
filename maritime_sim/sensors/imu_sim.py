"""
IMU 传感器仿真 - 惯性测量单元

模拟加速度计和陀螺仪:
- 三轴加速度 (含重力分量)
- 三轴角速度
- 高斯噪声 + 随机游走偏置
- 温度漂移 (简化)
"""

import numpy as np
from typing import List, Optional


class IMUSensor:
    """IMU 惯性测量单元仿真"""

    def __init__(
        self,
        name: str,
        update_rate: float = 200.0,
        accel_noise_stddev: float = 0.01,
        accel_bias: float = 0.001,
        gyro_noise_stddev: float = 0.001,
        gyro_bias: float = 0.0001,
        gravity: float = 9.81,
        rng=None,
    ):
        self.rng = rng if rng is not None else np.random.default_rng()
        self.name = name
        self.update_rate = update_rate
        self.accel_noise_stddev = accel_noise_stddev
        self.accel_bias_init = accel_bias
        self.gyro_noise_stddev = gyro_noise_stddev
        self.gyro_bias_init = gyro_bias
        self.gravity = gravity

        # 偏置状态 (含随机游走)
        self.accel_bias = self.rng.normal(0, accel_bias, 3)
        self.gyro_bias = self.rng.normal(0, gyro_bias, 3)

        # 偏置游走速率
        self.accel_bias_walk = accel_bias * 0.01
        self.gyro_bias_walk = gyro_bias * 0.01

        # 当前测量值
        self.acceleration = np.zeros(3, dtype=np.float64)
        self.angular_velocity = np.zeros(3, dtype=np.float64)

        # 温度 (影响偏置)
        self.temperature = 25.0

        self.last_update_time = 0.0
        self.sim_time = 0.0

    def _world_to_body_accel(
        self,
        orientation: np.ndarray,
        world_accel: np.ndarray,
    ) -> np.ndarray:
        """将世界加速度转换到体坐标系"""
        phi, theta, psi = orientation
        cphi, sphi = np.cos(phi), np.sin(phi)
        cth, sth = np.cos(theta), np.sin(theta)
        cpsi, spsi = np.cos(psi), np.sin(psi)

        R = np.array([
            [cpsi * cth, spsi * cth, -sth],
            [cpsi * sth * sphi - spsi * cphi, spsi * sth * sphi + cpsi * cphi, cth * sphi],
            [cpsi * sth * cphi + spsi * sphi, spsi * sth * cphi - cpsi * sphi, cth * cphi],
        ])
        return R @ world_accel

    def update(
        self,
        position: np.ndarray,
        velocity: np.ndarray,
        orientation: np.ndarray,
        angular_velocity: np.ndarray,
        world_acceleration: Optional[np.ndarray] = None,
        dt: float = 0.01,
    ):
        """
        更新 IMU 测量

        参数:
            position: 世界坐标 [x, y, z]
            velocity: 体坐标系速度 [u, v, w]
            orientation: 欧拉角 [roll, pitch, yaw]
            angular_velocity: 体坐标系角速度 [p, q, r]
            world_acceleration: 世界坐标系加速度 (可选)
            dt: 时间步长
        """
        self.sim_time += dt

        # 重力向量 (NED: 向下为正)
        gravity_world = np.array([0.0, 0.0, self.gravity])

        if world_acceleration is not None:
            total_world_accel = world_acceleration + gravity_world
        else:
            total_world_accel = gravity_world

        # 体坐标系加速度
        body_accel = self._world_to_body_accel(orientation, total_world_accel)

        self.ideal_accel = body_accel.copy()
        # 添加噪声
        accel_noise = self.rng.normal(0, self.accel_noise_stddev, 3)
        gyro_noise = self.rng.normal(0, self.gyro_noise_stddev, 3)

        # 偏置随机游走
        self.accel_bias += self.rng.normal(0, self.accel_bias_walk * dt, 3)
        self.gyro_bias += self.rng.normal(0, self.gyro_bias_walk * dt, 3)

        # 温度效应 (简化: ±10°C 导致 5% 偏置变化)
        temp_factor = 1.0 + (self.temperature - 25.0) * 0.005

        self.acceleration = body_accel + accel_noise + self.accel_bias * temp_factor
        self.angular_velocity = angular_velocity + gyro_noise + self.gyro_bias * temp_factor

    def get_acceleration(self) -> np.ndarray:
        return self.acceleration.copy()

    def get_angular_velocity(self) -> np.ndarray:
        return self.angular_velocity.copy()

    def get_orientation_estimate(self, dt: float = 0.01) -> np.ndarray:
        """
        简易姿态估计 (陀螺仪积分)
        """
        phi, theta, psi = 0, 0, 0
        phi += self.angular_velocity[0] * dt
        theta += self.angular_velocity[1] * dt
        psi += self.angular_velocity[2] * dt
        return np.array([phi, theta, psi])

    def get_state(self) -> dict:
        return {
            'name': self.name,
            'acceleration': self.acceleration.tolist(),
            'angular_velocity': self.angular_velocity.tolist(),
            'temperature': self.temperature,
            'accel_bias': self.accel_bias.tolist(),
            'gyro_bias': self.gyro_bias.tolist(),
        }
