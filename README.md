# BaiRiMengXiangJia
For HACKBRIDGE

## 室内导航辅助模块（组员 B）

当前仓库加入了空间状态估算与导航决策的 Python 起步模块。

### 三人分工（从左到右）

| 左：成员 A（感知） | 中：成员 B（定位与决策） | 右：成员 C（App 与交互） |
|---|---|---|
| 摄像头、目标检测、距离/方向和可通行区域 | IMU 计步与姿态（PDR）、视觉地标融合定位、避障/导航决策 | 手机 App、传感器接入、TTS 播报和语音打断 |
| 输出 `VisionResult` / 地标观测 | 接收 IMU 与视觉，输出 `NavInterface`（全局位置＋动作）和 `NavigationEvent` | 把 IMU 交给 B，把导航接口交给语音模块 |

数据流：**A（左）→ B（中）→ C（右）**。

### 运行模拟示例

需要 Python 3.10 或更高版本。在仓库根目录运行：

```powershell
$env:PYTHONPATH = "src"
python examples/navigation_demo.py
```

核心文件：

- `src/navigation/models.py`：A、B、C 共用的数据结构（`ImuSample`、`MotionState`、`SpatialState`、`Pose`、`Landmark`、`NavigationEvent` 等）。
- `src/navigation/motion.py`：从手机 IMU 采样估算静止、行走、转向、停止、上下台阶和跌倒/绊倒。
- `src/navigation/pdr.py`：计步（`StepDetector`）、步长估计（`StrideLengthEstimator`）与位姿积分（`PdrTracker`）。
- `src/navigation/fusion.py`：`SensorFusion`，IMU 做预测、视觉地标做坐标重置。
- `src/navigation/spatial.py`：维护短时间空间状态（朝向、最近转向、可通行区域、障碍物靠近趋势、路口/门口/楼梯附近）。
- `src/navigation/planner.py`：结合视觉与运动状态生成导航建议，包含动作词表、优先级排序、漏检维持和重复提示抑制。
- `src/navigation/decision.py`：`DecisionEngine` 状态机，结合目标点与障碍物输出避障/导航指令。
- `src/navigation/interface.py`：`NavInterface`（全局位置 + 下一步动作）。
- `src/navigation/query.py`：`QueryHandler`，处理用户追问（“左边能走吗”“前面是什么”“再说一遍”）和“停”等命令，对应 `UserQuery` → 决策模块回路。
- `src/navigation/priority.py`：播报优先级比较与打断策略（`rank`、`is_urgent`、`should_interrupt`），是 B ↔ C 的边界工具。
- `src/navigation/session.py`：`SessionRecorder`，把每帧导航事件与用户追问存成可回放 JSON 日志，用于验收和复现。
- `src/navigation/announce.py`：`AnnouncementGate`，连续障碍/岔路的去重状态机：岔路闩锁只播报一次、动作抖动抑制。
- `src/navigation/config.py`：`NavigationConfig`，集中所有阈值，支持 JSON 读写与套用到各组件（可直接读取 `calibrate_imu.py` 的输出）。
- `src/navigation/segment.py`：`NavigationSegmenter`，上下台阶/连续障碍的分段状态机，只在进入/离开时提示一次。
- `src/navigation/loop.py`：`NavigationLoop`，解耦 IMU 高频与视觉低频的集成入口。
- `src/navigation/simulation.py`：模拟 IMU 采样生成器，示例与测试共用。
- `src/vision/smoothing.py`：`VisionSmoother`，按短窗口命中与置信度平滑，减少检测抖动。
- `src/navigation/app_bridge.py`：`NavigationCore` 统一入口，串联运动状态、融合定位与决策引擎，输出 `NavInterface`，并通过 `answer_query()` 应答追问。
- `src/vision/adapter.py`：把手机端检测管线输出翻译成 `VisionResult` 和地标观测（成员 A ↔ B 的接线）。
- `examples/navigation_demo.py`：使用模拟数据跑通障碍物绕行、台阶、漏检维持、转身过滤和路口。
- `examples/vision_adapter_demo.py`：把原始检测结果经适配层转成导航事件。
- `examples/localization_demo.py`：跑通 PDR → 地标重置 → 决策引擎 → `NavInterface`。
- `examples/app_config_demo.py`：模拟 App 启动：加载配置 → 设路径 → 断点恢复 → 保存会话。

### 统一动作词汇

