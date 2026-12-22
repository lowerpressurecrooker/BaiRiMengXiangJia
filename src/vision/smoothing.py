"""视觉时间平滑：减少检测置信度与方向的抖动（A ↔ B 之间的降噪层）。

检测器逐帧输出会有闪烁：同一物体忽有忽无、置信度忽高忽低。这里用短窗口
命中次数 + 指数平滑置信度，只有“稳定出现且平滑置信度达标”的目标才放行，
从源头减少误报和左右来回跳。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

from .adapter import Detection


@dataclass
class VisionSmoother:
    """按（标签 + 粗略方位）聚合多帧检测，输出平滑后的检测列表。"""

    width_px: int = 640
    window: int = 5
    min_hits: int = 2
    alpha: float = 0.35
    min_confidence: float = 0.4

    _tracks: dict[tuple[str, str], dict[str, object]] = field(
        default_factory=dict, init=False
    )
    _frame: int = field(default=0, init=False)

    def update(self, detections: Iterable[Detection]) -> tuple[Detection, ...]:
        self._frame += 1
        seen: set[tuple[str, str]] = set()
        for detection in detections:
            key = self._key(detection)
            seen.add(key)
            track = self._tracks.get(key)
            if track is None:
                track = {"conf": detection.confidence, "hits": 0}
                self._tracks[key] = track
            track["conf"] = self.alpha * detection.confidence + (
                1 - self.alpha
            ) * float(track["conf"])
            track["hits"] = int(track["hits"]) + 1
            track["frame"] = self._frame
            track["det"] = detection

        for key, track in list(self._tracks.items()):
            if self._frame - int(track["frame"]) >= self.window:
                del self._tracks[key]

        results = []
        for key in seen:
            track = self._tracks[key]
            if int(track["hits"]) >= self.min_hits and float(track["conf"]) >= self.min_confidence:
                detection: Detection = track["det"]  # type: ignore[assignment]
                results.append(
                    Detection(detection.label, float(track["conf"]), detection.bbox,
                              detection.landmark_id)
                )
        return tuple(results)

    def _key(self, detection: Detection) -> tuple[str, str]:
        left, _, right, _ = detection.bbox
        center = (left + right) / 2
        if center < self.width_px / 3:
            position = "left"
        elif center > 2 * self.width_px / 3:
            position = "right"
        else:
            position = "center"
        return detection.label.lower(), position
