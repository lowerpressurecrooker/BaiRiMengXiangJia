"""事件会话记录：把导航事件与用户追问存成可回放日志（组员 B）。

用于验收（记录每帧输入、导航输出和用户追问）和复现问题（加载日志后
按时间顺序重放）。日志是纯 JSON，方便交给 C 或后续分析脚本。
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from .interface import NavInterface
from .models import NavigationEvent, VisionResult
from .query import QueryResponse


@dataclass(frozen=True)
class SessionEntry:
    """一条会话记录。"""

    timestamp: float
    kind: str
    data: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {"timestamp": self.timestamp, "kind": self.kind, "data": self.data}

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "SessionEntry":
        return cls(
            timestamp=float(raw["timestamp"]),
            kind=str(raw["kind"]),
            data=dict(raw.get("data") or {}),
        )


@dataclass
class SessionRecorder:
    """按时间顺序累积会话记录，可保存为 JSON 并回放。"""

    _entries: list[SessionEntry] = field(default_factory=list, init=False)
    _started_at: float | None = field(default=None, init=False)

    def record(
        self, kind: str, timestamp: float, data: dict[str, Any] | None = None
    ) -> SessionEntry:
        if self._started_at is None:
            self._started_at = timestamp
        entry = SessionEntry(timestamp, kind, dict(data or {}))
        self._entries.append(entry)
        return entry

    def record_interface(
        self, interface: NavInterface, vision: VisionResult | None = None
    ) -> SessionEntry:
        """记录一次导航接口输出，并附带当帧视觉输入摘要。"""

        data: dict[str, Any] = {"interface": interface.to_dict()}
        if vision is not None:
            data["vision"] = vision_summary(vision)
        return self.record("interface", interface.timestamp, data)

    def record_event(self, event: NavigationEvent) -> SessionEntry:
        return self.record("event", event.timestamp, {"event": event.to_dict()})

    def record_query(
        self, query_text: str, response: QueryResponse, timestamp: float | None = None
    ) -> SessionEntry:
        return self.record(
            "query",
            self._now() if timestamp is None else timestamp,
            {"query": query_text, "response": response.to_dict()},
        )

    @property
    def entries(self) -> list[SessionEntry]:
        return list(self._entries)

    @property
    def started_at(self) -> float | None:
        return self._started_at

    def __len__(self) -> int:
        return len(self._entries)

    def clear(self) -> None:
        self._entries.clear()
        self._started_at = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "started_at": self._started_at,
            "entries": [entry.to_dict() for entry in self._entries],
        }

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent)

    def save(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "SessionRecorder":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        recorder = cls()
        recorder._started_at = raw.get("started_at")
        recorder._entries = [
            SessionEntry.from_dict(item) for item in raw.get("entries", [])
        ]
        return recorder

    def replay(self, handler: Callable[[SessionEntry], None]) -> None:
        """按记录顺序把每条记录交给 handler，用于复现或回放。"""

        for entry in self._entries:
            handler(entry)

    def _now(self) -> float:
        return self._entries[-1].timestamp if self._entries else 0.0


def vision_summary(result: VisionResult) -> dict[str, Any]:
    """把视觉结果转成可 JSON 序列化的摘要。"""

    return {
        "objects": [
            {
                "type": obj.type,
                "confidence": obj.confidence,
                "direction": obj.direction,
                "distance_m": obj.distance_m,
                "risk": obj.risk,
            }
            for obj in result.objects
        ],
        "free_space": dict(result.free_space or {}),
    }
