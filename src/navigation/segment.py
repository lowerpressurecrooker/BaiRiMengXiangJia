"""上下台阶与连续障碍的分段状态机（组员 B）。

把一段连续的台阶或一串障碍当作一个“段”来管理，只在进入/离开时提示一次，
避免每一级台阶、每一个障碍都重复播报。典型输出：

- 进入台阶：台阶开始，请抬脚，慢行。
- 离开台阶：台阶结束，可以继续前进。
- 离开障碍：障碍已通过，可以继续前进。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import MotionState, NavigationEvent, SpatialState

# 动作词与 planner.ACTION_VOCABULARY 保持一致，此处直接内联以避免循环导入。
STEP_UP = "抬脚"
FORWARD = "直行"

IDLE = "idle"
STAIRS = "stairs"
OBSTACLE = "obstacle"


@dataclass
class NavigationSegmenter:
    """跟踪当前处于“空闲 / 台阶段 / 障碍段”，返回段边界事件。"""

    exit_gap_s: float = 1.5
    _mode: str = field(default=IDLE, init=False)
    _last_active: float = field(default=float("-inf"), init=False)

    @property
    def mode(self) -> str:
        return self._mode

    def update(
        self,
        motion: MotionState,
        spatial: SpatialState,
        obstacle_active: bool,
        now: float,
    ) -> NavigationEvent | None:
        desired = self._desired(motion, spatial, obstacle_active)
        if desired != IDLE:
            self._last_active = now

        if desired == self._mode:
            return None

        if desired == IDLE and now - self._last_active < self.exit_gap_s:
            # 段内短暂的空档不算离开，保持当前段。
            return None

        previous = self._mode
        self._mode = desired
        return self._boundary_event(previous, desired, now)

    def _desired(
        self, motion: MotionState, spatial: SpatialState, obstacle_active: bool
    ) -> str:
        if motion.movement == "stairs" or spatial.zone == "stairs":
            return STAIRS
        if obstacle_active or spatial.recent_obstacle is not None:
            return OBSTACLE
        return IDLE

    def _boundary_event(
        self, previous: str, desired: str, now: float
    ) -> NavigationEvent | None:
        if desired == STAIRS and previous != STAIRS:
            return NavigationEvent(
                now, "stairs_start", "front", None, STEP_UP, "high",
                "segment_stairs_start", "台阶开始，请抬脚，慢行。",
            )  # type: ignore[arg-type]
        if previous == STAIRS and desired != STAIRS:
            return NavigationEvent(
                now, "stairs_end", "front", None, FORWARD, "normal",
                "segment_stairs_end", "台阶结束，可以继续前进。",
            )  # type: ignore[arg-type]
        if previous == OBSTACLE and desired == IDLE:
            return NavigationEvent(
                now, "clear", "front", None, FORWARD, "low",
                "segment_clear", "障碍已通过，可以继续前进。",
            )  # type: ignore[arg-type]
        return None
