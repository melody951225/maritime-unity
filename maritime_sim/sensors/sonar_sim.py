"""
声纳传感器仿真 - 前视声纳 (FLS) / 多波束声纳

支持功能:
- 前视声纳成像
- 声波传播模型 (吸收衰减)
- 多路径效应 (简化)
- 散斑噪声
- 水下目标探测
"""

import numpy as np
from .propagation import sound_speed, absorption_db_km
from typing import List, Optional


class SonarSensor:
    """
    前视声纳 (Forward Looking Sonar) 仿真

    模拟水下声纳扫描, 输出声纳图像和目标探测结果。
    """

    def __init__(
        self,
        name: str,
        max_range: float = 200.0,
        min_range: float = 0.5,
        horizontal_fov: float = 130.0,
        vertical_fov: float = 20.0,
        beam_count: int = 512,
        update_rate: float = 5.0,
        frequency: float = 150e3,
        sound_speed: float = 1500.0,
        absorption_coeff: float = 0.001,
        rng=None,
    ):
        self.rng = rng if rng is not None else np.random.default_rng()
        self.name = name
        self.max_range = max_range
        self.min_range = min_range
        self.horizontal_fov = np.radians(horizontal_fov)
        self.vertical_fov = np.radians(vertical_fov)
        self.beam_count = beam_count
        self.update_rate = update_rate
        self.frequency = frequency
        self.temperature, self.salinity, self.water_depth, self.ph = 10.,35.,0.,8.
        self.sound_speed = sound_speed
        self.absorption_coeff = absorption_coeff  # dB/m

        # 距离分辨率
        self.range_bins = 256
        self.range_resolution = (max_range - min_range) / self.range_bins

        # 声纳图像 (极坐标: beam x range)
        self.sonar_image = np.zeros((beam_count, self.range_bins), dtype=np.float32)

        # 笛卡尔声纳图像 (用于可视化)
        self.cart_image_size = 512
        self.cart_image = np.zeros(
            (self.cart_image_size, self.cart_image_size), dtype=np.float32
        )

        # 检测结果
        self.detections = []

        # 散斑噪声参数
        self.speckle_intensity = 0.1

        # 波束方向角
        self.beam_angles = np.linspace(
            -self.horizontal_fov / 2,
            self.horizontal_fov / 2,
            beam_count,
        )

    def propagation_loss(self, distance: float) -> float:
        """
        声波传播损失 (dB)

        TL = 20*log10(r) + alpha*r

        其中:
            20*log10(r) : 几何扩展损失
            alpha*r     : 吸收损失
        """
        if distance <= 0:
            return 0.0
        tl = 20.0 * np.log10(max(distance, 0.1)) + self.absorption_coeff * distance
        return tl

    def target_strength(self, rcs: float = 1.0) -> float:
        """
        目标强度 TS (dB)
        简化模型: TS = 10*log10(rcs / (4*pi))
        """
        return 10.0 * np.log10(max(rcs, 1e-6) / (4 * np.pi))

    def scan(
        self,
        sonar_position: np.ndarray,
        sonar_orientation: np.ndarray,
        target_positions: List[np.ndarray],
        target_reflectivities: Optional[List[float]] = None,
        seabed_depth: float = 100.0,
    ) -> list:
        """
        执行一次声纳扫描

        参数:
            sonar_position: 声纳位置 [x, y, z]
            sonar_orientation: 声纳姿态 [roll, pitch, yaw]
            target_positions: 目标位置列表
            target_reflectivities: 目标反射率列表 (0-1)
            seabed_depth: 海底深度 (m, 正值)

        返回:
            检测列表
        """
        self.sound_speed = sound_speed(self.temperature,self.salinity,self.water_depth)
        self.absorption_coeff = absorption_db_km(self.frequency,self.temperature,self.salinity,self.water_depth,self.ph)/1000
        if target_reflectivities is None:
            target_reflectivities = [0.8] * len(target_positions)

        psi = sonar_orientation[2]
        pitch = sonar_orientation[1]

        # 清空声纳图像
        self.sonar_image = np.zeros_like(self.sonar_image)
        self.detections = []

        # ---- 渲染目标回波 ----
        for i, (t_pos, refl) in enumerate(zip(target_positions, target_reflectivities)):
            delta = t_pos - sonar_position

            # 水平距离和角度
            horiz_dist = np.sqrt(delta[0]**2 + delta[1]**2)
            distance = np.linalg.norm(delta)

            if distance < self.min_range or distance > self.max_range:
                continue

            # 方位角 (相对声纳朝向)
            azimuth = np.arctan2(delta[1], delta[0]) - psi
            azimuth = np.arctan2(np.sin(azimuth), np.cos(azimuth))

            # FOV 检查
            if abs(azimuth) > self.horizontal_fov / 2:
                continue

            # 仰角
            elevation = np.arctan2(-delta[2], horiz_dist)
            if refl<=0 or abs(elevation - pitch) > self.vertical_fov/2:
                continue

            # 声纳方程: SL - 2*TL + TS > DT
            tl = self.propagation_loss(distance)
            ts = self.target_strength(refl * 10)  # 反射率 -> RCS
            echo_level = 200 - 2 * tl + ts  # SL=200dB (典型)

            # 信噪比
            noise_level = 60  # 环境噪声 (dB)
            snr = echo_level - noise_level

            if snr < 8:
                continue

            # 映射到声纳图像
            beam_idx = int((azimuth + self.horizontal_fov / 2) / self.horizontal_fov * self.beam_count)
            range_idx = int((distance - self.min_range) / self.range_resolution)

            beam_idx = np.clip(beam_idx, 0, self.beam_count - 1)
            range_idx = np.clip(range_idx, 0, self.range_bins - 1)

            # 回波强度 (归一化)
            intensity = np.clip(snr / 40.0, 0, 1.0) * refl

            # 波束展宽 (目标在多个 beam 上有回波)
            beam_width = max(1, int(3 * self.max_range / max(distance, 1)))
            range_width = max(1, int(2))

            for db in range(-beam_width, beam_width + 1):
                for dr in range(-range_width, range_width + 1):
                    bi = beam_idx + db
                    ri = range_idx + dr
                    if 0 <= bi < self.beam_count and 0 <= ri < self.range_bins:
                        spread = np.exp(-(db**2 + dr**2) / max(beam_width, 1))
                        self.sonar_image[bi, ri] = max(
                            self.sonar_image[bi, ri],
                            intensity * spread,
                        )

            self.detections.append({
                'target_index': i,
                'range': float(max(0.,distance+self.rng.normal(0,self.range_resolution/4))),
                'delay_s': float(2*distance/self.sound_speed),
                'tl_db': float(tl),
                'azimuth': float(azimuth+self.rng.normal(0,self.horizontal_fov/self.beam_count/2)),
                'intensity': float(intensity),
                'snr_db': float(snr),
                'beam_index': int(beam_idx),
                'range_index': int(range_idx),
            })

        # ---- 海底回波 ----
        self._add_seabed_echo(sonar_position, sonar_orientation, seabed_depth)

        # ---- 散斑噪声 ----
        speckle = self.rng.exponential(self.speckle_intensity, self.sonar_image.shape)
        self.sonar_image += speckle.astype(np.float32)

        # ---- 距离衰减 ----
        range_atten = np.exp(
            -self.absorption_coeff *
            np.linspace(self.min_range, self.max_range, self.range_bins)
        )
        self.sonar_image *= range_atten[np.newaxis, :]

        self.sonar_image = np.clip(self.sonar_image, 0, 1.0)

        # 转换为笛卡尔图像
        self._polar_to_cartesian()

        return self.detections

    def _add_seabed_echo(self, sonar_position, sonar_orientation, seabed_depth):
        """添加海底回波"""
        sonar_depth = sonar_position[2]  # NED: z 向下为正
        height_above_seabed = seabed_depth - sonar_depth

        if height_above_seabed <= 0:
            return

        pitch = sonar_orientation[1]

        # 海底距离对所有波束相同 (平坦海底假设), 向量化处理
        slant_range = height_above_seabed / max(np.cos(pitch + 0.1), 0.01)
        if self.min_range <= slant_range <= self.max_range:
            ri = int((slant_range - self.min_range) / self.range_resolution)
            if 0 <= ri < self.range_bins:
                bottom_refl = 0.3 + 0.1 * self.rng.random()
                self.sonar_image[:, ri] = np.maximum(
                    self.sonar_image[:, ri], bottom_refl
                )

    def _polar_to_cartesian(self):
        """极坐标声纳图像转笛卡尔坐标 (numpy 向量化, 无 Python 嵌套循环)"""
        size = self.cart_image_size
        self.cart_image = np.zeros((size, size), dtype=np.float32)
        center = size // 2

        # 只处理有信号的像素 (> 0.01)
        mask = self.sonar_image > 0.01          # shape (beam_count, range_bins)
        bi_idx, ri_idx = np.where(mask)
        if bi_idx.size == 0:
            return

        angles  = self.beam_angles[bi_idx]      # (N,)
        r_norm  = ri_idx / self.range_bins       # (N,)
        xs = (center + r_norm * center * np.sin(angles)).astype(np.int32)
        ys = (center - r_norm * center * np.cos(angles)).astype(np.int32)

        valid = (xs >= 0) & (xs < size) & (ys >= 0) & (ys < size)
        xs, ys = xs[valid], ys[valid]
        vals   = self.sonar_image[bi_idx[valid], ri_idx[valid]]

        # 向量化 max-accumulation
        np.maximum.at(self.cart_image, (ys, xs), vals)

    def update(self, position: np.ndarray, orientation: np.ndarray,
               target_positions: List[np.ndarray]):
        """更新传感器"""
        self.scan(position, orientation, target_positions)

    def get_sonar_image(self) -> np.ndarray:
        """获取极坐标声纳图像 (beam x range)"""
        return self.sonar_image.copy()

    def get_cartesian_image(self) -> np.ndarray:
        """获取笛卡尔声纳图像"""
        return self.cart_image.copy()

    def get_detections(self) -> list:
        """获取检测结果"""
        return self.detections.copy()
