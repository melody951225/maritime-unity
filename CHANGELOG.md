# v0.6.0-rc.6 · 港区场景与传感器工作站

- 新增 Scenario Studio、装备参数库、统一场景几何及赫尔辛基港区样例。
- 集成 WAM-V、X500 和 BlueROV2 Heavy，增加 UAV、UUV 六自由度参数模型。
- 增加动态扫描雷达、前视声纳传播模型、USV 和 UUV 侧扫成像。修复扫描扇区和监测曲线越过面板的问题。
- 补充运行时材质、资源来源说明及跨域数字孪生开发路线。

## 快速验证

解压源码 ZIP，在项目根目录按 README 安装 Python 依赖。使用 Unity 2022.3.62f1c1，执行 `bash run.sh --world helsinki_harbor` 后点击 Play。选择 wamv，切换 RADAR、SSS、RGB 查看结果。

## 验证边界

本次提供 Linux 开发源码与 Unity 工程。工程使用公开模型与简化海况，尚未完成实船参数辨识、Jetson 实测与硬件在环验收。默认遥测只读，实验控制桥尚未验证，请勿直接用于实机控制。ROS 2 集成和实测海底地形属于后续计划。
