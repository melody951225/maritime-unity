"""
Thor Fossen 船舶动力学模型核心实现

参考: T. I. Fossen, "Handbook of Marine Craft Hydrodynamics and Motion Control", Wiley, 2011.

6-DOF 运动方程:
    M * nu_dot + C(nu) * nu + D(nu) * nu + g(eta) = tau + tau_env

其中:
    M     = M_RB + M_A          (刚体惯性 + 附加质量矩阵)
    C(nu) = C_RB(nu) + C_A(nu)  (科里奥利/向心力矩阵)
    D(nu) = D_l + D_nl(nu)      (线性 + 非线性阻尼矩阵)
    g(eta)                       (重力/浮力恢复力)
    tau                          (推进器力)
    tau_env                      (环境力: 风/浪/流)
"""

import numpy as np
from typing import Optional


class FossenModel:
    """
    Fossen 6-DOF 船舶动力学模型

    支持水面船 (3-DOF: surge, sway, yaw) 和水下航行器 (6-DOF)
    """

    def __init__(
        self,
        mass: float,
        volume: float = 0.0,
        length: float = 1.0,
        inertia: Optional[np.ndarray] = None,
        center_of_gravity: Optional[np.ndarray] = None,
        center_of_buoyancy: Optional[np.ndarray] = None,
        added_mass: Optional[np.ndarray] = None,
        linear_damping: Optional[np.ndarray] = None,
        quadratic_damping: Optional[np.ndarray] = None,
        water_density: float = 1025.0,
        gravity: float = 9.81,
    ):
        self.mass = mass
        self.volume = volume
        self.length = length
        self.rho = water_density
        self.g = gravity

        # 重心和浮心 (体坐标系)
        self.rg = center_of_gravity if center_of_gravity is not None else np.zeros(3)
        self.rb = center_of_buoyancy if center_of_buoyancy is not None else np.array([0, 0, -0.02])

        # 惯性张量
        if inertia is not None:
            self.Ig = inertia
        else:
            # 默认: 简化的均匀椭球体
            self.Ig = np.diag([mass * 0.1, mass * 0.2, mass * 0.2])

        # 刚体质量矩阵 M_RB (6x6)
        self.M_RB = self._build_rigid_body_mass_matrix()

        # 附加质量矩阵 M_A (6x6)
        if added_mass is not None:
            if added_mass.shape == (6, 6):
                self.M_A = added_mass
            elif added_mass.shape == (6,):
                self.M_A = np.diag(added_mass)
            else:
                self.M_A = np.diag(added_mass.flatten()[:6])
        else:
            # 默认附加质量估算 (简化)
            self.M_A = np.diag([0.1 * mass, 0.2 * mass, 0.3 * mass,
                                 0.01 * mass, 0.02 * mass, 0.01 * mass])

        # 总质量矩阵
        self.M = self.M_RB + self.M_A
        self.M_inv = np.linalg.inv(self.M)

        # 线性阻尼系数
        if linear_damping is not None:
            self.D_l = np.diag(np.abs(np.array(linear_damping).flatten()[:6]))
        else:
            self.D_l = np.diag([10, 10, 10, 5, 5, 5]) * mass * 0.01

        # 二次阻尼系数
        if quadratic_damping is not None:
            self.D_q_coeffs = np.abs(np.array(quadratic_damping).flatten()[:6])
        else:
            self.D_q_coeffs = np.array([100, 200, 200, 50, 50, 50]) * mass * 0.001

    def _build_rigid_body_mass_matrix(self) -> np.ndarray:
        """构建 6x6 刚体质量矩阵 M_RB"""
        m = self.mass
        xg, yg, zg = self.rg

        M = np.zeros((6, 6))

        # 左上 3x3: 平移质量
        M[0, 0] = m
        M[1, 1] = m
        M[2, 2] = m

        # 右上 3x3: 质量-重心耦合
        M[0, 4] = m * zg
        M[0, 5] = -m * yg
        M[1, 3] = -m * zg
        M[1, 5] = m * xg
        M[2, 3] = m * yg
        M[2, 4] = -m * xg

        # 左下 3x3: 转置
        M[3, 1] = -m * zg
        M[3, 2] = m * yg
        M[4, 0] = m * zg
        M[4, 2] = -m * xg
        M[5, 0] = -m * yg
        M[5, 1] = m * xg

        # 右下 3x3: 转动惯量
        M[3:6, 3:6] = self.Ig

        return M

    def skew(self, v: np.ndarray) -> np.ndarray:
        """反对称矩阵 S(v)"""
        return np.array([
            [0, -v[2], v[1]],
            [v[2], 0, -v[0]],
            [-v[1], v[0], 0],
        ])

    def coriolis_rigid_body(self, nu: np.ndarray) -> np.ndarray:
        """
        刚体科里奥利矩阵 C_RB(nu)
        参考 Fossen (2011) 公式 3.46
        """
        v1 = nu[:3]  # [u, v, w]
        v2 = nu[3:]  # [p, q, r]
        m = self.mass

        C = np.zeros((6, 6))

        # 上右块
        S1 = self.skew(self.M_RB[:3, :3] @ v1 + self.M_RB[:3, 3:] @ v2)
        C[:3, 3:] = -S1

        # 下左块
        C[3:, :3] = -S1

        # 下右块
        S2 = self.skew(self.M_RB[3:, :3] @ v1 + self.M_RB[3:, 3:] @ v2)
        C[3:, 3:] = -S2

        return C

    def coriolis_added_mass(self, nu: np.ndarray) -> np.ndarray:
        """
        附加质量科里奥利矩阵 C_A(nu)
        参考 Fossen (2011) 公式 6.43
        """
        v1 = nu[:3]
        v2 = nu[3:]

        C = np.zeros((6, 6))

        S1 = self.skew(self.M_A[:3, :3] @ v1 + self.M_A[:3, 3:] @ v2)
        C[:3, 3:] = -S1
        C[3:, :3] = -S1

        S2 = self.skew(self.M_A[3:, :3] @ v1 + self.M_A[3:, 3:] @ v2)
        C[3:, 3:] = -S2

        return C

    def damping(self, nu: np.ndarray) -> np.ndarray:
        """
        计算阻尼力 D(nu) * nu
        D(nu) = D_l + D_nl(|nu|)
        """
        # 线性阻尼
        d_linear = self.D_l @ nu

        # 二次阻尼 (非线性)
        d_quadratic = self.D_q_coeffs * np.abs(nu) * nu

        return d_linear + d_quadratic

    def restoring_forces(self, eta: np.ndarray) -> np.ndarray:
        """
        重力/浮力恢复力 g(eta)
        参考 Fossen (2011) 公式 4.9

        eta: [x, y, z, phi, theta, psi]
        """
        phi = eta[3]
        theta = eta[4]

        W = self.mass * self.g           # 重力
        B = self.rho * self.g * self.volume  # 浮力

        xg, yg, zg = self.rg
        xb, yb, zb = self.rb

        cphi = np.cos(phi)
        sphi = np.sin(phi)
        cth = np.cos(theta)
        sth = np.sin(theta)

        g = np.array([
            (W - B) * sth,
            -(W - B) * cth * sphi,
            -(W - B) * cth * cphi,
            -(yg * W - yb * B) * cth * cphi + (zg * W - zb * B) * cth * sphi,
            (zg * W - zb * B) * sth + (xg * W - xb * B) * cth * cphi,
            -(xg * W - xb * B) * cth * sphi + (yg * W - yb * B) * sth,
        ])
        return g

    def compute_nu_dot(
        self,
        nu: np.ndarray,
        eta: np.ndarray,
        tau: np.ndarray,
        tau_env: Optional[np.ndarray] = None,
    ) -> np.ndarray:
        """
        计算加速度 nu_dot

        M * nu_dot = tau + tau_env - C(nu)*nu - D(nu)*nu - g(eta)

        参数:
            nu     : 体坐标系速度 [u, v, w, p, q, r]
            eta    : 世界坐标系位姿 [x, y, z, phi, theta, psi]
            tau    : 推进器力/力矩 [X, Y, Z, K, M, N]
            tau_env: 环境力 (风/浪/流)

        返回:
            nu_dot : 加速度 [u_dot, v_dot, w_dot, p_dot, q_dot, r_dot]
        """
        C_RB = self.coriolis_rigid_body(nu)
        C_A = self.coriolis_added_mass(nu)
        C = C_RB + C_A

        d = self.damping(nu)
        g = self.restoring_forces(eta)

        rhs = tau - C @ nu - d - g

        if tau_env is not None:
            rhs += tau_env

        nu_dot = self.M_inv @ rhs
        return nu_dot

    def compute_environmental_forces(
        self,
        eta: np.ndarray,
        nu: np.ndarray,
        wind_speed: float = 0.0,
        wind_direction: float = 0.0,
        current_speed: float = 0.0,
        current_direction: float = 0.0,
        wave_height: float = 0.0,
        wave_period: float = 5.0,
        sim_time: float = 0.0,
    ) -> np.ndarray:
        """
        计算环境力 (风/浪/流)

        简化模型:
        - 风力: 基于相对风速的二次阻力
        - 洋流: 通过修改相对速度实现
        - 波浪: 一阶波浪力 (简化正弦模型)
        """
        tau_env = np.zeros(6)
        psi = eta[5]

        # ---- 风力 ----
        if wind_speed > 0:
            wind_angle = wind_direction - psi
            V_w = wind_speed
            rho_air = 1.225  # kg/m^3
            A_front = 2.0    # 迎风面积估计 (m^2)
            A_side = 5.0     # 侧面积估计 (m^2)
            Cd = 0.8

            F_wind_x = 0.5 * rho_air * Cd * A_front * V_w**2 * np.cos(wind_angle)
            F_wind_y = 0.5 * rho_air * Cd * A_side * V_w**2 * np.sin(wind_angle)
            tau_env[0] += F_wind_x
            tau_env[1] += F_wind_y
            tau_env[5] += F_wind_y * self.length * 0.1  # 偏航力矩

        # ---- 洋流力 ----
        if current_speed > 0:
            current_angle = current_direction - psi
            V_c_x = current_speed * np.cos(current_angle)
            V_c_y = current_speed * np.sin(current_angle)

            # 相对速度修正产生的力
            Cd_water = 1.0
            A_wet = self.length * 0.5  # 水下湿面积估计
            tau_env[0] += 0.5 * self.rho * Cd_water * A_wet * (V_c_x - nu[0]) * abs(V_c_x - nu[0])
            tau_env[1] += 0.5 * self.rho * Cd_water * A_wet * (V_c_y - nu[1]) * abs(V_c_y - nu[1])

        # ---- 波浪力 (一阶) ----
        if wave_height > 0 and wave_period > 0:
            omega_w = 2.0 * np.pi / wave_period
            wave_force_amp = self.rho * self.g * wave_height * self.length * 0.1
            tau_env[2] += wave_force_amp * np.sin(omega_w * sim_time)         # 垂荡
            tau_env[3] += wave_force_amp * 0.3 * np.cos(omega_w * sim_time)   # 横摇
            tau_env[4] += wave_force_amp * 0.2 * np.sin(omega_w * sim_time + 0.5)  # 纵摇

        return tau_env

    def __repr__(self) -> str:
        return (f"FossenModel(mass={self.mass}, volume={self.volume}, "
                f"length={self.length})")
