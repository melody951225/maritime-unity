"""
GPS 传感器仿真 - 全球定位系统

模拟 GNSS 接收器:
- 经纬度/高程
- 对地速度 (NED)
- 卫星数量
- HDOP/VDOP 精度因子
- 高斯噪声
"""

import numpy as np
from typing import List, Optional


class GPSSensor:
    """
    GPS / GNSS 传感器仿真

    输出:
    - latitude, longitude (度)
    - altitude (米, WGS84)
    - velocity_ned (m/s)
    - 精度因子 (DOP)
    """

    # WGS84 地球参数
    WGS84_A = 6378137.0           # 半长轴 (m)
    WGS84_F = 1.0 / 298.257223563  # 扁率
    WGS84_E2 = 2 * WGS84_F - WGS84_F ** 2  # 第一偏心率平方

    def __init__(
        self,
        name: str,
        update_rate: float = 5.0,
        horizontal_noise_stddev: float = 1.0,
        vertical_noise_stddev: float = 2.0,
        velocity_noise_stddev: float = 0.05,
        ref_lat: float = 30.0,
        ref_lon: float = 120.0,
        ref_alt: float = 0.0,
        rng=None,
    ):
        self.rng = rng if rng is not None else np.random.default_rng()
        self.name = name
        self.update_rate = update_rate
        self.horizontal_noise_stddev = horizontal_noise_stddev
        self.vertical_noise_stddev = vertical_noise_stddev
        self.velocity_noise_stddev = velocity_noise_stddev

        # 参考点 (ENU 原点)
        self.ref_lat = np.radians(ref_lat)
        self.ref_lon = np.radians(ref_lon)
        self.ref_alt = ref_alt

        # 参考点子午线曲率半径
        self.Rm = self._meridional_radius(self.ref_lat)
        self.Rn = self._normal_radius(self.ref_lat)

        # 卫星几何
        self.num_satellites = 12
        self.hdop = 1.2
        self.vdop = 1.8

        # 测量值
        self.latitude = ref_lat
        self.longitude = ref_lon
        self.altitude = ref_alt
        self.velocity_ned = np.zeros(3, dtype=np.float64)

        # 卫星状态
        self.satellite_ids = list(range(1, self.num_satellites + 1))
        self.satellite_snr = self.rng.uniform(30, 50, self.num_satellites)

        self.last_update_time = 0.0
        self.fix_type = 3  # 3D fix

    def _meridional_radius(self, lat: float) -> float:
        """子午线曲率半径"""
        sin_lat = np.sin(lat)
        return self.WGS84_A * (1 - self.WGS84_E2) / (1 - self.WGS84_E2 * sin_lat ** 2) ** 1.5

    def _normal_radius(self, lat: float) -> float:
        """卯酉线曲率半径"""
        sin_lat = np.sin(lat)
        return self.WGS84_A / np.sqrt(1 - self.WGS84_E2 * sin_lat ** 2)

    def _ned_to_geodetic(self, north: float, east: float, down: float):
        """NED 偏移转经纬度"""
        lat = self.ref_lat + north / self.Rm
        lon = self.ref_lon + east / (self.Rn * np.cos(self.ref_lat))
        alt = self.ref_alt - down
        return np.degrees(lat), np.degrees(lon), alt

    def update(
        self,
        position: np.ndarray,
        velocity: np.ndarray,
        orientation: Optional[np.ndarray] = None,
        dt: float = 0.01,
    ):
        """
        更新 GPS 测量

        参数:
            position: NED 位置 [x, y, z] (相对参考点)
            velocity: 体坐标系速度 [u, v, w] (或 NED 速度)
            orientation: 欧拉角 (可选, 用于速度转换)
            dt: 时间步长
        """
        north, east, down = position[0], position[1], position[2]

        # 添加噪声
        north_noisy = north + self.rng.normal(0, self.horizontal_noise_stddev)
        east_noisy = east + self.rng.normal(0, self.horizontal_noise_stddev)
        down_noisy = down + self.rng.normal(0, self.vertical_noise_stddev)

        self.latitude, self.longitude, self.altitude = self._ned_to_geodetic(
            north_noisy, east_noisy, down_noisy
        )

        # 速度 (添加噪声)
        self.velocity_ned = velocity + self.rng.normal(
            0, self.velocity_noise_stddev, 3
        )

        # 更新 DOP (模拟变化)
        self.hdop = max(0.5, self.hdop + self.rng.normal(0, 0.05))
        self.vdop = max(0.8, self.vdop + self.rng.normal(0, 0.08))

        # 更新卫星 SNR
        self.satellite_snr += self.rng.normal(0, 0.5, self.num_satellites)
        self.satellite_snr = np.clip(self.satellite_snr, 20, 55)

    def get_position_geodetic(self) -> tuple:
        """获取经纬度高程 (度, 度, 米)"""
        return self.latitude, self.longitude, self.altitude

    def get_velocity_ned(self) -> np.ndarray:
        return self.velocity_ned.copy()

    def get_fix_info(self) -> dict:
        return {
            'fix_type': self.fix_type,
            'num_satellites': self.num_satellites,
            'hdop': self.hdop,
            'vdop': self.vdop,
            'satellite_ids': self.satellite_ids,
            'satellite_snr': self.satellite_snr.tolist(),
        }

    def get_state(self) -> dict:
        return {
            'name': self.name,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'altitude': self.altitude,
            'velocity_ned': self.velocity_ned.tolist(),
            'hdop': self.hdop,
            'vdop': self.vdop,
            'num_satellites': self.num_satellites,
        }
