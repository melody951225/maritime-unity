# 场景设计与装备接入手册

推荐从 [群岛实验](worlds/islands.json) 开始。它在同一个时钟下运行两艘无人船、两架无人机和两台水下装备。四个场景的验证截图按港区、远海、群岛、水下排列。

![四个场景](validation/scenarios.jpg)

## 打开、编辑与运行

1. 按 [README](README.md) 安装依赖。在本目录执行下面的命令。若 Unity 已经打开，单独执行 `python3 server.py --world islands`。从 Hub 启动时，确保编辑器能找到装有依赖的 python3，或在启动前给 SEA_PYTHON 设置解释器绝对路径。
2. Unity 菜单打开 **Maritime → Scenario Studio**。在 Play 模式也可点左侧 **Studio**。编辑器可在服务离线时使用，运行场景需连接服务。
3. 左侧点 **islands**，把顶部名称改为 `trial_01` 以另存实验。**New** 和 **Open** 会切换草稿，先保存当前更改。文件名和实体 ID 用 1 至 48 个英文字母、数字、下划线或连字符。
4. 从左侧拖入资源。平面图上北右东，拖动对象改变位置，在 Unity Scene 视图用移动手柄调整高度。右侧设置姿态、速度、环境和随机种子。**Duplicate** 同时偏移起点和航点，**Delete** 删除选中对象。
5. 选中移动平台或目标，按 Shift 点击地图逐个增加航点。检查 Control 为 route。用 **Clear route** 返回手动模式。修改 `leader` 与 `wing` 的对应航点可设置平行航线。每个平台独立跟踪航点，间距会随运动变化，没有在线编队协商。
6. **Check** 验证配置和初始重叠，静态障碍物之间允许相交。**Save** 再次校验后原子写入 `worlds/trial_01.json`。进入 Play，点击 **Run saved** 或在左侧用 **< >** 选择名称再点 **Load**。重载重置时间、传感器和运动状态。未保存的改动不会进入运行环境。

```bash
export SEA_PYTHON="$(command -v python3)"
bash run.sh --world islands
```

## 新增无人船

使用现有型号时直接拖入 `usv/catamaran_01`，修改 ID 和位置即可。同一型号可重复实例化。等价的 entities 数组元素如下。

```json
{"id":"boat_01","platform":"usv/catamaran_01","ned":[0,0,0],"heading":90}
```

新增型号时，复制 [双体船参数](platforms/usv/catamaran_01.json) 到 `platforms/usv/research_01.json`。修改 name 和 model，建议用独立资源名 `USV/Research_01`，避免替换其他装备的外观。修改下表参数后点 **Refresh**，拖入新型号并点 **Import platform model**。模型会写入 `unity/Assets/Resources/Models/USV/Research_01.prefab`。资源路径区分大小写，JSON 中省略扩展名。先在 Unity 检查比例、材质、原点和艏向。

| 型号字段 | 作用和单位 |
| --- | --- |
| geometry | 长宽高与吃水，米。没有显式 collision 时按尺寸生成箱体，船体原点在水线 |
| physics | 质量 kg、主惯量 kg·m²、重心偏移 m |
| dynamics / actuators | USV 使用 Fossen 六自由度、线性和二次阻尼、可选附加质量、双推进器推力 N 与间距 m。UAV/UUV 用简化模型的加速度、转向和阻力参数 |
| sensors / mounts | 安装的设备及对应安装位。偏移按机体前、右、下，rpy_deg 按滚转、俯仰、偏航。雷达、声纳和 LiDAR 支持 range、fov，单层 LiDAR 支持 4 至 720 束 |
| cameras | 至少一个命名相机，配置 offset、rpy_deg 和垂直视场角 fov。可在 RGB 预览切换，采集使用当前相机 |

每个场景实例可覆盖参数。geometry、physics、dynamics、actuators、perception 按字段合并，数组整体替换。勾选 **Use library sensors** 继承型号传感器，取消后按实验选择设备。同一非光学传感器类型只能配置一个安装位。右侧 JSON 区只填额外属性，不重复 ID、型号、姿态、传感器列表或航点。旧场景仍可用 kind 和 radius。内置参数是仿真样例，替换真实装备时需校准。全新动力学方程仍需实现对应积分器。

## 导入港口和海底模型

