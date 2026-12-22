"""连续障碍与岔路的去重状态机（组员 B）。

在 `NavigationPlanner` 生成事件之上做一层“是否真的值得播报”的过滤：

- 岔路闩锁：同一路口只播报一次，直到离开路口区域后再次进入才重新播报；
- 抖动抑制：短时间内不停切换障碍动作（左绕/右绕来回跳）时，保持当前播报，
  只有新事件优先级更高或明显更近时才允许替换。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import NavigationEvent, SpatialState
from .priority import rank

JUNCTION_EVENTS = {"junction_ahead", "junction_reminder"}


@dataclass
class AnnouncementGate:
    """决定新事件能否覆盖上一次播报。"""

    switch_guard_s: float = 1.5
    closer_margin_m: float = 0.4

    _junction_active: bool = field(default=False, init=False)
    _current_key: tuple[str, str] | None = field(default=None, init=False)
    _current_priority: str = field(default="normal", init=False)
    _current_distance: float | None = field(default=None, init=False)
    _current_time: float = field(default=float("-inf"), init=False)

    def observe(self, state: SpatialState) -> None:
        """每帧调用，用于释放岔路闩锁。"""

        if state.zone != "junction":
            self._junction_active = False

    def filter(
        self, event: NavigationEvent | None, now: float
    ) -> NavigationEvent | None:
        """返回允许播报的事件，或 None 表示应抑制。"""

        if event is None:
            return None
        if event.event in JUNCTION_EVENTS:
            return self._filter_junction(event, now)
        return self._filter_obstacle(event, now)

    def _filter_junction(
        self, event: NavigationEvent, now: float
    ) -> NavigationEvent | None:
        if self._junction_active:
            return None
        self._junction_active = True
        return event

    def _filter_obstacle(
        self, event: NavigationEvent, now: float
    ) -> NavigationEvent | None:
        key = (event.event, event.action)
        if self._current_key is None or key == self._current_key:
            self._remember(key, event, now)
            return event

        # 已经切换了动作：守卫窗口内只接受“更紧急”或“明显更近”的新事件。
        if now - self._current_time >= self.switch_guard_s:
            self._remember(key, event, now)
            return event
        if rank(event.priority) > rank(self._current_priority):
            self._remember(key, event, now)
            return event
        if rank(event.priority) == rank(self._current_priority) and self._clearly_closer(event):
            self._remember(key, event, now)
            return event
        return None

    def _clearly_closer(self, event: NavigationEvent) -> bool:
        if (
            self._current_distance is None
            or event.distance_m is None
            or event.distance_m >= self._current_distance - self.closer_margin_m
        ):
            return False
        return True

    def _remember(self, key: tuple[str, str], event: NavigationEvent, now: float) -> None:
        self._current_key = key
        self._current_priority = event.priority
        self._current_distance = event.distance_m
        self._current_time = now
