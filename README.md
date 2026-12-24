# 海上无人系统联合仿真 v0.1.0

Python 3.11+ 负责状态，Unity 负责显示与发指令。可独立复制本目录运行。原 Gazebo 工程继续作为对照。baseline 标签仅保存从原工程复制的模型子集。

## 本机演示

从本目录启动，缺少 NumPy 时先在虚拟环境运行 python3 -m pip install -r requirements.txt。

```bash
python3 server.py
```

另开终端进入同一目录。每次指令返回一帧，持续查看用最后一条，Ctrl+C 退出。

```bash
python3 client.py '{"op":"drive","id":"boat","speed":2,"heading":90}'
python3 client.py '{"op":"pause","value":true}'
python3 client.py '{"op":"pause","value":false}'
python3 client.py '{"op":"load","world":"offshore"}'
python3 client.py --watch
```

复制 worlds/harbor.json 为 worlds/trial.json，调整 entities 中的装备、目标和障碍物，然后执行以下命令。再次执行会从磁盘重读并重置时间、指令和暂停状态。加载失败保留当前世界。

```bash
python3 client.py '{"op":"load","world":"trial"}'
```

实体 id 唯一，名称使用英文字母、数字、下划线和短横线。kind 支持 USV、UAV、UUV、target、obstacle。ned 按北、东、下填写米数，水下为正，飞机高度填负值。depth 为海床深度。radius 为占位模型尺寸参数。speed 为 0 至 12 m/s 的指令量，heading 为正北起顺时针 0 至 360 度。USV 采用差速推进和 Fossen 积分，实际航速受阻力和限幅影响。UAV、UUV 和移动目标定高匀速，障碍物固定。雷达和声纳使用场景目标与障碍物中心点，尚无碰撞响应、介质隔离及遮挡。

## Unity 端验收

用 Unity Hub 打开 unity 子目录，目标版本 2022.3.62f1，内置渲染管线。也可将 Assets/Scripts/SeaView.cs 复制到已有的内置管线 3D 工程。打开空场景点击 Play，脚本自动创建视图。无需手动挂载。海底底板上方保留水下目标可见性。青色为船，白色为飞机，黄色为潜航器，红色为目标，灰色为障碍物。可在 Assets/Resources/Models 下放置 USV.prefab 等同名模型，使用米制、局部 +Z 向前、+Y 向上。模型按自身比例显示。

1. 启动后核对港区六个实体，观察传感器 tick 递增。Unity XYZ 对应东、负下、北。
2. 选择 boat，修改航向后按 Apply，对照命令行观察东向位移。Pause 应冻结时间，Resume 恢复。
3. 切到 Offshore 后应只剩四个实体。关闭服务再启动，观察自动重连。

本机未安装 Unity，以上为待执行的验收步骤。当前切换对象布局和海床深度，尚未加载独立地形场景。

## 通信与验证

TCP 127.0.0.1 端口 8765，UTF-8 每行一个 JSON 对象。每个连接持续收到 type=state 全量快照。命令应答 type=ack，ok 表示是否接受。客户端按 type 区分。generation 在每次加载后加一。固定步长 20 ms，目标发布频率 10 Hz，负载过高时仿真可能落后。帧内 time 为仿真秒，tick 为步数。entities 含 ned、rpy_deg、velocity_ned、指令及 samples 最新采样。imu 50 Hz，gps 与 sonar 5 Hz，dvl 与 radar 10 Hz。采样时间用各自 tick 除以 50。数据流保留最新值，高频采样未全部外发。仅限本机模拟。

执行 python3 -m unittest discover -s tests -v 验证控制、传感器时序、加载失败及 TCP 往返。开发使用独立 Git 仓库，main 保存通过测试的增量，每阶段采用 feature/主题 分支开发，合并后打版本标签。用 git log --oneline --decorate 查看历史。

## 后续开发与验收顺序

|版本|开发目标|验收依据|
|---|---|---|
|0.2|Unity 编辑器联调、独立场景和地形加载、海面及预制体|两套地形往返切换无残留，坐标与 Python 对照一致|
|0.3|装备注册、UAV/UUV 动力学、碰撞和航迹控制|定高、定深、转向与遇障测试，记录误差|
|0.4|相机和深度图、YOLO、传感器标定及记录回放|时间戳对齐，固定场景复测误差与检测精度|
|0.5|规划避障和协同任务，PX4 软件在环|统计到达率、最小间距和碰撞率|
|0.6|实测数据只读接入、时钟同步、Jetson 与硬件在环|测量延迟和断连恢复，分离真实和模拟设备控制权|
|1.0|虚实联合场景验收|对照实测轨迹、传感器误差及长时间稳定性，再决定退役 Gazebo|
