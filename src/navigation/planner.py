"""把视觉和运动状态转成稳定、简洁的导航事件（组员 B）。

职责：
- 把检测结果转成「方向 + 距离 + 动作」；
- 用转向/行走状态过滤无效提示；
- 对高风险事件做优先级排序；
- 视觉短暂漏检时，借助短时空间状态维持合理提示；
- 抑制因检测抖动导致的连续重复触发。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .announce import AnnouncementGate
from .models import MotionState, NavigationEvent, SpatialState, VisionObject, VisionResult
from .segment import NavigationSegmenter
from .spatial import DOOR_TYPES, JUNCTION_TYPES, STAIR_TYPES, SpatialTracker

STOP = "停下"
LEFT = "向左"
RIGHT = "向右"
FORWARD = "直行"
AVOID_LEFT = "左前方绕行"
AVOID_RIGHT = "右前方绕行"
STEP_UP = "抬脚"
SLOW = "慢行"
GLASS = "注意玻璃门"
CONFIRM = "请确认方向"

ACTION_VOCABULARY = (STOP, LEFT, RIGHT, FORWARD, AVOID_LEFT, AVOID_RIGHT, STEP_UP, SLOW, GLASS, CONFIRM)

_RISK_RANK = {"low": 0, "normal": 1, "high": 2, "critical": 3}


@dataclass
class NavigationPlanner:
    """基于当前状态生成导航建议，并抑制短时间重复提示。"""

    repeat_seconds: float = 3.0
    reminder_seconds: float = 2.5
    confidence_threshold: float = 0.45
    stationary_confidence_threshold: float = 0.6
    close_distance_m: float = 0.9
    ttc_critical_s: float = 1.0
    ttc_high_s: float = 2.0
    tracker: SpatialTracker = field(default_factory=SpatialTracker)
    gate: AnnouncementGate = field(default_factory=AnnouncementGate)
    segmenter: NavigationSegmenter | None = None
    _last_key: tuple[str, str, str] | None = None
    _last_time: float = float("-inf")

    def update(
        self, vision: VisionResult, motion: MotionState
    ) -> NavigationEvent | None:
        self.tracker.observe_motion(motion)
        self.tracker.observe_vision(vision)
        now = vision.timestamp

        if motion.fall_suspected:
            return self._emit(
                now, "possible_fall", "unknown", None, STOP,
                "critical", "fall_suspected",
                "检测到可能跌倒或绊倒，请停下并确认是否需要帮助。",
            )

        if motion.turning or motion.movement == "turning":
            return None

        state = self.tracker.snapshot(now)
        self.gate.observe(state)
        threshold = self.confidence_threshold
        if motion.movement in ("stationary", "stopped"):
            threshold = max(threshold, self.stationary_confidence_threshold)

        candidates = [obj for obj in vision.objects if obj.confidence >= threshold]
        if candidates:
            event = self._obstacle_event(now, max(candidates, key=self._urgency), state)
        else:
            event = self._maintained_event(now, motion, state)

        if self.segmenter is not None:
            boundary = self.segmenter.update(
                motion, state, obstacle_active=event is not None, now=now
            )
            if event is None and boundary is not None:
                event = boundary
        return self.gate.filter(event, now)

    def _obstacle_event(
        self, now: float, target: VisionObject, state: SpatialState, maintained: bool = False
    ) -> NavigationEvent | None:
        kind = target.type.lower()
        reason_suffix = "_maintained" if maintained else ""
        interval = self.reminder_seconds if maintained else self.repeat_seconds

        if kind in STAIR_TYPES:
            return self._emit(
                now, "stairs_ahead", target.direction, target.distance_m,
                STEP_UP, "critical", "stairs" + reason_suffix,
                "前方有台阶或楼梯，请抬脚，慢行。", interval,
            )
        if kind in DOOR_TYPES:
            return self._emit(
                now, "glass_door_ahead", target.direction, target.distance_m,
                GLASS, "high", "glass_door" + reason_suffix,
                "前方有玻璃门，请慢行并注意。", interval,
            )
        if kind in JUNCTION_TYPES:
            return self._emit(
                now, "junction_ahead", target.direction, target.distance_m,
                CONFIRM, "normal", "junction" + reason_suffix,
                "前方是路口，请确认前进方向。", interval,
            )

        action, spoken = self._avoid_action(target, state)
        distance = (
            f"约 {target.distance_m:.1f} 米"
            if target.distance_m is not None
            else "前方"
        )
        priority = self._priority(target, state)
        return self._emit(
            now, "obstacle_ahead", target.direction, target.distance_m,
            action, priority, (kind or "obstacle") + reason_suffix,
            f"前方{distance}有障碍物，{spoken}。", interval,
        )

    def _avoid_action(self, target: VisionObject, state: SpatialState) -> tuple[str, str]:
        left_open = bool(state.left_passable)
        right_open = bool(state.right_passable)
        front_open = bool(state.front_passable)

        too_close = (
            target.distance_m is not None
            and target.distance_m <= self.close_distance_m
        )
        if too_close and not (left_open or right_open):
            return STOP, "请停下"

        if target.direction in ("front_right", "right"):
            if left_open:
                return AVOID_LEFT, "请向左前方绕行"
            if front_open:
                return FORWARD, "请直行通过"
        if target.direction in ("front_left", "left"):
            if right_open:
                return AVOID_RIGHT, "请向右前方绕行"
            if front_open:
                return FORWARD, "请直行通过"

        if left_open and not right_open:
            return AVOID_LEFT, "请向左前方绕行"
        if right_open and not left_open:
            return AVOID_RIGHT, "请向右前方绕行"
        if left_open and right_open:
            return CONFIRM, "请确认绕行方向"
        return STOP, "请停下"

    def _maintained_event(
        self, now: float, motion: MotionState, state: SpatialState
    ) -> NavigationEvent | None:
        """视觉漏检时，用最近状态维持合理提示。"""

        if state.recent_obstacle is not None and state.recent_obstacle_age_s is not None:
            still_relevant = (
                state.obstacle_approaching
                or motion.movement in ("walking", "stairs")
            )
            if state.recent_obstacle_age_s <= self.tracker.memory_seconds and still_relevant:
                return self._obstacle_event(now, state.recent_obstacle, state, maintained=True)

        if state.zone == "stairs":
            return self._emit(
                now, "stairs_reminder", "front", None, STEP_UP, "high",
                "stairs_memory", "最近检测到台阶，请抬脚，慢行。",
            )
        if state.zone == "junction" or (
            state.front_passable is False
            and (state.left_passable or state.right_passable)
        ):
            return self._emit(
                now, "junction_ahead", "front", None, CONFIRM, "normal",
                "junction_memory", "前方是路口，请确认前进方向。",
            )
        return None

    def _priority(self, target: VisionObject, state: SpatialState) -> str:
        rank = _RISK_RANK.get(target.risk, 1)
        if target.distance_m is not None and target.distance_m <= self.close_distance_m:
            rank = max(rank, 2)
            if not (state.left_passable or state.right_passable):
                rank = 3
        ttc = state.time_to_collision_s
        if ttc is not None:
            if ttc <= self.ttc_critical_s:
                rank = 3
            elif ttc <= self.ttc_high_s:
                rank = max(rank, 2)
        return ("low", "normal", "high", "critical")[rank]

    def _emit(
        self, timestamp: float, event: str, direction: str, distance_m: float | None,
        action: str, priority: str, reason: str, text: str, interval: float | None = None
    ) -> NavigationEvent | None:
        window = self.repeat_seconds if interval is None else interval
        key = (event, direction, action)
        if key == self._last_key and timestamp - self._last_time < window:
            return None
        self._last_key, self._last_time = key, timestamp
        return NavigationEvent(
            timestamp, event, direction, distance_m, action, priority, reason, text
        )  # type: ignore[arg-type]

    @staticmethod
    def _urgency(obj: VisionObject) -> tuple[int, float, float]:
        kind = obj.type.lower()
        risk = _RISK_RANK.get(obj.risk, 1)
        if kind in STAIR_TYPES:
            risk = max(risk, 3)
        elif kind in DOOR_TYPES:
            risk = max(risk, 2)
        distance = obj.distance_m if obj.distance_m is not None else float("inf")
        return risk, -distance, obj.confidence
