"""统一入口：把 IMU、视觉与地标接进定位与决策，输出 NavInterface（组员 B）。"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field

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
from .query import QueryHandler, QueryResponse
from .session import SessionRecorder


@dataclass
class NavigationCore:
    """A 提供视觉/地标，手机提供 IMU，C 接收统一导航接口。

    内部串联：MotionStateEstimator（运动状态）→ SensorFusion（PDR + 地标重置）
    → DecisionEngine（目标点 + 障碍决策）。
    """

    motion_estimator: MotionStateEstimator = field(default_factory=MotionStateEstimator)
    fusion: SensorFusion = field(default_factory=SensorFusion)
    decision: DecisionEngine = field(default_factory=DecisionEngine)
    query_handler: QueryHandler = field(default_factory=QueryHandler)
    recorder: SessionRecorder | None = None
    _motion: MotionState | None = field(default=None, init=False)
    _last_timestamp: float = field(default=0.0, init=False)
    _last_interface: NavInterface | None = field(default=None, init=False)

    @classmethod
    def create(cls, recorder: SessionRecorder | None = None) -> "NavigationCore":
        return cls(recorder=recorder)

    def attach_recorder(self, recorder: SessionRecorder) -> None:
        """挂载会话记录器，之后每次决策和追问都会被记录。"""

        self.recorder = recorder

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
        interface = self.decision.update(result, self._motion, self.fusion.pose())
        self._last_timestamp = result.timestamp
        self._last_interface = interface
        if self.recorder is not None:
            self.recorder.record_interface(interface, result)
        return interface

    def answer_query(self, query_text: str) -> QueryResponse:
        """C 把用户的追问或命令交进来；B 结合最新空间状态作答。

        返回的文本通过 `QueryResponse.text` 交给 C 播报。
        """

        state = None
        if self._last_timestamp > 0.0:
            state = self.decision.planner.tracker.snapshot(self._last_timestamp)
        last_text = self._last_interface.text if self._last_interface else None
        last_action = self._last_interface.action if self._last_interface else None
        distance_to_goal = (
            self._last_interface.distance_to_goal_m if self._last_interface else None
        )
        response = self.query_handler.answer(
            query_text, state, last_text, last_action, distance_to_goal
        )
        if self.recorder is not None:
            self.recorder.record_query(
                query_text, response, self._last_timestamp or None
            )
        return response

    def export_state(self) -> dict[str, object]:
        """导出可恢复的状态（目标/路径进度 + 当前位姿），用于断点恢复。"""

        return {"decision": self.decision.to_dict(), "pose": asdict(self.fusion.pose())}

    def import_state(self, state: dict[str, object]) -> None:
        """从 `export_state()` 的结果恢复路径进度与位姿。"""

        self.decision.restore(state.get("decision") or {})
        pose_data = state.get("pose")
        if pose_data:
            self.fusion.reset_pose(
                Pose(
                    timestamp=float(pose_data.get("timestamp", 0.0)),
                    x=float(pose_data.get("x", 0.0)),
                    y=float(pose_data.get("y", 0.0)),
                    heading_deg=float(pose_data.get("heading_deg", 0.0)),
                    steps=int(pose_data.get("steps", 0)),
                    source=str(pose_data.get("source", "pdr")),
                )
            )

    @property
    def pose(self) -> Pose:
        return self.fusion.pose()