1. 建议新建场景。将测绘数据预先投影至局部米制坐标，统一水面为 Y=0。Unity 中 +Z 向北、+X 向东、+Y 向上，装备局部 +Z 向前。Python 使用北东地 `[N,E,D]`，Unity 坐标为 `[E,-D,N]`。航向从北顺时针计度。保持根节点零位姿、单位缩放。
2. 点 **Import world** 选择 FBX、OBJ、DAE 或工程内 Prefab。外部模型文件会复制到 Assets/MarineImports。带依赖的 Prefab、贴图和外部材质请先整体导入 Assets。检查 `Assets/Resources/Worlds/<名称>.prefab`，再核对 World prefab 字段。terrain 选择环境类型，prefab 决定资产，多个实验可共用同一个港口。
3. 在 Prefab 编辑模式给码头、防波堤、建筑、水下结构添加直立 **BoxCollider**，可绕竖轴旋转。曲折岸线拆为多个箱体。避免倾斜、剪切、Trigger 和负缩放。保存 Prefab 后点 **Sync world BoxColliders**。生成的 `port_box_*` 是嵌入背景的静态实体，运行时只创建代理，避免重绘背景。此操作会重建该前缀的所有条目，调整感知属性前先完成几何同步。改动港口模型后要重新同步和保存。
4. 给代理设置材料及可见性。使用 **Check** 排除出生点重叠，再从已知测点核对岸线距离、相机画面、雷达和声纳结果。没有代理的建筑只会显示。工具不会从任意网格自动推断碰撞面，也不做地理配准。

独立桥墩的高级属性示例。若编辑已有港口代理，保留其 embedded 和 collision，仅补充 perception。

```json
{
  "model":"Obstacles/BridgePier",
  "collision":{"type":"cylinder","radius":2,"height":16,"offset":[0,0,0]},
  "perception":{"material":"concrete","rcs":30,"reflectivity":0.65,
                "radar_visible":true,"sonar_visible":true,"lidar_visible":true}
}
```

## 实验复现

```bash
python3 studio.py open islands | python3 studio.py check islands
python3 client.py '{"op":"load","world":"islands"}'
python3 batch_scenarios.py islands --seeds 42 43 --seconds 30
```

第二条需要实时服务，第一和第三条可离线运行。批处理在 `.work/batch-时间戳/` 保存场景原文、解析后参数与步数（JSON）和 10 Hz 状态（JSONL）。Unity 监控区点 **FILES**，轮换文件后点 **LOAD**。长记录可停止实时服务后运行 `python3 replay.py <批处理打印的JSONL路径>` 并重新连接 Unity。回放重建视觉画面，归档时同时保留对应 Prefab、依赖、配置与代码版本。

## 七阶段实现与边界

| 优先级 | 实现 | 维护入口 |
| --- | --- | --- |
| P0 场景管理 | 扫描 worlds、解析校验、切换和清理 | [scenario.py](scenario.py)、[simulation.py](simulation.py)、[SeaView.cs](unity/Assets/Scripts/SeaView.cs) |
| P0 型号管理 | 型号 Prefab → 类型 Prefab → 程序模型，六个型号 | [ModelLibrary.cs](unity/Assets/Scripts/ModelLibrary.cs)、[平台库](platforms/) |
| P0 环境 | 港口、远海、群岛、水下程序化示例和可替换背景 | [worlds](worlds/)、[Coast.cs](unity/Assets/Scripts/Coast.cs)、[Landscape.cs](unity/Assets/Scripts/Landscape.cs) |
| P1 编辑器 | Unity EditorWindow、配置检查与保存、批量实验 | [ScenarioStudio.cs](unity/Assets/Editor/ScenarioStudio.cs)、[studio.py](studio.py)、[batch_scenarios.py](batch_scenarios.py) |
| P1 几何 | 球、直立有限圆柱、航向随动箱体，扫掠检测和遮挡 | [geometry.py](geometry.py)、[mission.py](mission.py) |
| P1 动力学 | 解析型号和实例参数，按类型创建运动模型 | [动力学目录](maritime_sim/dynamics/)、[simulation.py](simulation.py) |
| P1 传感器 | 安装变换、回波、单层扫描和多相机切换 | [传感器目录](maritime_sim/sensors/)、[Capture.cs](unity/Assets/Scripts/Capture.cs)、[SensorPanel.cs](unity/Assets/Scripts/SensorPanel.cs) |

Python 负责积分与碰撞裁决，通过 [状态契约](contracts/state_v2.schema.json) 发布解析后的资源与姿态。Unity 禁用视觉模型自带碰撞体，按配置在第 30 层重建测距代理。相机看视觉网格，距离图看代理和海床平面。箱体和圆柱保持直立，圆柱在 Unity 用网格近似。遮挡与回波是简化几何模型，不能保证视觉轮廓逐像素吻合。DVL 使用场景水深平面。大型港区的实时性能和真实传感器精度尚需实测。

回归入口为 `python3 -m unittest discover -s tests -q` 和 `SEA_GPU=software bash verify_unity.sh`。执行后者前关闭该项目的 Unity 编辑器。合成码头测试检查箱体坐标与航向，不代替实际港口源模型验收。
