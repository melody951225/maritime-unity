# 海上无人系统虚实联合仿真平台

Unity 负责海面、港区、装备显示和交互，Python 负责仿真时钟、运动、碰撞和传感器采样。当前版本为 v0.6.0-rc.6，支持无人船、无人机和水下潜航器。适合先在本机复现实验，再通过分支协作开发。

**[本版更新](CHANGELOG.md)** · [数字孪生开发路线](文档/海上跨域数字孪生开发路线.md) · [港区与传感器指南](HARBOR.md)

**[场景编辑、港口导入与装备参数操作手册](SCENARIO_STUDIO.md)** · Unity 菜单 `Maritime → Scenario Studio`

![港区、远海、群岛与水下的 Unity 验证截图](validation/scenarios.jpg)

## 首次运行

在解压或克隆后的仓库根目录执行以下命令。推荐 Linux 和 Python 3.12。后端基础测试可以独立于 Unity 运行。

```bash
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
python3 -m unittest discover -s tests -v
python3 server.py --world harbor
```

保持服务运行，在第二个终端进入同一目录，运行 `python3 client.py --watch`。看到随时间更新的坐标即表示通信正常。按 Ctrl+C 结束监视。

用 Unity Hub 打开仓库内的 `unity/` 目录，编辑器版本见 [ProjectVersion.txt](unity/ProjectSettings/ProjectVersion.txt)。等待首次导入完成后点击 Play，选择左侧平台，在右侧查看传感器。若端口 8765 已占用，请检查是否重复启动了服务。使用下文的一键脚本前先关闭手动启动的服务和编辑器。

## 从哪里开始修改

| 任务 | 入口 |
| --- | --- |
| 添加装备、障碍物和场景 | [港口配置](worlds/harbor.json) 和 [双船示例](examples/harbor_dual.json) |
| 修改状态、动力学或采样 | [仿真循环](simulation.py) 和 [模型目录](maritime_sim/) |
| 修改三维视图和仪表 | [Unity 脚本](unity/Assets/Scripts/) |
| 接入算法和命令 | [示例插件](algorithms/hold_heading.py) 和 [命令说明](contracts/commands.md) |
| 协作开发 | [贡献指南](CONTRIBUTING.md) 和 [安全说明](SECURITY.md) |

试验双船时，把示例复制到 `worlds/`，再加载新名称。重载会重置仿真时间和平台状态。用 terrain 指定环境类型，用 prefab 独立引用场景资源。

```bash
cp examples/harbor_dual.json worlds/harbor_dual.json
python3 client.py '{"op":"load","world":"harbor_dual"}'
```

平台通过 platform 引用 [独立型号库](platforms/)，支持同类多型号混合部署。传感器可以探测其他装备、目标和障碍物。模式切换与硬件接口的存在不代表已经完成实机闭环验证。

## 一键启动与操作

在本目录运行 bash run.sh，等待 Unity 2022.3.62f1c1 打开后点击 Play。若已打开工程，单独启动 python3 server.py。默认端口为本机 TCP 8765。关闭编辑器后启动脚本结束录制。运行脚本会持续写入 .work/session-时间戳.jsonl，请留意磁盘空间。

用左侧 < > 选择 harbor、offshore、islands 或 underwater，点击 Load 切换场景，选择装备调节航速及航向并使用底部控制按钮。Capture RGB + range 将 640×360 图像、160×90 距离图及状态摘要保存至 .work/images。同一世界、代次、步号与装备名称的重复采集会覆盖。距离图按行优先小端 float32 存储，单位米，0 表示未命中。距离取自统一碰撞代理和海底平面，量程 500 米。使用 python3 vision.py 运行离线船舶检测。样例见 validation，港区画面有岸边误检，仍需标注与再训练。

另开终端进入本目录操作。下列示例默认港区。每项任务使用 NED 北、东坐标，单位米。应用新手动指令将清除对应航线。

