"""导航接口：全局位置 + 下一步动作（组员 B ↔ C）。"""

from __future__ import annotations

from dataclasses import asdict, dataclass

from .models import Direction, Pose, Priority


@dataclass(frozen=True)
class NavInterface:
    """交给 App/语音层的统一接口，既含全局位置也含动作建议。"""

    timestamp: float
    position: Pose
    state: str
    action: str
    event: str
    priority: Priority
    text: str
    distance_m: float | None = None
    distance_to_goal_m: float | None = None
    direction_to_goal: Direction | None = None
    waypoint_index: int | None = None
    waypoints_total: int | None = None
    speak: bool = True

    def to_dict(self) -> dict[str, object]:
        """转换为可直接 JSON 序列化的字典。"""

        return asdict(self)