导航建议只使用有限动作，避免语音提示复杂化：
`停下`、`向左`、`向右`、`直行`、`左前方绕行`、`右前方绕行`、`抬脚`、`慢行`、`注意玻璃门`、`请确认方向`。

可用 `from navigation import ACTION_VOCABULARY` 获取完整列表。

### 定位与决策（三个产物 + 验收）

| 产物 | 类 | 对应验收 |
|---|---|---|
| `SensorFusion` | `SensorFusion`（`fusion.py`）＋ `PdrTracker`（`pdr.py`） | 计步误差 < 10%；识别地标后重置坐标 |
| `DecisionEngine` | `DecisionEngine`（`decision.py`） | 结合目标点与障碍输出避障/导航指令 |
| `NavInterface` | `NavInterface`（`interface.py`） | 输出「方向＋距离＋动作」＋全局位置 |

示例：`examples/localization_demo.py`。测试 `tests/test_pdr.py`、`tests/test_fusion.py`、`tests/test_decision.py` 分别覆盖步数误差、地标重置和方向/距离/动作。

### 统一入口

`NavigationCore` 是唯一入口，串联三个产物：

```python
core = NavigationCore.create()
core.add_landmark(Landmark("door_a", 5.0, 0.0))
core.set_goal(5.0, 8.0)

pose = core.on_sensor_sample(sample)                       # IMU -> PDR 位姿
core.on_landmark_observations(observations)                # 地标 -> 坐标重置
interface = core.on_vision_result(vision)                  # 视觉 -> NavInterface
```

`on_vision_result` 返回 `NavInterface`（含 `position` 与 `action`）；首个 IMU 采样之前返回 `None`。

### 用户追问与控制命令

C 的语音模块把识别到的用户问题或命令转成文字，交给 `NavigationCore.answer_query()`；B 用最新空间状态作答，返回 `QueryResponse`（含 `text`、`action`、`priority`）交给 C 播报。

```python
response = core.answer_query("左边能走吗")   # -> QueryResponse(text="左侧可以通行。")
response = core.answer_query("前面是什么")   # 描述前方最近障碍或区域
response = core.answer_query("接下来怎么走") # 返回下一步动作（如“请直行。”）
response = core.answer_query("还有多远")     # 返回距目标距离与粗略用时
response = core.answer_query("再说一遍")     # 重复上一条导航提示
response = core.answer_query("停")           # action="停下"，priority="high"
```

`should_interrupt(new_priority, playing_priority)` 告诉 C 紧急提示是否可以打断普通播报（等级更高才打断）。测试见 `tests/test_query.py`、`tests/test_priority.py`。

### 会话记录与回放

给 `NavigationCore` 挂上 `SessionRecorder` 后，每次决策和追问都会自动记录，可导出 JSON 便于验收与复现：

```python
recorder = SessionRecorder()
core = NavigationCore.create(recorder)
# ... 正常喂 IMU 与视觉、调用 answer_query ...
recorder.save("session.json")                       # 导出
loaded = SessionRecorder.load("session.json")       # 加载
loaded.replay(lambda entry: print(entry.to_dict())) # 按顺序回放
```

记录类型：`interface`（导航接口 + 当帧视觉摘要）、`query`（用户追问与应答）。测试见 `tests/test_session.py`。

### 连续障碍与岔路去重

`NavigationPlanner` 内部用 `AnnouncementGate` 过滤“是否真的值得播报”，避免同一路口或左右来回跳的动作被反复提示：

- 岔路闩锁：同一路口只播报一次，离开路口区域后再次进入才重新播报；
- 抖动抑制：`switch_guard_s`（默认 1.5s）内改变障碍动作时，只有新事件优先级更高或距离明显更近（`closer_margin_m`）才允许替换。

阈值可通过 `AnnouncementGate` 构造参数调整；测试见 `tests/test_announce.py`。

### 统一配置

`NavigationConfig` 把 `MotionStateEstimator`、`SpatialTracker`、`NavigationPlanner`、`AnnouncementGate`、`SensorFusion` 的阈值集中管理：

```python
from navigation import NavigationConfig

config = NavigationConfig.load("config.json")        # 从 JSON 加载
config = NavigationConfig.from_calibration("thresholds.json")  # 直接读校准结果
core = NavigationCore.create()
config.apply_core(core)                              # 套用到统一入口

config.create_planner()                              # 或直接构造配好阈值的组件
config.save("config.json")
```

注意 `apply_core` 会替换 `motion_estimator` 实例（IMU 估计器带窗口状态）；其余组件就地更新。测试见 `tests/test_config.py`。

