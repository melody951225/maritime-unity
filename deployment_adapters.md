# 部署适配路线

当前默认链路是 Python TCP JSON 与 Unity，用于桌面仿真、回归测试和无显示器 CI。

## ROS 2

ROS 2 节点订阅状态帧并发布同一份命令对象。建议映射如下：

- `state` → `maritime/<vehicle>/state`
- `sample` → `maritime/<vehicle>/sensor/<name>`
- `drive`、`waypoint`、`control_mode` → `maritime/<vehicle>/command`

接入前需要锁定 QoS、时间戳和坐标系约定。

## 共享内存图像

RGB、距离图和声纳图像可以使用固定大小的环形缓冲区。JSON 只传元数据、帧号、时间戳和缓冲区名称。当前 Unity 仍直接渲染 RGB。

## PyQt/QML

PyQt/QML 适合工程管理、布局保存和多窗口停靠外壳。它通过 TCP JSON 或 ROS 2 连接 Unity，不复制仿真状态。Windows 可嵌入 Unity 窗口，Linux 优先使用并排窗口或视频流。

## PX4/HIL

`hil_bridge.py` 提供可选的 MAVLink 本地 NED 速度 setpoint 发送接口。它默认不启动，也不改变现有只读遥测流程。正式启用前需要完成控制权仲裁、失联保护、坐标标定和实机测试。