```bash
python3 client.py --watch
python3 client.py '{"op":"load","world":"harbor"}'
python3 client.py '{"op":"drive","id":"sub","heading":30,"speed":1,"down":14}'
python3 client.py '{"op":"mission","goals":{"sub":[45,12],"air":[10,30]}}'
python3 client.py '{"op":"pause","value":true}'
python3 client.py '{"op":"pause","value":false}'
```

复制 worlds/harbor.json 建立自定义世界。JSON 文件名使用英文字母、数字、下划线或连字符。load 中使用不含后缀的世界名。depth 和 ned 的第三维向下为正。heading 从正北顺时针，speed 为 0 至 12 m/s。场景与装备 Prefab 分别位于 unity/Assets/Resources 下的 Worlds 和 Models。导入后须配置对应的物理与感知几何，详见操作手册。

状态每行一个 JSON 对象。Python 按 50 Hz 积分，目标发布频率 10 Hz。samples 保留最新读数，tick 除以 50 为模拟秒数。imu 50 Hz、gps 和 sonar 5 Hz、dvl、lidar 和 radar 10 Hz。USV 使用原 Fossen 模型，X500 与 BlueROV2 Heavy 使用六自由度模型，旧型号保留简化模型。任务按装备分别规划，支持静态障碍物绕行和运动接触检测。雷达、声纳和单层激光雷达基于几何代理计算距离及遮挡。

## 软件验收

Python 3.12 配合 requirements.txt。完整验证另需 pymavlink、ultralytics、PyTorch、Xvfb 和项目上层 weights 下的训练权重。可用 UNITY_EDITOR 指定编辑器。PX4_BUILD 指向包含 bin/px4 与 etc 的 SITL 构建目录。本机在 .work/px4 副本构建 px4_sitl_default，关闭了 Gazebo 插件与桥接，使用 SIH 10040。该目录未提交 Git。

- python3 -m unittest discover -s tests -v 检查控制、传感器、绕障、通信、轨迹偏移与回放。
- bash verify_unity.sh 用独立服务验证五个场景的编辑器往返、六次场景加载、坐标及图像采集。有 NVIDIA 显卡及显示器时优先使用独显，SEA_GPU=software bash verify_unity.sh 可强制软件验证。执行前关闭同项目的 Unity 编辑器。
- bash verify_all.sh 加入 PX4 SIH 与 CPU 推理。测试时保持 UDP 14540 与 TCP 18765 空闲。日志位于 .work。validation/run.log 记录旧版验收结果。
- bash sitl.sh 启动独立模拟飞控。另开终端执行 bash run.sh --mavlink 14540。紫色标记表示只读 LOCAL_POSITION_NED，按发送端局部原点显示，超过两秒无数据将隐藏。PX4 未接管仿真控制。仅接收本机 UDP，外部设备需先转发至本机。
- 停止实时服务后执行 python3 replay.py 录制文件，Unity 连接后按采集间隔播放。回放期间只观察，操作前切回实时服务。
- python3 compare.py 录制文件 --vehicle air --system 1 --offset 0 0 0 计算同帧位置差。输入应取同一任务同一世界，offset 为外部坐标到仿真坐标的平移。当前按接收时刻配对，age 为本机缓存时长。验证日志中的两条轨迹任务不同，位置差不代表定位误差。
- bash package_edge.sh 生成 .work/edge.tar.gz。解压后运行 bash edge/run.sh。目标机须具备适配 JetPack 的 PyTorch 和 Ultralytics。本机仅验证 DEVICE=cpu。

## 版本与未验收项

v0.2.0 对应 Unity 场景，v0.3.0 对应运动与碰撞，v0.4.0 对应相机及记录，v0.5.0 对应任务与软件在环，v0.6.0 候选版对应外部数据接入。用 git log --decorate --oneline 查看提交。

正式 v0.6.0 仍需 Jetson 实测、硬件在环、设备时钟与坐标标定。v1.0.0 还需同任务实测轨迹、独立标注集、各传感器误差评估和长时间稳定性测试。原 Gazebo 工程保留用于对照。

