"""
USV (水面无人船) 动力学模型

基于 Thor Fossen 船舶动力学, 实现 3-DOF (surge/sway/yaw) 和
6-DOF 水面船舶运动仿真。
"""

import numpy as np
from maritime_sim.dynamics.base_dynamics import BaseDynamics
from maritime_sim.dynamics.fossen_model import FossenModel


class USVDynamics(BaseDynamics):
    """
    水面无人船动力学

    使用 Fossen 模型实现:
    - 刚体动力学 + 附加质量
    - 水动力阻尼 (线性 + 二次)
    - 恢复力 (重力/浮力)
    - 环境力 (风/浪/流)
    - 双推进器差速控制
    """

    def __init__(
        self,
        name: str,
        mass: float = 180.0,
        length: float = 4.88,
        beam: float = 2.4,
        draft: float = 0.4,
        position: list = None,
        orientation: list = None,
        water_density: float = 1025.0,
        current_speed: float = 0.0,
        current_direction: float = 0.0,
        dt: float = 0.01,
        *, inertia=None, gravity_center=None, hydro=None, actuators=None,
    ):
        if position is None:
            position = [0.0, 0.0, 0.0]
        if orientation is None:
            orientation = [0.0, 0.0, 0.0]

        super().__init__(name, mass, position, orientation, dt)

        self.length = length
        self.beam = beam
        self.draft = draft
        self.water_density = water_density
        self.current_speed = current_speed
        self.current_direction = current_direction

        # 排水体积 = 质量 / 水密度 (浮力平衡条件: W = B)
        volume = mass / water_density
        self.volume = volume

        # 惯性张量 (简化为均匀长方体)
        Ixx = mass * (beam**2 + draft**2) / 12.0
        Iyy = mass * (length**2 + draft**2) / 12.0
        Izz = mass * (length**2 + beam**2) / 12.0
        hydro = hydro or {}
        actuators = actuators or {}
        if inertia is not None:
            Ixx, Iyy, Izz = inertia
        self.inertia = np.diag([Ixx, Iyy, Izz])

        # Fossen 动力学模型
        # 附加质量 (经验公式估计)
        added_mass = np.array([
            0.05 * mass,     # X_u_dot (surge)
            0.20 * mass,     # Y_v_dot (sway)
            0.30 * mass,     # Z_w_dot (heave)
            0.01 * Ixx,      # K_p_dot (roll)
            0.01 * Iyy,      # M_q_dot (pitch)
            0.10 * Izz,      # N_r_dot (yaw)
        ])

        # 线性阻尼
        linear_damping = np.array([
            -20.0,    # X_u
            -50.0,    # Y_v
            -100.0,   # Z_w
            -10.0,    # K_p
            -20.0,    # M_q
            -5.0,     # N_r
        ])

        # 二次阻尼
        quadratic_damping = np.array([
            -100.0,   # X_uu
            -200.0,   # Y_vv
            -300.0,   # Z_ww
            -20.0,    # K_pp
            -40.0,    # M_qq
            -30.0,    # N_rr
        ])

        self.fossen = FossenModel(
            mass=mass,
            volume=volume,
            length=length,
            inertia=self.inertia,
            center_of_gravity=np.array(gravity_center if gravity_center is not None else [0, 0, 0.1]),
            center_of_buoyancy=np.array([0, 0, -0.05]),
            added_mass=np.diag(hydro.get("added_mass", added_mass)),
            linear_damping=hydro.get("linear_damping", linear_damping),
            quadratic_damping=hydro.get("quadratic_damping", quadratic_damping),
            water_density=water_density,
        )

        # 推进器参数
        self.thruster_positions = np.array([
            [-length / 2 * 0.9, -beam / 2 * 0.4, -draft * 0.5],  # 左推进器
            [-length / 2 * 0.9,  beam / 2 * 0.4, -draft * 0.5],  # 右推进器
        ])
        self.thruster_positions[:,1] = np.array([-0.5,0.5])*actuators.get("spacing",beam*.4)
        self.max_thrust = actuators.get("max_thrust", 200.0)  # N (单个推进器最大推力)

        # 推进器指令
        self.thruster_commands = np.zeros(2)  # [左推力, 右推力]

        # 环境参数
        self.wind_speed = 0.0
        self.wind_direction = 0.0
        self.wave_height = 0.0
        self.wave_period = 5.0

    def set_thruster_commands(self, left: float, right: float):
        """
        设置双推进器指令

        left, right: 推力值 (N), 正值为前进, 负值为后退
        """
        self.thruster_commands[0] = np.clip(left, -self.max_thrust, self.max_thrust)
        self.thruster_commands[1] = np.clip(right, -self.max_thrust, self.max_thrust)

    def set_speed_heading(self, speed: float, heading: float):
        """
        高层控制接口: 设置期望速度和航向

        speed: 期望前进速度 (m/s)
        heading: 期望航向角 (rad)
        """
        # 简化的速度-航向控制器
        Kp_speed = 50.0
        Kp_heading = 100.0

        speed_err = speed - self.nu[0]
        heading_err = heading - self.eta[5]
        # 归一化到 [-pi, pi]
        heading_err = np.arctan2(np.sin(heading_err), np.cos(heading_err))

        thrust_total = Kp_speed * speed_err
        thrust_diff = Kp_heading * heading_err

        left = thrust_total - thrust_diff
        right = thrust_total + thrust_diff
        self.set_thruster_commands(left, right)

    def set_environment(
        self,
        wind_speed: float = 0.0,
        wind_direction: float = 0.0,
        wave_height: float = 0.0,
        wave_period: float = 5.0,
        current_speed: float = 0.0,
        current_direction: float = 0.0,
    ):
        """设置环境参数"""
        self.wind_speed = wind_speed
        self.wind_direction = wind_direction
        self.wave_height = wave_height
        self.wave_period = wave_period
        self.current_speed = current_speed
        self.current_direction = current_direction

    def _thruster_to_tau(self) -> np.ndarray:
        """将双推进器推力转换为广义力 tau"""
        tau = np.zeros(6)
        for i, pos in enumerate(self.thruster_positions):
            F = self.thruster_commands[i]
            # 推力沿 x 轴 (前进方向)
            tau[0] += F
            # 偏航力矩: N = y_pos * Fx
            tau[5] += pos[1] * F * (-1)  # 差速转向

        return tau

    def compute_forces(self) -> np.ndarray:
        """
        计算作用于 USV 的所有力

        返回: tau_total = [X, Y, Z, K, M, N]
        """
        # 推进器力
        tau_thrust = self._thruster_to_tau()

        # 环境力
        tau_env = self.fossen.compute_environmental_forces(
            eta=self.eta,
            nu=self.nu,
            wind_speed=self.wind_speed,
            wind_direction=self.wind_direction,
            current_speed=self.current_speed,
            current_direction=self.current_direction,
            wave_height=self.wave_height,
            wave_period=self.wave_period,
            sim_time=self.sim_time,
        )

        # 总力 = 推力 + 环境力 + 外部施加的力
        tau_external = np.concatenate([self.force, self.torque])
        tau_total = tau_thrust + tau_env + tau_external

        return tau_total

    def step(self):
        """使用 Fossen 模型执行一步仿真"""
        tau_thrust = self._thruster_to_tau()
        tau_env = self.fossen.compute_environmental_forces(
            eta=self.eta, nu=self.nu,
            wind_speed=self.wind_speed, wind_direction=self.wind_direction,
            current_speed=self.current_speed, current_direction=self.current_direction,
            wave_height=self.wave_height, wave_period=self.wave_period,
            sim_time=self.sim_time,
        )
        tau_external = np.concatenate([self.force, self.torque])

        # Fossen 模型计算加速度
        nu_dot = self.fossen.compute_nu_dot(
            nu=self.nu,
            eta=self.eta,
            tau=tau_thrust + tau_external,
            tau_env=tau_env,
        )

        # 运动学
        J = self.jacobian()
        eta_dot = J @ self.nu

        # 欧拉积分
        self.nu += nu_dot * self.dt
        self.eta += eta_dot * self.dt

        # 水面约束: z ≈ 0 (允许小幅波浪起伏)
        if abs(self.eta[2]) > 0.3:
            self.eta[2] = 0.0
            self.nu[2] = 0.0
        # 保持水平 (限制横滚/纵摇)
        self.eta[3] = np.clip(self.eta[3], -0.1, 0.1)
        self.eta[4] = np.clip(self.eta[4], -0.1, 0.1)

        # 角度归一化
        self.eta[3:] = np.arctan2(np.sin(self.eta[3:]), np.cos(self.eta[3:]))

        # 同步状态
        self.position = self.eta[:3].copy()
        self.orientation = self.eta[3:].copy()
        self.velocity = self.nu[:3].copy()
        self.angular_velocity = self.nu[3:].copy()

        self.sim_time += self.dt

    def get_state(self) -> dict:
        """扩展状态信息"""
        state = super().get_state()
        state['type'] = 'USV'
        state['thruster_commands'] = self.thruster_commands.tolist()
        state['speed_over_ground'] = float(np.linalg.norm(self.velocity[:2]))
        state['heading'] = float(self.orientation[2])
        return state
