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
    """单次 IMU 采样；加速度单位 m/s²，角速度单位 deg/s。

    heading_deg 可来自手机方向信息；磁力计字段用于在缺少朝向时兜底估算。
    """

    timestamp: float
    acceleration_x: float
    acceleration_y: float
    acceleration_z: float
    gyro_z_deg_s: float
    heading_deg: float | None = None
    magnetic_x: float | None = None
    magnetic_y: float | None = None
    magnetic_z: float | None = None


@dataclass(frozen=True)
class SpatialState:
    """短时间内维护的空间状态快照，供导航决策使用。

    zone 取值如 "junction"、"door"、"stairs"，用于识别路口、门口和楼梯附近。
    """

    timestamp: float
    heading_deg: float | None = None
    last_turn: str | None = None
    last_turn_age_s: float | None = None
    front_passable: bool | None = None
    left_passable: bool | None = None
    right_passable: bool | None = None
    obstacle_approaching: bool = False
    closing_speed_m_s: float | None = None
    time_to_collision_s: float | None = None
    zone: str | None = None
    recent_obstacle: VisionObject | None = None
    recent_obstacle_age_s: float | None = None


@dataclass(frozen=True)
class Pose:
    """二维位姿；x/y 单位米，heading 以正北(+y)为 0°、顺时针为正。"""

    timestamp: float
    x: float = 0.0
    y: float = 0.0
    heading_deg: float = 0.0
    steps: int = 0
    source: str = "pdr"


@dataclass(frozen=True)
class Landmark:
    """已知全局坐标的地标，用于校正/重置位置。"""

    id: str
    x: float
    y: float
    type: str = "landmark"


@dataclass(frozen=True)
class LandmarkObservation:
    """视觉检测到的地标观测；bearing_deg 为相对用户朝向的水平角（右为正）。"""

    id: str
    confidence: float
    distance_m: float | None = None
    direction: Direction = "front"
    bearing_deg: float | None = None
    timestamp: float = 0.0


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
