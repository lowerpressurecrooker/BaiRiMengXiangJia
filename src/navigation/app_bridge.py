"""App 与 A/B/C 模块之间的最小接线示例。"""

from dataclasses import dataclass

from .models import ImuSample, MotionState, NavigationEvent, VisionResult
from .motion import MotionStateEstimator
from .planner import NavigationPlanner


@dataclass
class NavigationCore:
    """A 提供视觉，手机传感器提供 IMU，C 接收输出事件。"""

    planner: NavigationPlanner
    motion_estimator: MotionStateEstimator
    _motion: MotionState | None = None

    @classmethod
    def create(cls) -> "NavigationCore":
        return cls(NavigationPlanner(), MotionStateEstimator())

    def on_sensor_sample(self, sample: ImuSample) -> None:
        """C 的手机端每收到一条传感器采样时调用。"""

        self._motion = self.motion_estimator.update(sample)

    def on_vision_result(self, result: VisionResult) -> NavigationEvent | None:
        """A 产出检测结果时调用；返回事件交给 C 的播报队列。"""

        if self._motion is None:
            return None
        return self.planner.update(result, self._motion)
