"""从 IMU 采样估算基础运动状态（组员 B）。"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from math import sqrt

from .models import ImuSample, MotionState


@dataclass
class MotionStateEstimator:
    """用短窗口加速度变化识别行走，用陀螺仪角速度识别转向。"""

    window_size: int = 8
    walking_threshold: float = 0.8
    turning_threshold_deg_s: float = 35.0
    _magnitudes: deque[float] = field(default_factory=deque, init=False)

    def update(self, sample: ImuSample) -> MotionState:
        magnitude = sqrt(
            sample.acceleration_x**2
            + sample.acceleration_y**2
            + sample.acceleration_z**2
        )
        dynamic_acceleration = abs(magnitude - 9.81)
        self._magnitudes.append(dynamic_acceleration)
        while len(self._magnitudes) > self.window_size:
            self._magnitudes.popleft()

        moving = (
            len(self._magnitudes) >= min(3, self.window_size)
            and sum(self._magnitudes) / len(self._magnitudes) >= self.walking_threshold
        )
        turning = abs(sample.gyro_z_deg_s) >= self.turning_threshold_deg_s
        movement = "turning" if turning else "walking" if moving else "stationary"
        return MotionState(
            timestamp=sample.timestamp,
            movement=movement,
            heading_deg=sample.heading_deg,
            turning=turning,
        )
