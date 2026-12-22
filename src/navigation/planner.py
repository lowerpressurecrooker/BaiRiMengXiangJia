"""把视觉和运动状态转成稳定、简洁的导航事件。"""

from __future__ import annotations

from dataclasses import dataclass

from .models import MotionState, NavigationEvent, VisionObject, VisionResult


@dataclass
class NavigationPlanner:
    """基于当前状态生成导航建议，并抑制短时间重复提示。"""

    repeat_seconds: float = 3.0
    confidence_threshold: float = 0.45
    _last_key: tuple[str, str, str] | None = None
    _last_time: float = float("-inf")

    def update(
        self, vision: VisionResult, motion: MotionState
    ) -> NavigationEvent | None:
        if motion.fall_suspected:
            return self._emit(
                vision.timestamp, "possible_fall", "unknown", None, "停下",
                "critical", "fall_suspected", "检测到可能跌倒，请停下并确认是否需要帮助。"
            )

        if motion.turning or motion.movement in ("turning", "stationary", "stopped"):
            return None

        candidates = [
            item for item in vision.objects
            if item.confidence >= self.confidence_threshold
        ]
        if not candidates:
            return None
        return self._obstacle_event(vision, max(candidates, key=self._urgency))

    def _obstacle_event(
        self, vision: VisionResult, target: VisionObject
    ) -> NavigationEvent | None:
        kind = target.type.lower()
        if kind in {"stairs", "stair", "step", "台阶", "楼梯"}:
            return self._emit(
                vision.timestamp, "stairs_ahead", target.direction, target.distance_m,
                "抬脚", "critical", "stairs", "前方有台阶或楼梯，请抬脚，慢行。"
            )
        if kind in {"glass_door", "glass_doorway", "玻璃门"}:
            return self._emit(
                vision.timestamp, "glass_door_ahead", target.direction,
                target.distance_m, "慢行", "high", "glass_door",
                "前方有玻璃门，请慢行并注意。"
            )

        free = vision.free_space or {}
        left_open, right_open = bool(free.get("left")), bool(free.get("right"))
        if left_open and (not right_open or target.direction in ("front_right", "right")):
            action, spoken = "左前方绕行", "请向左绕行"
        elif right_open:
            action, spoken = "右前方绕行", "请向右绕行"
        elif left_open:
            action, spoken = "左前方绕行", "请向左绕行"
        else:
            action, spoken = "停下", "请停下"

        distance = f"约 {target.distance_m:.1f} 米" if target.distance_m is not None else "前方"
        priority = "high" if target.risk in ("high", "critical") else "normal"
        return self._emit(
            vision.timestamp, "obstacle_ahead", target.direction, target.distance_m,
            action, priority, kind or "obstacle",
            f"前方{distance}有障碍物，{spoken}。"
        )

    def _emit(
        self, timestamp: float, event: str, direction: str, distance_m: float | None,
        action: str, priority: str, reason: str, text: str
    ) -> NavigationEvent | None:
        key = (event, direction, action)
        if key == self._last_key and timestamp - self._last_time < self.repeat_seconds:
            return None
        self._last_key, self._last_time = key, timestamp
        return NavigationEvent(
            timestamp, event, direction, distance_m, action, priority, reason, text
        )  # type: ignore[arg-type]

    @staticmethod
    def _urgency(obj: VisionObject) -> tuple[int, float, float]:
        ranks = {"low": 0, "normal": 1, "high": 2, "critical": 3}
        kind = obj.type.lower()
        risk = ranks.get(obj.risk, 1)
        if kind in {"stairs", "stair", "step", "台阶", "楼梯"}:
            risk = max(risk, 3)
        elif kind in {"glass_door", "glass_doorway", "玻璃门"}:
            risk = max(risk, 2)
        distance = obj.distance_m if obj.distance_m is not None else float("inf")
        return risk, -distance, obj.confidence
