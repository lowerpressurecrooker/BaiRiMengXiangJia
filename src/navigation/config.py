"""可校准的统一配置（组员 B）。

把散落在各组件里的阈值集中到一处，支持 JSON 读写，并可套用到
`MotionStateEstimator`、`SpatialTracker`、`NavigationPlanner` 和 `AnnouncementGate`。

`from_calibration()` 可以直接读取 `scripts/calibrate_imu.py` 输出的阈值 JSON
（其中的 motion 字段与 `MotionConfig` 同名）。
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, TypeVar

from .announce import AnnouncementGate
from .motion import MotionStateEstimator
from .planner import NavigationPlanner
from .spatial import SpatialTracker

T = TypeVar("T")


@dataclass
class MotionConfig:
    window_size: int = 8
    walking_threshold: float = 0.8
    turning_threshold_deg_s: float = 35.0
    stair_step_threshold: float = 2.2
    stair_min_steps: int = 3
    fall_impact_threshold: float = 22.0
    freefall_threshold: float = 3.5
    stopped_seconds: float = 0.6
    fall_hold_seconds: float = 3.0


@dataclass
class SpatialConfig:
    memory_seconds: float = 3.0
    turn_min_deg: float = 18.0
    approach_drop_m: float = 0.3
    approach_window_s: float = 1.5


@dataclass
class PlannerConfig:
    repeat_seconds: float = 3.0
    reminder_seconds: float = 2.5
    confidence_threshold: float = 0.45
    stationary_confidence_threshold: float = 0.6
    close_distance_m: float = 0.9
    ttc_critical_s: float = 1.0
    ttc_high_s: float = 2.0


@dataclass
class AnnounceConfig:
    switch_guard_s: float = 1.5
    closer_margin_m: float = 0.4


@dataclass
class FusionConfig:
    min_confidence: float = 0.5
    max_jump_m: float | None = None


@dataclass
class NavigationConfig:
    """各组件的阈值集合，可保存为 JSON 或从 JSON/校准结果加载。"""

    motion: MotionConfig = field(default_factory=MotionConfig)
    spatial: SpatialConfig = field(default_factory=SpatialConfig)
    planner: PlannerConfig = field(default_factory=PlannerConfig)
    announce: AnnounceConfig = field(default_factory=AnnounceConfig)
    fusion: FusionConfig = field(default_factory=FusionConfig)

    def to_dict(self) -> dict[str, Any]:
        return {
            "motion": asdict(self.motion),
            "spatial": asdict(self.spatial),
            "planner": asdict(self.planner),
            "announce": asdict(self.announce),
            "fusion": asdict(self.fusion),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "NavigationConfig":
        return cls(
            motion=_build(MotionConfig, raw.get("motion")),
            spatial=_build(SpatialConfig, raw.get("spatial")),
            planner=_build(PlannerConfig, raw.get("planner")),
            announce=_build(AnnounceConfig, raw.get("announce")),
            fusion=_build(FusionConfig, raw.get("fusion")),
        )

    @classmethod
    def load(cls, path: str | Path) -> "NavigationConfig":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def from_calibration(cls, path: str | Path) -> "NavigationConfig":
        """读取 calibrate_imu.py 输出的阈值 JSON，合并进默认 motion 配置。"""

        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(motion=_build(MotionConfig, raw))

    def save(self, path: str | Path) -> None:
        Path(path).write_text(
            json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def create_estimator(self) -> MotionStateEstimator:
        return _assign(MotionStateEstimator(), asdict(self.motion))

    def create_tracker(self) -> SpatialTracker:
        return _assign(SpatialTracker(), asdict(self.spatial))

    def create_gate(self) -> AnnouncementGate:
        return _assign(AnnouncementGate(), asdict(self.announce))

    def create_planner(self) -> NavigationPlanner:
        planner = NavigationPlanner()
        _assign(planner, asdict(self.planner))
        _assign(planner.tracker, asdict(self.spatial))
        _assign(planner.gate, asdict(self.announce))
        return planner

    def apply_core(self, core: Any) -> None:
        """把配置套用到 `NavigationCore`；IMU 估计器会换成新实例。"""

        core.motion_estimator = self.create_estimator()
        _assign(core.fusion, asdict(self.fusion))
        _assign(core.decision.planner, asdict(self.planner))
        _assign(core.decision.planner.tracker, asdict(self.spatial))
        _assign(core.decision.planner.gate, asdict(self.announce))


def _build(dataclass_type: type[T], raw: dict[str, Any] | None) -> T:
    """只保留 dataclass 已知字段，未知键忽略，便于兼容旧日志。"""

    known = {field.name for field in fields(dataclass_type)}  # type: ignore[arg-type]
    values = {key: value for key, value in (raw or {}).items() if key in known}
    return dataclass_type(**values)  # type: ignore[call-arg]


def _assign(instance: T, values: dict[str, Any]) -> T:
    for key, value in values.items():
        if hasattr(instance, key):
            setattr(instance, key, value)
    return instance