运行 python3 endurance.py 进行加速仿真回归。本机 147.23 秒完成 600 秒仿真、5 次重载及 6000 帧 JSON 有限数值、步号与实体数检查。该测试范围为 Python 核心，未覆盖 Unity 长时间运行。

场景更新后默认跟随所选装备。Map 切回俯视，Follow 跟随，Target 查看场景首个目标。港区为双层客船和岸吊，远海为浮标。波浪跟随仿真时间。海面视觉起伏不改变水动力与测距平面。通过 model 选择模型，保留旧版特例。海岸地貌为程序生成，尚未对应实测海图。

## Unity 传感器监控

点击 Play，左侧选择 boat、air、sub，右侧选择 GPS / IMU / RADAR / SONAR / DVL / LiDAR。港区有三类装备。点击 Channel 列切换最近 10 秒的曲线。青色为测量值，黄色为采样时的真值，Error 为测量减真值。雷达与声纳按艇首向上显示检测点，右侧为正方位，距离单位米，方位单位度。前视声纳考虑吸收和测量噪声。SSS 显示左右舷侧扫瀑布图。帧率约 10 Hz，传感器原始高频数据仅保留最新样本。

Enlarge 在 Unity 内打开可拖动放大窗。Disable / Enable 控制 Python 传感器采样，场景重载恢复初始配置。RGB 开关只控制本地实时预览。Capture RGB + range 仍可独立保存单帧。

REVIEW 回看最近 1800 帧，Play 暂停或播放，拖动底部进度条定位。实时仿真继续，回放锁定控制。RETURN LIVE 返回最新状态。EXPORT 将当前缓冲或回放片段的全部装备导出到 .work，CSV 为去重的对比数据，JSONL 为完整状态帧。FILES 刷新列表，点击文件名轮换，LOAD 打开选中记录的前 6000 帧。旧记录可能没有对比列。相机画面由回放姿态重绘。更长记录可使用 replay.py。

## 开发文档对齐升级

设计中的多停靠区界面、虚实同步模式、环境参数、算法插件和底部数据工作站可以在当前工程上逐步实现。当前版本继续使用 Unity 作为三维主视口和交互界面，Python 服务作为唯一仿真时钟和数据源。这样可以先保证 Linux、Windows 和无显示器回归环境的一致性，再按部署环境选择 PyQt/QML 外壳或 ROS 2 接入。

Unity 与 Python 的 JSON 行协议现在支持以下全局命令：

```json
{"op":"mode","value":"simulation"}
{"op":"mode","value":"hybrid"}
{"op":"time_scale","value":2.0}
{"op":"step"}
{"op":"stop"}
{"op":"environment","values":{"wind_speed":4,"wave_height":0.3,"current_speed":0.5}}
{"op":"waypoint","id":"boat","north":40,"east":20}
```

状态帧增加 `mode`、`time_scale`、`environment` 和 `mavlink_enabled`。Unity 左侧显示连接状态、场景、同步模式、时间倍率和环境参数，右侧保留传感器监视区，底部保留平台控制区。`underwater.json` 是首个水下场景样例。

环境参数已经接入 USV Fossen 模型中的风、浪、流计算。UAV 和 UUV 仍使用简化动力学，后续可以按同一接口替换为六自由度模型。传感器图像目前仍在 Unity 内部渲染，外部图像流、ROS 2、共享内存和算法热加载属于后续阶段，不能在当前 JSON 状态流上直接宣称已经完成。

当前开发顺序已经落实为：工作站布局和路径图层，统一状态与命令契约，六自由度状态接口，算法插件加载器，PX4/HIL 可选桥接，最后再选择 ROS 2、共享内存或 PyQt/QML 外壳。`contracts/state_v2.schema.json`、`contracts/commands.md` 和 `deployment_adapters.md` 是后续接口冻结的依据。海面绿色线条曾由透明海面材质的深度排序产生，现已改为不透明深度写入材质，并通过 Unity 场景回归验证。

[赫尔辛基港区、WAM-V、X500、BlueROV2 与雷达及侧扫声纳使用指南](HARBOR.md) · `bash run.sh --world helsinki_harbor`
