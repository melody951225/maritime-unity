"""
动力学基类 - 所有平台 (UAV/USV/UUV) 的公共接口
"""

import numpy as np
from abc import ABC, abstractmethod
from typing import Optional


class BaseDynamics(ABC):
    """
    6-DOF 刚体动力学基类

    状态向量:
        position    : [x, y, z]        (NED 坐标系, m)
        orientation : [roll, pitch, yaw] (欧拉角, rad)
        velocity    : [u, v, w]        (体坐标系线速度, m/s)
        angular_vel : [p, q, r]        (体坐标系角速度, rad/s)
    """

    def __init__(
        self,
        name: str,
        mass: float,
        position: list,
        orientation: list,
        dt: float = 0.01,
    ):
        self.name = name
        self.mass = mass
        self.dt = dt

        # 状态
        self.position = np.array(position, dtype=np.float64)
        self.orientation = np.array(orientation, dtype=np.float64)
        self.velocity = np.zeros(3, dtype=np.float64)
        self.angular_velocity = np.zeros(3, dtype=np.float64)

        # 6-DOF 广义状态 [eta, nu]
        # eta = [x, y, z, roll, pitch, yaw]  (世界坐标)
        # nu  = [u, v, w, p, q, r]           (体坐标)
        self.eta = np.zeros(6, dtype=np.float64)
        self.eta[:3] = self.position
        self.eta[3:] = self.orientation

        self.nu = np.zeros(6, dtype=np.float64)

        # 外力/力矩
        self.force = np.zeros(3, dtype=np.float64)
        self.torque = np.zeros(3, dtype=np.float64)
        self.tau = np.zeros(6, dtype=np.float64)  # 广义力 [X, Y, Z, K, M, N]

        # 惯性矩阵
        self.inertia = np.eye(3, dtype=np.float64)

        # 仿真时间
        self.sim_time = 0.0

    def rotation_matrix(self, phi: float, theta: float, psi: float) -> np.ndarray:
        """
        计算从体坐标系到世界坐标系的旋转矩阵 R(phi, theta, psi)
        使用 ZYX 欧拉角约定
        """
        cphi = np.cos(phi)
        sphi = np.sin(phi)
        cth = np.cos(theta)
        sth = np.sin(theta)
        cpsi = np.cos(psi)
        spsi = np.sin(psi)

        R = np.array([
            [cpsi * cth, cpsi * sth * sphi - spsi * cphi, cpsi * sth * cphi + spsi * sphi],
            [spsi * cth, spsi * sth * sphi + cpsi * cphi, spsi * sth * cphi - cpsi * sphi],
            [-sth,       cth * sphi,                       cth * cphi],
        ])
        return R

    def euler_rate_matrix(self, phi: float, theta: float) -> np.ndarray:
        """
        欧拉角速率变换矩阵 T(phi, theta)
        将体坐标系角速度 [p, q, r] 转换为欧拉角速率 [dphi, dtheta, dpsi]
        """
        cphi = np.cos(phi)
        sphi = np.sin(phi)
        cth = np.cos(theta)
        tth = np.tan(theta)

        if abs(cth) < 1e-10:
            cth = 1e-10  # 避免奇异点

        T = np.array([
            [1, sphi * tth,  cphi * tth],
            [0, cphi,       -sphi],
            [0, sphi / cth,  cphi / cth],
        ])
        return T

    def jacobian(self) -> np.ndarray:
        """
        计算 6-DOF 运动学雅可比矩阵 J(eta)
        eta_dot = J(eta) * nu
        """
        phi, theta, psi = self.eta[3], self.eta[4], self.eta[5]

        R = self.rotation_matrix(phi, theta, psi)
        T = self.euler_rate_matrix(phi, theta)

        J = np.zeros((6, 6))
        J[:3, :3] = R
        J[3:, 3:] = T
        return J

    def set_control_input(self, tau: np.ndarray):
        """设置控制输入 (广义力)"""
        self.tau = np.array(tau, dtype=np.float64)

    def apply_force(self, force: np.ndarray, torque: Optional[np.ndarray] = None):
        """施加外力和力矩"""
        self.force = np.array(force, dtype=np.float64)
        if torque is not None:
            self.torque = np.array(torque, dtype=np.float64)

    @abstractmethod
    def compute_forces(self) -> np.ndarray:
        """
        计算作用在平台上的所有力和力矩
        返回广义力向量 tau = [X, Y, Z, K, M, N]
        子类必须实现
        """
        pass

    def step(self):
        """执行一步仿真更新 (RK4 积分)"""
        tau_total = self.compute_forces()

        # 简化: 使用欧拉前向积分
        # M * nu_dot = tau_total
        # eta_dot = J(eta) * nu
        M_inv = self._get_mass_matrix_inv()
        nu_dot = M_inv @ tau_total

        J = self.jacobian()
        eta_dot = J @ self.nu

        # 积分更新
        self.nu += nu_dot * self.dt
        self.eta += eta_dot * self.dt

        # 角度归一化到 [-pi, pi]
        self.eta[3:] = np.arctan2(np.sin(self.eta[3:]), np.cos(self.eta[3:]))

        # 同步状态
        self.position = self.eta[:3].copy()
        self.orientation = self.eta[3:].copy()
        self.velocity = self.nu[:3].copy()
        self.angular_velocity = self.nu[3:].copy()

        self.sim_time += self.dt

    def _get_mass_matrix_inv(self) -> np.ndarray:
        """获取质量矩阵的逆 (默认对角矩阵)"""
        M = np.diag([self.mass, self.mass, self.mass,
                      self.inertia[0, 0], self.inertia[1, 1], self.inertia[2, 2]])
        return np.linalg.inv(M)

    def get_state(self) -> dict:
        """获取当前状态"""
        return {
            'name': self.name,
            'time': self.sim_time,
            'position': self.position.tolist(),
            'orientation': self.orientation.tolist(),
            'velocity': self.velocity.tolist(),
            'angular_velocity': self.angular_velocity.tolist(),
            'eta': self.eta.tolist(),
            'nu': self.nu.tolist(),
        }

    def __repr__(self) -> str:
        return (f"{self.__class__.__name__}(name={self.name}, "
                f"pos={self.position}, ori={self.orientation})")
