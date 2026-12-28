"""
DVL 传感器仿真 - 多普勒速度仪

用于水下航行器导航:
- 4 波束 Janus 配置 (前后左右, 30° 倾斜)
- 测量对地/对水速度
- 底跟踪高度
- 高斯噪声
"""

import numpy as np
from typing import List, Optional


class DVLSensor:
    """
    多普勒速度仪 (Doppler Velocity Log) 仿真

    采用 4 波束 Janus 配置:
      波束 0: 前方 +x, 向下 -z (倾斜 30°)
      波束 1: 后方 -x, 向下 -z
      波束 2: 左方 -y, 向下 -z
      波束 3: 右方 +y, 向下 -z
    """

    def __init__(
        self,
        name: str,
        update_rate: float = 10.0,
        max_range: float = 200.0,
        min_range: float = 0.3,
        beam_count: int = 4,
        beam_angle_deg: float = 30.0,
        velocity_noise_stddev: float = 0.01,
        sound_speed: float = 1500.0,
        rng=None,
    ):
        self.rng = rng if rng is not None else np.random.default_rng()
        self.name = name
        self.update_rate = update_rate
        self.max_range = max_range
        self.min_range = min_range
        self.beam_count = beam_count
        self.beam_angle = np.radians(beam_angle_deg)
        self.velocity_noise_stddev = velocity_noise_stddev
        self.sound_speed = sound_speed

        # 波束方向 (体坐标系)
        # 每个波束用单位向量表示
        cos_a = np.cos(self.beam_angle)
        sin_a = np.sin(self.beam_angle)

        self.beam_directions = np.array([
            [ sin_a,  0,     -cos_a],   # 前
            [-sin_a,  0,     -cos_a],   # 后
            [ 0,     -sin_a, -cos_a],   # 左
            [ 0,      sin_a, -cos_a],   # 右
        ])

        # 测量值
        self.velocity = np.zeros(3, dtype=np.float64)
        self.altitude = 0.0
        self.beam_ranges = np.zeros(beam_count)
        self.beam_velocities = np.zeros(beam_count)

        # 底跟踪是否有效
        self.bottom_lock = False

        self.last_update_time = 0.0

    def update(
        self,
        position: np.ndarray,
        velocity: np.ndarray,
        orientation: np.ndarray,
        seabed_depth: float = 100.0,
        current_velocity: Optional[np.ndarray] = None,
        dt: float = 0.01,
    ):
        """
        更新 DVL 测量

        参数:
            position: 世界坐标 [x, y, z] (NED)
            velocity: 体坐标系速度 [u, v, w]
            orientation: 欧拉角 [roll, pitch, yaw]
            seabed_depth: 海底深度 (m, 正值)
            current_velocity: 洋流速度 (世界坐标, 可选)
            dt: 时间步长
        """
        depth = position[2]  # NED: z 向下为正
        height_above_seabed = seabed_depth - depth

        # 底跟踪检测
        self.bottom_lock = (self.min_range <= height_above_seabed <= self.max_range)

        if self.bottom_lock:
            self.altitude = height_above_seabed

            # 计算各波束的斜距
            for i in range(self.beam_count):
                beam_dir = self.beam_directions[i]
                # 垂直分量: cos(angle) = beam_dir[2] 的绝对值
                self.beam_ranges[i] = height_above_seabed / abs(beam_dir[2])

            # 多普勒频移测量速度
            # v_beam = v · d_beam + noise
            for i in range(self.beam_count):
                beam_dir = self.beam_directions[i]
                true_beam_vel = np.dot(velocity, beam_dir)
                self.beam_velocities[i] = true_beam_vel + self.rng.normal(
                    0, self.velocity_noise_stddev
                )

            # 从 4 波束速度重建 3D 速度 (最小二乘)
            vel_3d = np.linalg.lstsq(
                self.beam_directions, self.beam_velocities, rcond=None
            )[0]

            # 如果有洋流, 加上洋流影响 (DVL测的是对地速度, 这里是真实速度)
            if current_velocity is not None:
                pass  # DVL 测量对地速度, 洋流不影响

            self.velocity = vel_3d

        else:
            self.altitude = -1.0
            self.beam_ranges[:] = self.max_range
            self.beam_velocities[:] = 0.0
            self.velocity = np.zeros(3)

    def get_velocity(self) -> np.ndarray:
        return self.velocity.copy()

    def get_altitude(self) -> float:
        return self.altitude

    def get_beam_data(self) -> dict:
        return {
            'ranges': self.beam_ranges.tolist(),
            'velocities': self.beam_velocities.tolist(),
            'bottom_lock': self.bottom_lock,
        }

    def has_bottom_lock(self) -> bool:
        return self.bottom_lock

    def get_state(self) -> dict:
        return {
            'name': self.name,
            'velocity': self.velocity.tolist(),
            'altitude': self.altitude,
            'bottom_lock': self.bottom_lock,
            'beam_ranges': self.beam_ranges.tolist(),
        }
