"""IMU 航位推算与视觉地标的融合定位（组员 B）。

IMU 负责预测（PDR 积分），识别到已知地标后用「相对方向 + 距离」反推自身坐标，
直接覆盖漂移后的位置，实现坐标重置。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from math import cos, hypot, radians, sin

from .models import ImuSample, Landmark, LandmarkObservation, Pose
from .pdr import PdrTracker

BEARING_BY_DIRECTION: dict[str, float] = {
    "front": 0.0,
    "front_left": -30.0,
    "front_right": 30.0,
    "left": -90.0,
    "right": 90.0,
    "rear": 180.0,
    "unknown": 0.0,
}


@dataclass
class SensorFusion:
    """IMU＋视觉的融合模块：IMU 预测，地标校正。"""

    pdr: PdrTracker = field(default_factory=PdrTracker)
    landmarks: dict[str, Landmark] = field(default_factory=dict)
    min_confidence: float = 0.5
    max_jump_m: float | None = None
    last_pose: Pose | None = field(default=None, init=False)

    def add_landmark(self, landmark: Landmark) -> None:
        self.landmarks[landmark.id] = landmark

    def on_imu(self, sample: ImuSample) -> Pose:
        """每条 IMU 采样调用；用 PDR 推进位置。"""

        self.last_pose = self.pdr.update(sample)
        return self.last_pose

    def on_landmarks(
        self, observations: tuple[LandmarkObservation, ...]
    ) -> Pose | None:
        """识别到已知地标时调用；重置坐标并返回新位姿。"""

        best = self._best_observation(observations)
        if best is None or best.distance_m is None:
            return None
        landmark = self.landmarks[best.id]
        bearing = (
            best.bearing_deg
            if best.bearing_deg is not None
            else BEARING_BY_DIRECTION.get(best.direction, 0.0)
        )
        absolute = self.pdr.heading_deg + bearing
        new_x = landmark.x - best.distance_m * sin(radians(absolute))
        new_y = landmark.y - best.distance_m * cos(radians(absolute))

        if self.max_jump_m is not None:
            jump = hypot(new_x - self.pdr.x, new_y - self.pdr.y)
            if jump > self.max_jump_m:
                # 与当前位姿偏差过大，判为错误校正，拒绝。
                return None

        self.pdr.x = new_x
        self.pdr.y = new_y
        self.last_pose = Pose(
            best.timestamp, self.pdr.x, self.pdr.y, self.pdr.heading_deg,
            self.pdr.steps, "landmark",
        )
        return self.last_pose

    def pose(self) -> Pose:
        if self.last_pose is not None:
            return self.last_pose
        return self.pdr.pose(0.0)

    def reset_pose(self, pose: Pose) -> None:
        """把 PDR 状态直接设为给定位姿，用于断点恢复。"""

        self.pdr.x = pose.x
        self.pdr.y = pose.y
        self.pdr.heading_deg = pose.heading_deg
        self.pdr.steps = pose.steps
        self.last_pose = pose

    def _best_observation(
        self, observations: tuple[LandmarkObservation, ...]
    ) -> LandmarkObservation | None:
        best: LandmarkObservation | None = None
        for obs in observations:
            if obs.id not in self.landmarks:
                continue
            if obs.distance_m is None or obs.confidence < self.min_confidence:
                continue
            if best is None or obs.confidence > best.confidence:
                best = obs
        return best
