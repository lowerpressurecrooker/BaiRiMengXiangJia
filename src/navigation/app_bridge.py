"""统一入口：把 IMU、视觉与地标接进定位与决策，输出 NavInterface（组员 B）。"""

from __future__ import annotations

from dataclasses import dataclass, field

from .decision import DecisionEngine
from .fusion import SensorFusion
from .interface import NavInterface
from .models import (
    ImuSample,
    Landmark,
    LandmarkObservation,
    MotionState,
    Pose,
    VisionResult,
)
from .motion import MotionStateEstimator


@dataclass
class NavigationCore:
    """A 提供视觉/地标，手机提供 IMU，C 接收统一导航接口。

    内部串联：MotionStateEstimator（运动状态）→ SensorFusion（PDR + 地标重置）
    → DecisionEngine（目标点 + 障碍决策）。
    """

    motion_estimator: MotionStateEstimator = field(default_factory=MotionStateEstimator)
    fusion: SensorFusion = field(default_factory=SensorFusion)
    decision: DecisionEngine = field(default_factory=DecisionEngine)
    _motion: MotionState | None = field(default=None, init=False)

    @classmethod
    def create(cls) -> "NavigationCore":
        return cls()

    def add_landmark(self, landmark: Landmark) -> None:
        self.fusion.add_landmark(landmark)

    def set_goal(self, x: float, y: float) -> None:
        self.decision.set_goal(x, y)

    def set_path(self, waypoints: list[tuple[float, float]]) -> None:
        self.decision.set_path(waypoints)

    def clear_goal(self) -> None:
        self.decision.clear_goal()

    def on_sensor_sample(self, sample: ImuSample) -> Pose:
        """C 的手机端每收到一条 IMU 采样时调用；返回当前位姿。"""

        self._motion = self.motion_estimator.update(sample)
        return self.fusion.on_imu(sample)

    def on_landmark_observations(
        self, observations: tuple[LandmarkObservation, ...]
    ) -> Pose | None:
        """A 识别到已知地标时调用；返回重置后的位姿（无法校正时为 None）。"""

        return self.fusion.on_landmarks(observations)

    def on_vision_result(self, result: VisionResult) -> NavInterface | None:
        """A 产出检测结果时调用；返回统一导航接口，交给 C 的播报队列。"""

        if self._motion is None:
            return None
        return self.decision.update(result, self._motion, self.fusion.pose())

    @property
    def pose(self) -> Pose:
        return self.fusion.pose()
