"""短时间空间状态追踪（组员 B）。

用带时间戳的短时记忆维持朝向、最近一次转向、可通行区域、障碍物是否靠近以及
是否处于路口/门口/楼梯附近。视觉短暂漏检时，这些记忆仍能支撑合理的导航提示。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from .models import MotionState, SpatialState, VisionObject, VisionResult

STAIR_TYPES = {"stairs", "stair", "step", "台阶", "楼梯"}
DOOR_TYPES = {"glass_door", "glass_doorway", "door", "玻璃门", "门"}
JUNCTION_TYPES = {"junction", "crossing", "intersection", "路口", "岔路"}


@dataclass
class SpatialTracker:
    """维护最近几秒的空间状态，并对过期信息自动衰减。"""

    memory_seconds: float = 3.0
    turn_min_deg: float = 18.0
    approach_drop_m: float = 0.3
    approach_window_s: float = 1.5

    _heading_deg: float | None = field(default=None, init=False)
    _heading_time: float = field(default=float("-inf"), init=False)
    _last_turn: str | None = field(default=None, init=False)
    _last_turn_time: float = field(default=float("-inf"), init=False)
    _free_space: dict[str, tuple[bool, float]] = field(default_factory=dict, init=False)
    _obstacle: VisionObject | None = field(default=None, init=False)
    _obstacle_time: float = field(default=float("-inf"), init=False)
    _distances: deque[tuple[float, float]] = field(default_factory=deque, init=False)
    _approaching: bool = field(default=False, init=False)
    _closing_speed: float | None = field(default=None, init=False)
    _zone: str | None = field(default=None, init=False)
    _zone_time: float = field(default=float("-inf"), init=False)

    def observe_motion(self, motion: MotionState) -> None:
        """记录朝向并根据朝向变化识别最近一次转向。"""

        if motion.heading_deg is None:
            return
        if self._heading_deg is not None:
            delta = _normalize_delta(motion.heading_deg - self._heading_deg)
            if abs(delta) >= self.turn_min_deg:
                self._last_turn = "left" if delta > 0 else "right"
                self._last_turn_time = motion.timestamp
        self._heading_deg = motion.heading_deg
        self._heading_time = motion.timestamp

    def observe_vision(self, vision: VisionResult) -> None:
        """刷新可通行区域、最近障碍物、靠近趋势和所在区域。"""

        for key, value in (vision.free_space or {}).items():
            self._free_space[key] = (bool(value), vision.timestamp)

        candidates = [obj for obj in vision.objects if obj.distance_m is not None]
        if not candidates:
            return
        target = min(candidates, key=lambda obj: obj.distance_m or float("inf"))
        self._obstacle = target
        self._obstacle_time = vision.timestamp
        self._distances.append((vision.timestamp, target.distance_m or 0.0))
        while (
            self._distances
            and vision.timestamp - self._distances[0][0] > self.approach_window_s
        ):
            self._distances.popleft()
        self._approaching = self._is_approaching()
        self._closing_speed = self._compute_closing_speed()

        zone = _zone_for(target)
        if zone is not None:
            self._zone = zone
            self._zone_time = vision.timestamp

    def snapshot(self, now: float) -> SpatialState:
        """生成当前时刻的空间状态，过期字段自动置空。"""

        heading = (
            self._heading_deg
            if now - self._heading_time <= self.memory_seconds
            else None
        )
        last_turn = (
            self._last_turn
            if now - self._last_turn_time <= self.memory_seconds
            else None
        )
        front_passable = self._passable(now, "front")
        left_passable = self._passable(now, "left")
        right_passable = self._passable(now, "right")

        recent_obstacle = (
            self._obstacle
            if now - self._obstacle_time <= self.memory_seconds
            else None
        )
        obstacle_age = (
            now - self._obstacle_time if recent_obstacle is not None else None
        )

        closing_speed = None
        time_to_collision = None
        if recent_obstacle is not None and recent_obstacle.distance_m is not None:
            closing_speed = self._closing_speed
            if closing_speed is not None and closing_speed > 0:
                time_to_collision = recent_obstacle.distance_m / closing_speed

        zone = self._zone if now - self._zone_time <= self.memory_seconds else None
        if front_passable is False and (left_passable or right_passable):
            zone = "junction"

        return SpatialState(
            timestamp=now,
            heading_deg=heading,
            last_turn=last_turn,
            last_turn_age_s=None if last_turn is None else now - self._last_turn_time,
            front_passable=front_passable,
            left_passable=left_passable,
            right_passable=right_passable,
            obstacle_approaching=self._approaching and recent_obstacle is not None,
            closing_speed_m_s=closing_speed,
            time_to_collision_s=time_to_collision,
            zone=zone,
            recent_obstacle=recent_obstacle,
            recent_obstacle_age_s=obstacle_age,
        )

    def _passable(self, now: float, direction: str) -> bool | None:
        entry = self._free_space.get(direction)
        if entry is None or now - entry[1] > self.memory_seconds:
            return None
        return entry[0]

    def _is_approaching(self) -> bool:
        if len(self._distances) < 2:
            return False
        first_time, first_distance = self._distances[0]
        last_time, last_distance = self._distances[-1]
        if last_time - first_time <= 0:
            return False
        return first_distance - last_distance >= self.approach_drop_m

    def _compute_closing_speed(self) -> float | None:
        """窗口内的闭合速度（米/秒）；未在靠近时返回较小/负值。"""

        if len(self._distances) < 2:
            return None
        first_time, first_distance = self._distances[0]
        last_time, last_distance = self._distances[-1]
        if last_time - first_time <= 0:
            return None
        return (first_distance - last_distance) / (last_time - first_time)


def _zone_for(obj: VisionObject) -> str | None:
    kind = obj.type.lower()
    if kind in STAIR_TYPES:
        return "stairs"
    if kind in DOOR_TYPES:
        return "door"
    if kind in JUNCTION_TYPES:
        return "junction"
    return None


def _normalize_delta(delta_deg: float) -> float:
    while delta_deg > 180.0:
        delta_deg -= 360.0
    while delta_deg < -180.0:
        delta_deg += 360.0
    return delta_deg
