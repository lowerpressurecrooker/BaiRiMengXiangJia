"""组员 A/B/C 之间使用的数据结构。"""

from dataclasses import asdict, dataclass
from typing import Literal

Direction = Literal[
    "front", "front_left", "front_right", "left", "right", "rear", "unknown"
]
Priority = Literal["low", "normal", "high", "critical"]
Movement = Literal["stationary", "walking", "turning", "stopped", "stairs", "unknown"]


@dataclass(frozen=True)
class VisionObject:
    """视觉模块检测到的单个目标。"""

    type: str
    confidence: float
    direction: Direction
    distance_m: float | None
    risk: Priority = "normal"


@dataclass(frozen=True)
class VisionResult:
    """视觉模块输出；free_space 的值为对应方向是否可通行。"""

    timestamp: float
    objects: tuple[VisionObject, ...] = ()
    free_space: dict[str, bool] | None = None


@dataclass(frozen=True)
class MotionState:
    """由 IMU/步态模块整理的当前运动状态。"""

    timestamp: float
    movement: Movement = "unknown"
    heading_deg: float | None = None
    turning: bool = False
    fall_suspected: bool = False


@dataclass(frozen=True)
class ImuSample:
    """单次 IMU 采样；加速度单位 m/s²，角速度单位 deg/s。"""

    timestamp: float
    acceleration_x: float
    acceleration_y: float
    acceleration_z: float
    gyro_z_deg_s: float
    heading_deg: float | None = None


@dataclass(frozen=True)
class NavigationEvent:
    """交给语音模块的导航建议。"""

    timestamp: float
    event: str
    direction: Direction
    distance_m: float | None
    action: str
    priority: Priority
    reason: str
    text: str

    def to_dict(self) -> dict[str, object]:
        """转换为可直接 JSON 序列化的字典。"""

        return asdict(self)