### 上下台阶与连续障碍分段

给 `NavigationPlanner` 挂上 `NavigationSegmenter` 后，一段台阶或一串障碍只提示一次，并在结束时给出收尾提示：

```python
from navigation import NavigationPlanner, NavigationSegmenter

planner = NavigationPlanner()
planner.segmenter = NavigationSegmenter(exit_gap_s=1.5)  # 默认关闭
```

- 进入台阶：`stairs_start` → “台阶开始，请抬脚，慢行。”
- 离开台阶：`stairs_end` → “台阶结束，可以继续前进。”
- 离开障碍：`clear` → “障碍已通过，可以继续前进。”

段的离开带滞回（`exit_gap_s` 内的空档不算离开）。测试见 `tests/test_segment.py`。

### 路径点断点恢复

`DecisionEngine` 的路径进度与位姿可导出、可恢复，用于 App 被杀后继续导航：

```python
state = core.export_state()          # 目标/路径进度 + 当前位姿
open("state.json", "w").write(json.dumps(state))
# 重启后：
core2 = NavigationCore.create()
core2.import_state(json.loads(open("state.json").read()))
```

`NavInterface` 还带有 `waypoint_index` 与 `waypoints_total`，方便界面显示“第几个点”。测试见 `tests/test_resume.py`。

### 视觉时间平滑

`VisionSmoother` 在检测器与决策之间降抖：按“标签 + 粗略方位”聚合短窗口，只有稳定出现（`min_hits`）且平滑置信度达标（`min_confidence`）的目标才放行。

```python
from vision import Detection, VisionSmoother

smoother = VisionSmoother(min_hits=2, min_confidence=0.4)
stable = smoother.update(detections)   # 逐帧调用，返回放行后的检测
```

测试见 `tests/test_vision_smoothing.py`。

### 地标重置异常值剔除

`SensorFusion` 默认接受任何有效地标校正（保持原行为）；设置 `max_jump_m` 后，若推算坐标与当前位姿偏差过大则拒绝该次校正：

```python
fusion = SensorFusion(max_jump_m=2.0)
```

可在 `NavigationConfig.fusion` 中配置并随 `apply_core` 生效。测试见 `tests/test_fusion_gating.py`。

### 实时节奏

`NavigationLoop` 让 IMU 与视觉按各自频率喂入：IMU 每条都推进位姿，视觉按 `vision_period_s` 节流。

```python
from navigation import NavigationLoop

loop = NavigationLoop.create(vision_period_s=0.2)
loop.on_imu(sample)          # 高频
interface = loop.on_vision(vision)   # 低频，未到周期返回 None
```

测试见 `tests/test_loop.py`。

### 开发校验（CI 与静态检查）

- `pyproject.toml` 配置了 ruff（`E/F/W/I`）与 mypy 的较宽松规则。
- `.github/workflows/tests.yml` 在 push/PR 时用多个 Python 版本跑测试套件；另有一个非阻塞的 lint 任务跑 `ruff` 与 `mypy`。

```powershell
ruff check .
mypy src
```

### 路径点与 TTC

- `DecisionEngine.set_path([(x1, y1), (x2, y2), ...])` 支持多目标路径点，到达一个后自动切换到下一个，最后一个才播报「到达目的地」。
- `SpatialTracker` 由距离时间序列估计闭合速度与碰撞时间 `time_to_collision_s`；`NavigationPlanner` 在 `TTC ≤ ttc_critical_s`（默认 1s）时把优先级升到 `critical`，`≤ ttc_high_s`（默认 2s）升到 `high`。

### 运行测试

使用标准库 `unittest`，无需额外依赖。在仓库根目录运行（`tests/__init__.py` 会自动把 `src` 加入路径）：

```powershell
python -m unittest discover -q
```

### 用真实日志校准 IMU 阈值

`MotionStateEstimator` 的阈值是起步值。把手机导出的 IMU 日志存成 CSV 后运行：

```powershell
python scripts/calibrate_imu.py path/to/imu_log.csv
python scripts/calibrate_imu.py path/to/imu_log.csv --output thresholds.json
```

脚本会统计动态加速度、角速度和垂直方向的分位数，并给出建议阈值，可直接覆盖 `MotionStateEstimator` 的同名字段。CSV 至少需要时间戳和三轴加速度列，角速度、朝向和磁力计可选，列名支持常见别名。

IMU 阈值和空间记忆时长目前都是可调试的起步值，需要用目标手机实测校准；模块本身不采集手机传感器，也不播放语音。
