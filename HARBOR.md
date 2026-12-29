# 赫尔辛基港区联合仿真

在 maritime_unity 下执行 `bash run.sh --world helsinki_harbor`，进入 Unity 后按 Play。服务已经启动时，在左栏用箭头选 helsinki_harbor 再按 Load。旧场景保留原有装备，原 underwater 的 sub 也可以使用侧扫。按 Load 可重置试验。

| 左栏平台 | 右侧 SENSORS | 观察方法 |
|---|---|---|
| wamv | RADAR | 船首向上，顺时针扫描，300 m、24 rpm，10 Hz 更新。绿点保留一圈，包含渡船和岸线。|
| blue | SONAR | 查看前视扇区、声速及吸收。金色为真值，青色为量测。目标在波束外或被挡时可无回波。|
| blue | SSS | 5 Hz，每侧 45 m，左舷在左、右舷在右，最新在上。中央黑带代表水柱。开场右舷约 16 m 斜距有模拟管线。|
| x500 | RGB、LIDAR、IMU | 观察相机和运动反馈，用底部按钮改变航向、高度、速度。|

Enlarge 放大，Disable 停采。回放使用历史数据重绘，完整图像行保存在 JSONL 的 sidescan.image_row，左远至右远共 256 个灰度值。建议 1 倍速采集，倍速和丢帧会使部分扇区或图像行缺失。

## 替换自己的资源

1. 在 Unity 的 Maritime → Scenario Studio 创建新场景。将 FBX、OBJ、DAE 及关联贴图先放进 Assets，也可准备好带材质的 Prefab。模型按米制，Unity X 向东、Y 向上、Z 向北，平台局部 +Z 为前方。场景 ned 为北、东、下，水面 0，无人机高度为负值。
2. 用 Import world 导入港区。在生成的 Assets/Resources/Worlds 下的 Prefab 中给岸壁、桥墩、建筑添加直立 BoxCollider，必要时用多个箱体分段拟合。执行 Sync world BoxColliders，检查代理、材质、rcs、reflectivity 和初始位置。设置经纬原点、水深、水温、盐度、pH，保存新世界并加载。内置赫尔辛基网格用脚本同步生成代理，无需执行 Prefab 同步。
3. 复制 platforms/usv/wamv_01.json 为 platforms/usv/myboat.json，改 name 和 model，例如 USV/MyBoat。调整 geometry、collision、physics、dynamics、actuators、mounts、cameras。选中对应平台，点 Import platform model，生成 Assets/Resources/Models/USV/MyBoat.prefab。同名 Prefab 优先于内置网格。同型号共用模型，想保留原型号时要换 model 键。
4. 在场景实体中用 `{"id":"boat2","platform":"usv/myboat","ned":[-85,-25,0],"heading":90}` 引用新装备。省略 sensors 继承型号列表，显式列表覆盖默认值。换 UAV 或 UUV 用 uav/x500_01、uuv/bluerov2_heavy 并调整高度。可在副本中修改 mounts 的 frequency_hz、range 及雷达 rpm。
5. 执行 `python3 studio.py open helsinki_harbor | python3 studio.py check helsinki_harbor` 校验配置与初始碰撞，替换两处场景名即可检查自己的场景。检查代理尺寸、传感器方向和遮挡后再做实验。

## 参数依据与适用范围

X500 机架质量 2 kg，主惯量 0.02167、0.02167、0.04 kg·m²，最大合推力按四电机估算 34.19 N，速度 PI 加姿态反馈。BlueROV2 Heavy 主体 13 kg，主惯量 0.25、0.221、0.356 kg·m²，使用公开 SDF 的六轴附加质量与线性、二次阻尼，加入科氏力、净浮力、姿态恢复与推力限幅。控制参数和推力限制含工程估计，未用实测轨迹辨识。当前未建模单推进器分配、缆绳或三维海流场。tests/test_harbor_sensing.py 检查 1 m/s、转向 90°、下移 2 m 的 15 秒联合阶跃响应。

雷达按单站方程、RCS、自由空间双程传播、热噪声、固定大气损耗和经验浪高杂波计算信噪比。按最近表面判断可见性，每个代理最多一个散射点。前视声纳用 Mackenzie 声速与 Ainslie–McColm 吸收，单程损失 TL=20 log10(r)+αr/1000，回波使用双程损失。delay_s 记录往返时间，当前帧直接输出。侧扫用横向射线首交、掠射角、散斑和距离增益形成声影。平坦海底及底质纹理为合成数据。港区 5 ppt 低盐环境下声速公式属外推。未求解全波、多径、折射或原始阵列信号。

## 来源和重建

- © OpenStreetMap contributors，地图及派生地图数据按 [ODbL 1.0](https://www.openstreetmap.org/copyright) 提供。原始 PBF 来自 [Pyrosm 0.29.1](https://pypi.org/project/pyrosm/0.29.1/) 的 Helsinki 样例。Kaisaniemenlahti / Hakaniemi 的岸线、码头和建筑轮廓经裁剪、简化、拉伸和箱体拟合，范围外补闭边界。24 m 水深、部分楼高、海况和管线为实验设置。仅用于仿真。使用 osmium 和 Shapely 2.1+ 执行 python3 tools/build_open_harbour.py 会重写同名世界和网格。
- [VRX WAM-V Base](https://github.com/osrf/vrx/tree/41f2df50fbf75b30264eb4c7a2222d4235f6a70b/vrx_urdf/wamv_description/models/WAM-V-Base/mesh) 依据 Apache 2.0 使用，转换轴向、重置中心、缩放贴图。
- [PX4 Gazebo Models](https://github.com/PX4/PX4-gazebo-models/tree/bb0b9cf974acf4f1bcb5f5fcf80b88841562dea9/models) 的 x500_base 和 uuv_bluerov2_heavy，Benjamin Perseghetti、Nicola De Carli，BSD-3-Clause。按 SDF 组合网格并简化面数和材质。许可证和 SDF 见 third_party/models。
- 装备已预转换。需要重建时在独立 Python 环境安装 numpy、trimesh、pycollada、pillow、fast-simplification，执行 `python3 tools/prepare_reference_assets.py /path/to/WAM-V-Base/mesh /path/to/PX4-gazebo-models/models`。输出在 unity/Assets/Resources/Survey。
