"""视觉适配层：把手机端检测管线输出翻译成 A/B/C 共用的 VisionResult。

这是第 2 步的接线占位接口：检测器（YOLO 类）只需产出 `Detection` 列表，本模块
负责换算「方向 + 距离 + 风险 + 可通行区域」，其余交给 navigation（成员 B）。
"""

from __future__ import annotations

from dataclasses import dataclass
from math import atan, degrees, radians, tan
from typing import Any, Iterable

from navigation.models import (
    Direction,
    LandmarkObservation,
    VisionObject,
    VisionResult,
)

KNOWN_HEIGHTS_M: dict[str, float] = {
    "person": 1.6,
    "door": 2.0,
    "glass_door": 2.0,
    "chair": 0.9,
    "table": 0.75,
    "cart": 1.0,
    "pole": 1.8,
    "wall": 2.5,
    "stairs": 0.2,
    "step": 0.2,
}

RISK_BY_LABEL: dict[str, str] = {
    "stairs": "critical",
    "step": "high",
    "glass_door": "high",
    "person": "high",
    "cart": "high",
    "pole": "normal",
}


@dataclass(frozen=True)
class Detection:
    """检测管线输出的单个目标；bbox 为像素坐标 (left, top, right, bottom)。

    landmark_id 非空时表示这是已知地标，可用于融合定位。
    """

    label: str
    confidence: float
    bbox: tuple[float, float, float, float]
    landmark_id: str | None = None

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "Detection":
        """从常见字典结构构造，字段名兼容 label/class/name 与 bbox/box。"""

        label = raw.get("label") or raw.get("class") or raw.get("name") or "unknown"
        bbox = raw.get("bbox") or raw.get("box")
        if bbox is None:
            raise ValueError("Detection 缺少 bbox/box 字段")
        left, top, right, bottom = (float(value) for value in bbox)
        landmark = raw.get("landmark_id") or raw.get("landmark")
        return cls(
            str(label),
            float(raw.get("confidence", raw.get("score", 0.0))),
            (left, top, right, bottom),
            None if landmark is None else str(landmark),
        )


@dataclass(frozen=True)
class CameraModel:
    """手机相机几何；水平视场已知，焦距可从视场推算。"""

    width_px: int
    height_px: int
    horizontal_fov_deg: float
    focal_px: float | None = None
    mount_height_m: float = 1.4
    pitch_deg: float = 0.0

    def resolved_focal_px(self) -> float:
        if self.focal_px is not None:
            return self.focal_px
        return (self.width_px / 2) / tan(radians(self.horizontal_fov_deg / 2))


@dataclass
class VisionAdapter:
    """把检测结果转成 VisionResult，供 navigation 决策使用。"""

    camera: CameraModel
    front_fraction: float = 0.18
    side_fraction: float = 0.45
    min_confidence: float = 0.4

    def to_vision_result(
        self, detections: Iterable[Detection], timestamp: float
    ) -> VisionResult:
        objects = tuple(
            self._to_object(detection)
            for detection in detections
            if detection.confidence >= self.min_confidence
        )
        free_space = self._estimate_free_space(detections)
        return VisionResult(timestamp, objects, free_space)

    def to_landmark_observations(
        self, detections: Iterable[Detection], timestamp: float
    ) -> tuple[LandmarkObservation, ...]:
        """把带 landmark_id 的检测转成地标观测，供融合定位重置坐标。"""

        observations = []
        for detection in detections:
            if detection.landmark_id is None or detection.confidence < self.min_confidence:
                continue
            label = detection.label.lower()
            observations.append(
                LandmarkObservation(
                    id=detection.landmark_id,
                    confidence=detection.confidence,
                    distance_m=self._distance(detection, label),
                    direction=self._direction(detection),
                    bearing_deg=self._bearing_deg(detection),
                    timestamp=timestamp,
                )
            )
        return tuple(observations)

    def _bearing_deg(self, detection: Detection) -> float:
        left, _, right, _ = detection.bbox
        center = (left + right) / 2
        half_width = self.camera.width_px / 2
        return (center - half_width) / half_width * (self.camera.horizontal_fov_deg / 2)

    def _to_object(self, detection: Detection) -> VisionObject:
        label = detection.label.lower()
        distance = self._distance(detection, label)
        return VisionObject(
            type=label,
            confidence=detection.confidence,
            direction=self._direction(detection),
            distance_m=distance,
            risk=self._risk(label, distance),  # type: ignore[arg-type]
        )

    def _direction(self, detection: Detection) -> Direction:
        angle_deg = self._bearing_deg(detection)
        front_limit = self.camera.horizontal_fov_deg * self.front_fraction
        side_limit = self.camera.horizontal_fov_deg * self.side_fraction
        if abs(angle_deg) <= front_limit:
            return "front"
        if angle_deg < 0:
            return "front_left" if abs(angle_deg) <= side_limit else "left"
        return "front_right" if abs(angle_deg) <= side_limit else "right"

    def _distance(self, detection: Detection, label: str) -> float | None:
        _, top, _, bottom = detection.bbox
        pixel_height = bottom - top
        focal = self.camera.resolved_focal_px()

        known_height = KNOWN_HEIGHTS_M.get(label)
        if known_height is not None and pixel_height > 0:
            return focal * known_height / pixel_height

        if pixel_height <= 0:
            return None
        center_y = self.camera.height_px / 2
        angle = self.camera.pitch_deg + degrees(atan((bottom - center_y) / focal))
        if angle <= 0:
            return None
        return self.camera.mount_height_m / tan(radians(angle))

    def _risk(self, label: str, distance: float | None) -> str:
        risk = RISK_BY_LABEL.get(label, "normal")
        if distance is not None:
            if distance <= 0.8:
                risk = "critical"
            elif distance <= 1.5 and risk == "normal":
                risk = "high"
        return risk

    def _estimate_free_space(self, detections: Iterable[Detection]) -> dict[str, bool]:
        """粗略把画面分成左/中/右三条带，地面附近被目标占据即视为不可通行。"""

        free_space = {"front": True, "left": True, "right": True}
        width = self.camera.width_px
        midline = self.camera.height_px / 2
        for detection in detections:
            if detection.confidence < self.min_confidence:
                continue
            left, _, right, bottom = detection.bbox
            if bottom < midline:
                continue
            center = (left + right) / 2
            if center < width / 3:
                free_space["left"] = False
            elif center > 2 * width / 3:
                free_space["right"] = False
            else:
                free_space["front"] = False
        return free_space
