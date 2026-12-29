"""
雷达传感器仿真

支持功能:
- 360° 扫描雷达仿真
- 距离/方位角测量
- 目标检测与跟踪
- 噪声模型 (距离/角度)
- RCS (雷达散射截面) 模拟
- 杂波模型
"""

import numpy as np
from .propagation import radar_snr_db
from typing import List, Optional


class RadarSensor:
    """
    雷达传感器仿真

    模拟海上雷达扫描, 输出目标的距离、方位角和 RCS 信息。
    """

    def __init__(
        self,
        name: str,
        max_range: float = 5000.0,
        min_range: float = 10.0,
        horizontal_fov: float = 360.0,
        vertical_fov: float = 30.0,
        range_resolution: float = 1.0,
        angular_resolution: float = 1.0,
        update_rate: float = 10.0,
        range_noise_stddev: float = 0.5,
        angle_noise_stddev: float = 0.1,
        rng=None, frequency=9.4e9, rpm=24,
    ):
        self.rng = rng if rng is not None else np.random.default_rng()
        self.name = name
        self.max_range = max_range
        self.min_range = min_range
        self.horizontal_fov = np.radians(horizontal_fov)
        self.vertical_fov = np.radians(vertical_fov)
        self.range_resolution = range_resolution
        self.angular_resolution = np.radians(angular_resolution)
        self.update_rate = update_rate
        self.range_noise_stddev = range_noise_stddev
        self.angle_noise_stddev = np.radians(angle_noise_stddev)

        # 扫描参数
        self.num_beams = int(np.radians(horizontal_fov) / self.angular_resolution)
        self.num_range_bins = int((max_range - min_range) / range_resolution)

        # PPI (平面位置指示器) 数据
        self.ppi_data = np.zeros((self.num_beams, self.num_range_bins), dtype=np.float32)

        # 检测到的目标列表
        self.detections = []

        # 跟踪器
        self.tracks = {}
        self.track_id_counter = 0

        # 杂波参数
        self.sea_clutter_level = 0.01
        self.rain_clutter_level = 0.0

        # 当前旋转角度 (用于动画)
        self.current_angle = 0.0
        self.frequency = frequency
        self.rotation_period_s = 60 / rpm
        self.rotation_speed = 2 * np.pi / self.rotation_period_s
        self.step_angle = self.rotation_speed / update_rate  # rad/s

    def set_clutter(self, sea_clutter: float = 0.01, rain_clutter: float = 0.0):
        """设置杂波级别"""
        self.sea_clutter_level = sea_clutter
        self.rain_clutter_level = rain_clutter

    def scan(
        self,
        radar_position: np.ndarray,
        radar_orientation: np.ndarray,
        target_positions: List[np.ndarray],
        target_rcs: Optional[List[float]] = None,
        render_ppi: bool = True, beam_center=0., beam_width=2*np.pi,
    ) -> list:
        """
        执行一次雷达扫描

        参数:
            radar_position: 雷达位置 [x, y, z]
            radar_orientation: 雷达姿态 [roll, pitch, yaw]
            target_positions: 目标位置列表
            target_rcs: 目标 RCS (m^2) 列表

        返回:
            检测列表, 每个元素 = {range, azimuth, elevation, rcs, snr, position}
        """
        if target_rcs is None:
            target_rcs = [10.0] * len(target_positions)

        psi = radar_orientation[2]  # 雷达朝向

        self.detections = []

        for i, (t_pos, rcs) in enumerate(zip(target_positions, target_rcs)):
            delta = t_pos - radar_position

            # 距离
            distance = np.linalg.norm(delta)
            if distance < self.min_range or distance > self.max_range:
                continue

            # 方位角 (相对雷达朝向)
            azimuth = np.arctan2(delta[1], delta[0]) - psi
            azimuth = np.arctan2(np.sin(azimuth), np.cos(azimuth))

            # 仰角
            horizontal_dist = np.sqrt(delta[0]**2 + delta[1]**2)
            elevation = np.arctan2(-delta[2], horizontal_dist)  # NED

            # FOV 检查
            if abs(azimuth) > self.horizontal_fov / 2:
                continue
            if abs(elevation) > self.vertical_fov / 2:
                continue

            offset = (azimuth-beam_center+np.pi) % (2*np.pi)-np.pi
            if not -beam_width/2 <= offset < beam_width/2:
                continue
            # 0.015 dB/km one-way clear air and empirical near-field clutter penalty.
            snr_db = radar_snr_db(distance, rcs, self.frequency) - .03*distance/1000
            snr_db -= 10*np.log10(1+10*self.sea_clutter_level*np.exp(-distance/250))

            # 检测概率 (基于 SNR): SNR>5dB时确定性检测
            if snr_db < 0:
                continue
            if snr_db < 10:
                detection_probability = 1.0 / (1.0 + np.exp(-0.5 * (snr_db - 5)))
                if self.rng.random() > detection_probability:
                    continue

            # 添加噪声
            measured_range = max(0., distance + self.rng.normal(0, self.range_noise_stddev))
            measured_azimuth = azimuth + self.rng.normal(0, self.angle_noise_stddev)
            measured_elevation = elevation + self.rng.normal(0, self.angle_noise_stddev)

            # 反算位置 (极坐标 -> 笛卡尔坐标)
            r_cos_el = measured_range * np.cos(measured_elevation)
            est_x = r_cos_el * np.cos(measured_azimuth + psi) + radar_position[0]
            est_y = r_cos_el * np.sin(measured_azimuth + psi) + radar_position[1]
            est_z = -measured_range * np.sin(measured_elevation) + radar_position[2]

            detection = {
                'target_index': i,
                'range': float(measured_range),
                'azimuth': float(measured_azimuth),
                'elevation': float(measured_elevation),
                'rcs': float(rcs),
                'snr_db': float(snr_db),
                'estimated_position': [float(est_x), float(est_y), float(est_z)],
                'true_position': t_pos.tolist(),
            }
            self.detections.append(detection)

        # 更新 PPI 数据
        if render_ppi:
            self._update_ppi(radar_position, radar_orientation, target_positions)

        return self.detections

    def _update_ppi(self, radar_position, radar_orientation, target_positions):
        """更新 PPI 显示数据"""
        # 衰减旧数据
        self.ppi_data *= 0.70

        psi = radar_orientation[2]

        for det in self.detections:
            r = det['range']
            az = det['azimuth']

            # 映射到 PPI 网格
            beam_idx = int((az + self.horizontal_fov / 2) / self.angular_resolution)
            range_idx = int((r - self.min_range) / self.range_resolution)

            if 0 <= beam_idx < self.num_beams and 0 <= range_idx < self.num_range_bins:
                self.ppi_data[beam_idx, range_idx] = max(
                    self.ppi_data[beam_idx, range_idx],
                    det['snr_db'] / 30.0,
                )

        # 添加海杂波
        if self.sea_clutter_level > 0:
            clutter = self.rng.exponential(self.sea_clutter_level, self.ppi_data.shape)
            # 近距离杂波更强
            range_weights = np.exp(-np.arange(self.num_range_bins) * self.range_resolution / 1000.0)
            clutter *= range_weights[np.newaxis, :]
            self.ppi_data += clutter.astype(np.float32)

        self.ppi_data = np.clip(self.ppi_data, 0, 1.0)

    def update_tracks(self, dt: float = 0.1):
        """
        简化的目标跟踪 (最近邻关联)
        """
        unmatched_dets = list(range(len(self.detections)))

        # 尝试关联已有航迹
        for tid, track in list(self.tracks.items()):
            best_det_idx = None
            best_dist = float('inf')

            for di in unmatched_dets:
                det = self.detections[di]
                pred_range = track['range'] + track.get('range_rate', 0) * dt
                dist = abs(det['range'] - pred_range) + abs(det['azimuth'] - track['azimuth']) * 100
                if dist < best_dist and dist < 50:
                    best_dist = dist
                    best_det_idx = di

            if best_det_idx is not None:
                det = self.detections[best_det_idx]
                alpha = 0.3
                track['range_rate'] = (det['range'] - track['range']) / max(dt, 1e-3)
                track['range'] = alpha * det['range'] + (1 - alpha) * track['range']
                track['azimuth'] = alpha * det['azimuth'] + (1 - alpha) * track['azimuth']
                track['age'] += 1
                track['missed'] = 0
                unmatched_dets.remove(best_det_idx)
            else:
                track['missed'] += 1
                if track['missed'] > 5:
                    del self.tracks[tid]

        # 新建航迹
        for di in unmatched_dets:
            det = self.detections[di]
            self.tracks[self.track_id_counter] = {
                'range': det['range'],
                'azimuth': det['azimuth'],
                'range_rate': 0.0,
                'age': 1,
                'missed': 0,
            }
            self.track_id_counter += 1

    def update(self, position: np.ndarray, orientation: np.ndarray,
               target_positions: List[np.ndarray]):
        """更新传感器"""
        self.scan(position, orientation, target_positions)
        self.update_tracks(1.0 / max(self.update_rate, 1))

    def get_detections(self) -> list:
        """获取当前扫描检测结果"""
        return self.detections.copy()

    def get_tracks(self) -> dict:
        """获取当前航迹"""
        return self.tracks.copy()

    def get_ppi_data(self) -> np.ndarray:
        """获取 PPI 显示数据"""
        return self.ppi_data.copy()
