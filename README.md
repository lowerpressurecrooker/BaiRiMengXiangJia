# BaiRiMengXiangJia
For HACKBRIDGE

## 室内导航辅助模块（组员 B）

当前仓库加入了空间状态估算与导航决策的 Python 起步模块。

### 三人分工（从左到右）

| 左：成员 A（感知） | 中：成员 B（状态与决策） | 右：成员 C（App 与交互） |
|---|---|---|
| 摄像头、目标检测、距离/方向和可通行区域 | IMU 状态估算、风险排序、动作建议和提示去重 | 手机 App、传感器接入、TTS 播报和语音打断 |
| 输出 `VisionResult` | 接收视觉与 IMU 数据，输出 `NavigationEvent` | 把 IMU 交给 B，把导航事件交给语音模块 |

数据流：**A（左）→ B（中）→ C（右）**。

### 运行模拟示例

需要 Python 3.10 或更高版本。在仓库根目录运行：

```powershell
$env:PYTHONPATH = "src"
python examples/navigation_demo.py
```

核心文件：

- `src/navigation/models.py`：A、B、C 共用的数据结构。
- `src/navigation/motion.py`：从手机 IMU 采样估算行走、静止和转向。
- `src/navigation/planner.py`：结合视觉与运动状态生成导航建议。
- `src/navigation/app_bridge.py`：App 接线入口，连接视觉输入、IMU 输入和导航事件输出。
- `examples/navigation_demo.py`：使用模拟数据跑通一次导航流程。

IMU 阈值目前是可调试的起步值，需要用目标手机实测校准；模块本身不采集手机传感器，也不播放语音。
