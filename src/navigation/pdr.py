"""行人航位推算（PDR）：计步、步长估计与位姿积分（组员 B）。

步骤检测基于加速度幅值的带滞回峰值检测，步长用 Weinberg 经验模型估计，
朝向优先取手机方向信息，缺失时用陀螺仪 z 轴积分兜底。阈值均需实测校准。
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from math import cos, radians, sin, sqrt

from .models import ImuSample, Pose

GRAVITY = 9.81


@dataclass
class StepDetector:
    """带滞回和最小间隔的步数检测，避免一步被计多次。"""

    high_threshold: float = 0.9
    low_threshold: float = 0.3
    min_step_interval_s: float = 0.3
    amplitude_window: int = 40

    _armed: bool = field(default=True, init=False)
    _last_step_time: float = field(default=float("-inf"), init=False)
    _recent: deque[float] = field(init=False)
    last_amplitude: float = field(default=0.0, init=False)

    def __post_init__(self) -> None:
        self._recent = deque(maxlen=self.amplitude_window)

    def update(self, sample: ImuSample) -> bool:
        """返回本条采样是否检测到一个新步伐。"""

        magnitude = sqrt(
            sample.acceleration_x ** 2
            + sample.acceleration_y ** 2
            + sample.acceleration_z ** 2
        )
        dynamic = abs(magnitude - GRAVITY)
        self._recent.append(dynamic)

        if (
            self._armed
            and dynamic >= self.high_threshold
            and sample.timestamp - self._last_step_time >= self.min_step_interval_s
        ):
            self._armed = False
            self._last_step_time = sample.timestamp
            self.last_amplitude = max(self._recent) - min(self._recent)
            return True
        if dynamic <= self.low_threshold:
            self._armed = True
        return False


@dataclass
class StrideLengthEstimator:
    """Weinberg 步长模型：步长 = k * (a_max - a_min) ** 0.25，并做上下限裁剪。"""

    coefficient: float = 0.45
    min_m: float = 0.4
    max_m: float = 0.9

    def estimate(self, step_amplitude: float) -> float:
        value = self.coefficient * (max(step_amplitude, 0.0) ** 0.25)
        return min(max(value, self.min_m), self.max_m)


@dataclass
class PdrTracker:
    """逐帧积分步长得到 x/y，返回当前 Pose。"""

    step_detector: StepDetector = field(default_factory=StepDetector)
    stride: StrideLengthEstimator = field(default_factory=StrideLengthEstimator)
    x: float = 0.0
    y: float = 0.0
    heading_deg: float = 0.0
    steps: int = 0
    _last_time: float = field(default=float("-inf"), init=False)

    def update(self, sample: ImuSample) -> Pose:
        self._update_heading(sample)
        if self.step_detector.update(sample):
            self._advance(self.step_detector.last_amplitude)
        self._last_time = sample.timestamp
        return self.pose(sample.timestamp)

    def pose(self, timestamp: float) -> Pose:
        return Pose(timestamp, self.x, self.y, self.heading_deg, self.steps, "pdr")

    def _update_heading(self, sample: ImuSample) -> None:
        if sample.heading_deg is not None:
            self.heading_deg = sample.heading_deg % 360.0
            return
        if self._last_time != float("-inf"):
            delta = sample.timestamp - self._last_time
            self.heading_deg = (self.heading_deg + sample.gyro_z_deg_s * delta) % 360.0

    def _advance(self, amplitude: float) -> None:
        length = self.stride.estimate(amplitude)
        self.x += length * sin(radians(self.heading_deg))
        self.y += length * cos(radians(self.heading_deg))
        self.steps += 1
