"""从 IMU 采样估算行走、静止、停止、转向、上下台阶和异常状态（组员 B）。

所有阈值都是可调试的起步值：需要用目标手机实测校准。模块只做状态估算，
不直接采集传感器，也不播放语音。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from math import atan2, degrees, sqrt

from .models import ImuSample, MotionState

GRAVITY = 9.81


@dataclass
class MotionStateEstimator:
    """用滑动窗口识别步态，用陀螺仪角速度识别转向，用垂直加速度识别台阶。

    跌倒/绊倒基于冲击加速度（瞬时幅值）和短时失重（幅值骤降）判定，并会保持
    一小段时间，避免只被单帧触发。
    """

    window_size: int = 8
    walking_threshold: float = 0.8
    turning_threshold_deg_s: float = 35.0
    stair_step_threshold: float = 2.2
    stair_min_steps: int = 3
    fall_impact_threshold: float = 22.0
    freefall_threshold: float = 3.5
    stopped_seconds: float = 0.6
    fall_hold_seconds: float = 3.0

    _magnitudes: deque[float] = field(init=False)
    _vertical: deque[float] = field(init=False)
    _last_motion_time: float = field(default=float("-inf"), init=False)
    _ever_moved: bool = field(default=False, init=False)
    _freefall_time: float = field(default=float("-inf"), init=False)
    _fall_until: float = field(default=float("-inf"), init=False)

    def __post_init__(self) -> None:
        self._magnitudes = deque(maxlen=self.window_size)
        self._vertical = deque(maxlen=self.window_size)

    def update(self, sample: ImuSample) -> MotionState:
        magnitude = sqrt(
            sample.acceleration_x ** 2
            + sample.acceleration_y ** 2
            + sample.acceleration_z ** 2
        )
        dynamic_acceleration = abs(magnitude - GRAVITY)
        self._magnitudes.append(dynamic_acceleration)

        vertical_dynamic = sample.acceleration_z - GRAVITY
        self._vertical.append(vertical_dynamic)

        moving = (
            len(self._magnitudes) >= min(3, self.window_size)
            and sum(self._magnitudes) / len(self._magnitudes) >= self.walking_threshold
        )
        if moving:
            self._last_motion_time = sample.timestamp
            self._ever_moved = True

        turning = abs(sample.gyro_z_deg_s) >= self.turning_threshold_deg_s
        stairs = moving and self._count_steps() >= self.stair_min_steps

        if magnitude <= self.freefall_threshold:
            self._freefall_time = sample.timestamp
        recent_freefall = sample.timestamp - self._freefall_time <= 1.5
        if magnitude >= self.fall_impact_threshold and (
            recent_freefall or dynamic_acceleration >= self.fall_impact_threshold * 0.5
        ):
            self._fall_until = sample.timestamp + self.fall_hold_seconds
        fall_suspected = sample.timestamp <= self._fall_until

        if turning:
            movement = "turning"
        elif stairs:
            movement = "stairs"
        elif moving:
            movement = "walking"
        elif self._ever_moved and sample.timestamp - self._last_motion_time >= self.stopped_seconds:
            movement = "stopped"
        else:
            movement = "stationary"

        return MotionState(
            timestamp=sample.timestamp,
            movement=movement,
            heading_deg=self._heading(sample),
            turning=turning,
            fall_suspected=fall_suspected,
        )

    def _count_steps(self) -> int:
        """统计滑动窗口内垂直方向的步态峰值，连续多步即判定为上下台阶。"""

        values = list(self._vertical)
        steps = 0
        for index in range(1, len(values) - 1):
            current = values[index]
            if (
                current >= self.stair_step_threshold
                and current > values[index - 1]
                and current >= values[index + 1]
            ):
                steps += 1
        return steps

    @staticmethod
    def _heading(sample: ImuSample) -> float | None:
        """优先使用手机朝向，缺失时用磁力计兜底。"""

        if sample.heading_deg is not None:
            return sample.heading_deg
        if sample.magnetic_x is not None and sample.magnetic_y is not None:
            return degrees(atan2(sample.magnetic_y, sample.magnetic_x)) % 360.0
        return None
