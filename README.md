# 海上联合仿真 · v0.6.0 候选版

在本目录运行 bash run.sh，等待 Unity 2022.3.62f1c1 打开后点击 Play。若已打开工程，单独启动 python3 server.py。默认端口为本机 TCP 8765。关闭编辑器后启动脚本结束录制。运行脚本会持续写入 .work/session-时间戳.jsonl，请留意磁盘空间。

选择 Harbor 或 Offshore 加载世界，选择装备调节航速及航向并点击 Apply。Capture RGB + range 将 640×360 图像、160×90 距离图及状态摘要保存至 .work/images。同一世界、代次、步号与装备名称的重复采集会覆盖。距离图按行优先小端 float32 存储，单位米，0 表示未命中。距离取自碰撞体，水面也会截断射线。使用 python3 vision.py 运行离线船舶检测。样例见 validation，港区画面有岸边误检，仍需标注与再训练。

另开终端进入本目录操作。下列示例默认港区。每项任务使用 NED 北、东坐标，单位米。应用新手动指令将清除对应航线。

```bash
python3 client.py --watch
python3 client.py '{"op":"load","world":"harbor"}'
python3 client.py '{"op":"drive","id":"sub","heading":30,"speed":1,"down":14}'
python3 client.py '{"op":"mission","goals":{"sub":[45,12],"air":[10,30]}}'
python3 client.py '{"op":"pause","value":true}'
python3 client.py '{"op":"pause","value":false}'
```

复制 worlds/harbor.json 建立自定义世界。JSON 文件名使用英文字母、数字、下划线或连字符。load 中使用不含后缀的世界名。depth 和 ned 的第三维向下为正。heading 从正北顺时针，speed 为 0 至 12 m/s。自定义 Unity 地形放在 Assets/Resources/Worlds/世界名.prefab，装备放在 Assets/Resources/Models/类型名.prefab。局部 +Z 向前，+Y 向上。需要碰撞或绕行的地形须同步在 JSON 中定义 obstacle。港区、远海内置程序化地形，使用同一个 Unity 场景动态切换。

状态每行一个 JSON 对象。Python 按 50 Hz 积分，目标发布频率 10 Hz。samples 保留最新读数，tick 除以 50 为模拟秒数。imu 50 Hz、gps 和 sonar 5 Hz、dvl 和 radar 10 Hz。USV 使用原 Fossen 模型，UAV/UUV 使用纵向、垂向与偏航简化模型。航路图仅考虑静态圆形禁入区，移动目标依靠扫掠球接触停车。任务按装备分别规划，尚无动态协商。雷达声纳仍使用简化中心点模型。

## 软件验收

Python 3.12 配合 requirements.txt。完整验证另需 pymavlink、ultralytics、PyTorch、Xvfb 和项目上层 weights 下的训练权重。可用 UNITY_EDITOR 指定编辑器。PX4_BUILD 指向包含 bin/px4 与 etc 的 SITL 构建目录。本机在 .work/px4 副本构建 px4_sitl_default，关闭了 Gazebo 插件与桥接，使用 SIH 10040。该目录未提交 Git。

- python3 -m unittest discover -s tests -v 检查控制、传感器、绕障、通信、轨迹偏移与回放。
- bash verify_unity.sh 用独立服务验证三次场景加载、坐标及图像采集。有 NVIDIA 显卡及显示器时优先使用独显，SEA_GPU=software bash verify_unity.sh 可强制软件验证。执行前关闭同项目的 Unity 编辑器。
- bash verify_all.sh 加入 PX4 SIH 与 CPU 推理。测试时保持 UDP 14540 与 TCP 18765 空闲。日志位于 .work。实测 10 项测试通过，Unity 收到遥测后依次核对 6、4、6 个实体。详情见 validation/run.log。
- bash sitl.sh 启动独立模拟飞控。另开终端执行 bash run.sh --mavlink 14540。紫色标记表示只读 LOCAL_POSITION_NED，按发送端局部原点显示，超过两秒无数据将隐藏。PX4 未接管仿真控制。仅接收本机 UDP，外部设备需先转发至本机。
- 停止实时服务后执行 python3 replay.py 录制文件，Unity 连接后按采集间隔播放。回放期间只观察，操作前切回实时服务。
- python3 compare.py 录制文件 --vehicle air --system 1 --offset 0 0 0 计算同帧位置差。输入应取同一任务同一世界，offset 为外部坐标到仿真坐标的平移。当前按接收时刻配对，age 为本机缓存时长。验证日志中的两条轨迹任务不同，位置差不代表定位误差。
- bash package_edge.sh 生成 .work/edge.tar.gz。解压后运行 bash edge/run.sh。目标机须具备适配 JetPack 的 PyTorch 和 Ultralytics。本机仅验证 DEVICE=cpu。

## 版本与未验收项

v0.2.0 对应 Unity 场景，v0.3.0 对应运动与碰撞，v0.4.0 对应相机及记录，v0.5.0 对应任务与软件在环，v0.6.0 候选版对应外部数据接入。用 git log --decorate --oneline 查看提交。

正式 v0.6.0 仍需 Jetson 实测、硬件在环、设备时钟与坐标标定。v1.0.0 还需同任务实测轨迹、独立标注集、各传感器误差评估和长时间稳定性测试。原 Gazebo 工程保留用于对照。

运行 python3 endurance.py 进行加速仿真回归。本机 147.23 秒完成 600 秒仿真、5 次重载及 6000 帧 JSON 有限数值、步号与实体数检查。该测试范围为 Python 核心，未覆盖 Unity 长时间运行。

场景更新后默认跟随所选装备。Map 切回俯视，Follow 跟随，Target 查看场景首个目标。港区为双层客船和岸吊，远海为浮标。波浪跟随仿真时间。海面视觉起伏不改变水动力与测距平面。按 ID 为 buoy、dock、reef 匹配内置特例。海岸地貌为程序生成，尚未对应实测海图。

## Unity 传感器监控

点击 Play，左侧选择 boat、air、sub，右侧选择 GPS / IMU / RADAR / SONAR / DVL。港区有三类装备。点击 Channel 列切换最近 10 秒的曲线。青色为测量值，黄色为采样时的真值，Error 为测量减真值。雷达与声纳按艇首向上显示检测点，右侧为正方位，距离单位米，方位单位度。声纳输出为检测点，模型当前直接返回几何距离与角度。IMU 加速度真值为当前模型的重力投影。帧率约 10 Hz，传感器原始高频数据仅保留最新样本。

Enlarge 在 Unity 内打开可拖动放大窗。Disable / Enable 控制 Python 传感器采样，场景重载恢复初始配置。RGB 开关只控制本地实时预览。Capture RGB + range 仍可独立保存单帧。

REVIEW 回看最近 1800 帧，Play 暂停或播放，拖动底部进度条定位。实时仿真继续，回放锁定控制。RETURN LIVE 返回最新状态。EXPORT 将当前缓冲或回放片段的全部装备导出到 .work，CSV 为去重的对比数据，JSONL 为完整状态帧。FILES 刷新列表，点击文件名轮换，LOAD 打开选中记录的前 6000 帧。旧记录可能没有对比列。相机画面由回放姿态重绘。更长记录可使用 replay.py。
