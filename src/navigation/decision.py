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
    arrival_radius_m: float = 1.0
    guidance_interval_s: float = 2.0
    heading_band_deg: float = 20.0
    state: str = IDLE
    _last_action: str | None = field(default=None, init=False)
    _last_time: float = field(default=float("-inf"), init=False)

    def set_goal(self, x: float, y: float) -> None:
        self.goal = (x, y)
        self.state = NAVIGATING
        self._last_action = None

    def clear_goal(self) -> None:
        self.goal = None
        self.state = IDLE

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
