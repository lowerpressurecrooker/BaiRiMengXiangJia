"""实时节奏封装：解耦 IMU 高频与视觉低频（组员 B ↔ C 集成用）。

手机 IMU 往往几十赫兹，而视觉检测只有几赫兹。`NavigationLoop` 让 IMU 每来一条
就推进位姿，而视觉结果按 `vision_period_s` 节流后才送入决策，避免高开销的
检测帧把决策刷爆。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .app_bridge import NavigationCore
from .interface import NavInterface
from .models import ImuSample, Pose, VisionResult


@dataclass
class NavigationLoop:
    """把 IMU 采样与视觉结果按各自节奏喂给 `NavigationCore`。"""

    core: NavigationCore = field(default_factory=NavigationCore.create)
    vision_period_s: float = 0.2
    _last_vision_ts: float = field(default=float("-inf"), init=False)

    @classmethod
    def create(cls, vision_period_s: float = 0.2) -> "NavigationLoop":
        return cls(vision_period_s=vision_period_s)

    def on_imu(self, sample: ImuSample) -> Pose:
        """每条 IMU 采样都推进位姿。"""

        return self.core.on_sensor_sample(sample)

    def on_vision(self, result: VisionResult) -> NavInterface | None:
        """视觉结果按周期节流；未到周期则返回 None（表示跳过本帧）。"""

        if result.timestamp - self._last_vision_ts < self.vision_period_s:
            return None
        self._last_vision_ts = result.timestamp
        return self.core.on_vision_result(result)
