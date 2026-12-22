"""决策引擎：结合目标点与障碍物生成导航/避障指令（组员 B）。

用状态机在 idle / navigating / avoiding / arrived 之间切换：高优先级障碍会让
状态进入 avoiding 并优先播报，否则沿目标点给出「方向 + 距离 + 动作」。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import atan2, degrees, hypot

from .interface import NavInterface
from .models import Direction, MotionState, Pose, VisionResult
from .planner import FORWARD, LEFT, RIGHT, NavigationPlanner

IDLE = "idle"
NAVIGATING = "navigating"
AVOIDING = "avoiding"
ARRIVED = "arrived"
ARRIVAL_ACTION = "到达目的地"
ARRIVAL_RADIUS_HINT = "已到达目的地附近。"


@dataclass
class DecisionEngine:
    """带目标点的决策状态机。"""

    planner: NavigationPlanner = field(default_factory=NavigationPlanner)
    goal: tuple[float, float] | None = None
    waypoints: list[tuple[float, float]] = field(default_factory=list)
    waypoint_index: int = 0
    arrival_radius_m: float = 1.0
    guidance_interval_s: float = 2.0
    heading_band_deg: float = 20.0
    state: str = IDLE
    _last_action: str | None = field(default=None, init=False)
    _last_time: float = field(default=float("-inf"), init=False)

    def set_goal(self, x: float, y: float) -> None:
        self.set_path([(x, y)])

    def set_path(self, waypoints: list[tuple[float, float]]) -> None:
        """设置一串路径点；到达一个后自动切换到下一个。"""

        points = [(float(x), float(y)) for x, y in waypoints]
        if not points:
            raise ValueError("path 至少需要一个路径点")
        self.waypoints = points
        self.waypoint_index = 0
        self.goal = points[0]
        self.state = NAVIGATING
        self._last_action = None

    def clear_goal(self) -> None:
        self.waypoints = []
        self.waypoint_index = 0
        self.goal = None
        self.state = IDLE

    def to_dict(self) -> dict[str, object]:
        """导出标定与路径状态，用于断点恢复。"""

        return {
            "goal": list(self.goal) if self.goal is not None else None,
            "waypoints": [list(point) for point in self.waypoints],
            "waypoint_index": self.waypoint_index,
            "state": self.state,
            "arrival_radius_m": self.arrival_radius_m,
            "guidance_interval_s": self.guidance_interval_s,
            "heading_band_deg": self.heading_band_deg,
        }

    def restore(self, data: dict[str, object]) -> None:
        """从 `to_dict()` 的结果恢复目标点与路径进度。"""

        waypoints = data.get("waypoints") or []
        self.waypoints = [(float(x), float(y)) for x, y in waypoints]  # type: ignore[misc]
        self.waypoint_index = int(data.get("waypoint_index", 0) or 0)
        if self.waypoints:
            self.waypoint_index = min(self.waypoint_index, len(self.waypoints) - 1)
            self.goal = self.waypoints[self.waypoint_index]
        elif data.get("goal"):
            goal = data["goal"]
            self.goal = (float(goal[0]), float(goal[1]))  # type: ignore[index]
        else:
            self.goal = None

        self.arrival_radius_m = float(data.get("arrival_radius_m", self.arrival_radius_m))
        self.guidance_interval_s = float(
            data.get("guidance_interval_s", self.guidance_interval_s)
        )
        self.heading_band_deg = float(data.get("heading_band_deg", self.heading_band_deg))
        self.state = str(data.get("state", self.state))
        self._last_action = None
        self._last_time = float("-inf")

    def update(
        self, vision: VisionResult, motion: MotionState, pose: Pose
    ) -> NavInterface:
        obstacle = self.planner.update(vision, motion)
        now = vision.timestamp

        if obstacle is not None and obstacle.priority in ("high", "critical"):
            self.state = AVOIDING
            return self._obstacle_interface(now, pose, obstacle)

        if self.goal is None:
            self.state = IDLE
            if obstacle is not None:
                return self._obstacle_interface(now, pose, obstacle)
            return self._build(now, pose, IDLE, "", "idle", "normal", "", speak=False)

        distance, bearing = self._goal_vector(pose)
        if distance <= self.arrival_radius_m:
            while self._advance_waypoint():
                distance, bearing = self._goal_vector(pose)
                if distance > self.arrival_radius_m:
                    break
            if distance <= self.arrival_radius_m:
                self.state = ARRIVED
                speak = self._should_speak(now, ARRIVAL_ACTION)
                return self._build(
                    now, pose, ARRIVED, ARRIVAL_ACTION, "arrived", "normal",
                    ARRIVAL_RADIUS_HINT, distance_to_goal_m=distance, speak=speak,
                )

        self.state = NAVIGATING
        action, direction = self._heading_action(bearing)
        text = f"距目标约 {distance:.1f} 米，请{action}。"
        speak = self._should_speak(now, action)
        return self._build(
            now, pose, NAVIGATING, action, f"goal_{direction}", "normal", text,
            distance_to_goal_m=distance, direction_to_goal=direction, speak=speak,
            distance_m=obstacle.distance_m if obstacle is not None else None,
        )

    def _goal_vector(self, pose: Pose) -> tuple[float, float]:
        goal_x, goal_y = self.goal  # type: ignore[misc]
        dx = goal_x - pose.x
        dy = goal_y - pose.y
        distance = hypot(dx, dy)
        bearing = degrees(atan2(dx, dy))
        return distance, _normalize(bearing - pose.heading_deg)

    def _advance_waypoint(self) -> bool:
        """切换到下一个路径点；已是最后一个则返回 False。"""

        if self.waypoint_index + 1 >= len(self.waypoints):
            return False
        self.waypoint_index += 1
        self.goal = self.waypoints[self.waypoint_index]
        self._last_action = None
        return True

    def _heading_action(self, bearing_deg: float) -> tuple[str, Direction]:
        if abs(bearing_deg) <= self.heading_band_deg:
            return FORWARD, "front"
        if bearing_deg < 0:
            return LEFT, "left"
        return RIGHT, "right"

    def _obstacle_interface(
        self, now: float, pose: Pose, obstacle
    ) -> NavInterface:
        return self._build(
            now, pose, self.state, obstacle.action, obstacle.event, obstacle.priority,
            obstacle.text, distance_m=obstacle.distance_m, speak=True,
        )

    def _build(
        self, now: float, pose: Pose, state: str, action: str, event: str,
        priority: str, text: str, *, distance_m: float | None = None,
        distance_to_goal_m: float | None = None,
        direction_to_goal: Direction | None = None, speak: bool,
    ) -> NavInterface:
        return NavInterface(
            timestamp=now, position=pose, state=state, action=action, event=event,
            priority=priority, text=text, distance_m=distance_m,
            distance_to_goal_m=distance_to_goal_m, direction_to_goal=direction_to_goal,
            waypoint_index=self.waypoint_index if self.waypoints else None,
            waypoints_total=len(self.waypoints) or None,
            speak=speak,
        )  # type: ignore[arg-type]

    def _should_speak(self, now: float, action: str) -> bool:
        if action == self._last_action and now - self._last_time < self.guidance_interval_s:
            return False
        self._last_action, self._last_time = action, now
        return True


def _normalize(angle_deg: float) -> float:
    while angle_deg > 180.0:
        angle_deg -= 360.0
    while angle_deg < -180.0:
        angle_deg += 360.0
    return angle_deg
