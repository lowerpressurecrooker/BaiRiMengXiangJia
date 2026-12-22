"""从真实的 IMU 日志估算 MotionStateEstimator 的阈值（组员 B）。

日志来自手机端导出的 CSV，至少包含时间戳和三轴加速度；角速度、朝向和磁力计可选。
列名支持常见别名（见 COLUMN_ALIASES），大小写不敏感。

用法：

    python scripts/calibrate_imu.py path/to/imu_log.csv
    python scripts/calibrate_imu.py path/to/imu_log.csv --output thresholds.json

输出的建议值可直接覆盖 `MotionStateEstimator` 的同名字段。
"""

from __future__ import annotations

import argparse
import csv
import json
from dataclasses import dataclass
from math import sqrt
from pathlib import Path

GRAVITY = 9.81

COLUMN_ALIASES: dict[str, tuple[str, ...]] = {
    "timestamp": ("timestamp", "time", "ts", "t"),
    "acceleration_x": ("acceleration_x", "accel_x", "accelx", "ax", "a_x"),
    "acceleration_y": ("acceleration_y", "accel_y", "accely", "ay", "a_y"),
    "acceleration_z": ("acceleration_z", "accel_z", "accelz", "az", "a_z"),
    "gyro_z_deg_s": ("gyro_z_deg_s", "gyro_z", "gyroz", "gz", "gyro"),
    "heading_deg": ("heading_deg", "heading", "yaw"),
    "magnetic_x": ("magnetic_x", "mag_x", "mx"),
    "magnetic_y": ("magnetic_y", "mag_y", "my"),
    "magnetic_z": ("magnetic_z", "mag_z", "mz"),
}

REQUIRED = ("timestamp", "acceleration_x", "acceleration_y", "acceleration_z")


@dataclass
class LogStats:
    sample_count: int
    dynamic_percentiles: dict[str, float]
    gyro_percentiles: dict[str, float]
    vertical_percentiles: dict[str, float]


def percentile(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    data = sorted(values)
    if len(data) == 1:
        return data[0]
    position = (len(data) - 1) * q / 100.0
    lower = int(position)
    upper = min(lower + 1, len(data) - 1)
    fraction = position - lower
    return data[lower] * (1 - fraction) + data[upper] * fraction


def _resolve(row: dict[str, str], field: str, required: bool) -> float | None:
    for alias in COLUMN_ALIASES[field]:
        if alias in row:
            value = row[alias]
            if value not in (None, ""):
                return float(value)
    if required:
        raise ValueError(f"CSV 缺少必需列：{field}（别名 {COLUMN_ALIASES[field]}）")
    return None


def load_log(path: Path) -> LogStats:
    dynamic: list[float] = []
    gyro: list[float] = []
    vertical: list[float] = []

    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError("CSV 没有表头")
        for raw in reader:
            row = {(key or "").strip().lower(): value for key, value in raw.items()}
            ax = _resolve(row, "acceleration_x", True)
            ay = _resolve(row, "acceleration_y", True)
            az = _resolve(row, "acceleration_z", True)
            gz = _resolve(row, "gyro_z_deg_s", False) or 0.0

            magnitude = sqrt(ax ** 2 + ay ** 2 + az ** 2)
            dynamic.append(abs(magnitude - GRAVITY))
            gyro.append(abs(gz))
            vertical.append(az - GRAVITY)

    return LogStats(
        sample_count=len(dynamic),
        dynamic_percentiles={f"p{q}": percentile(dynamic, q) for q in (50, 75, 90, 95, 99)},
        gyro_percentiles={f"p{q}": percentile(gyro, q) for q in (90, 95, 99)},
        vertical_percentiles={f"p{q}": percentile([v for v in vertical if v > 0], q) for q in (50, 90, 95)},
    )


def suggest(stats: LogStats) -> dict[str, float]:
    dynamic = stats.dynamic_percentiles
    stair = stats.vertical_percentiles.get("p95", float("nan"))
    if not (stair == stair) or stair <= 0:  # NaN 或非正值
        stair = 2.2
    return {
        "walking_threshold": round(max(dynamic.get("p75", 0.8), 0.5), 2),
        "turning_threshold_deg_s": round(max(stats.gyro_percentiles.get("p95", 35.0), 30.0), 1),
        "stair_step_threshold": round(stair, 2),
        "fall_impact_threshold": 22.0,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="从 IMU 日志估算导航阈值")
    parser.add_argument("csv_path", type=Path, help="IMU 日志 CSV 路径")
    parser.add_argument("--output", type=Path, help="把建议阈值写入 JSON 文件")
    args = parser.parse_args()

    stats = load_log(args.csv_path)
    thresholds = suggest(stats)

    print(f"样本数：{stats.sample_count}")
    print(f"动态加速度分位：{_fmt(stats.dynamic_percentiles)}")
    print(f"角速度绝对值分位：{_fmt(stats.gyro_percentiles)}")
    print(f"垂直正向动态分位：{_fmt(stats.vertical_percentiles)}")
    print("建议阈值：")
    for key, value in thresholds.items():
        print(f"  {key} = {value}")

    if args.output is not None:
        args.output.write_text(
            json.dumps(thresholds, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"已写入 {args.output}")


def _fmt(values: dict[str, float]) -> str:
    return ", ".join(f"{name}={value:.2f}" for name, value in values.items())


if __name__ == "__main__":
    main()
