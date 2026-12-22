"""模拟 IMU 数据生成器（组员 B；供示例与测试复用）。

把原本散落在示例和测试里的采样生成逻辑集中到一处，避免重复，也方便成员 C
在没有真实手机数据时造输入。
"""

from __future__ import annotations

from math import cos, pi
from typing import Iterator

from .models import ImuSample, MotionState
from .motion import MotionStateEstimator

GRAVITY = 9.81


def imu(
    timestamp: float,
    az: float = GRAVITY,
    gyro: float = 0.0,
    heading: float = 0.0,
    ax: float = 0.0,
    ay: float = 0.0,
) -> ImuSample:
    """构造一条 IMU 采样，默认只含重力。"""

    return ImuSample(timestamp, ax, ay, az, gyro, heading)


def walk_samples(
    start: float,
    seconds: float,
    freq: float = 1.7,
    amplitude: float = 1.5,
    dt: float = 0.02,
    heading: float = 0.0,
) -> Iterator[ImuSample]:
    """生成单峰步态采样；一个周期对应一步，用于计步/步长测试。"""

    count = int(seconds / dt)
    for index in range(count):
        timestamp = start + index * dt
        phase = 2 * pi * freq * (index * dt)
        az = GRAVITY + amplitude * (1 - cos(phase)) / 2
        yield ImuSample(timestamp, 0.0, 0.0, az, 0.0, heading)


def pulse_samples(
    start: float,
    ticks: int,
    step: float = 0.2,
    heading: float = 0.0,
    gyro: float = 0.0,
) -> Iterator[ImuSample]:
    """交替高低垂直加速度的简化步态，用于示例里的快速演示。"""

    for index in range(ticks):
        az = 11.1 if index % 2 == 0 else 9.2
        yield ImuSample(start + index * step, 0.0, 0.0, az, gyro, heading)


def feed_walk(
    estimator: MotionStateEstimator,
    start: float,
    ticks: int,
    step: float = 0.2,
    heading: float = 0.0,
    gyro: float = 0.0,
) -> tuple[MotionState, float]:
    """喂入交替的垂直加速度，返回最后一次状态和下一个时间戳。"""

    timestamp = start
    state = estimator.update(imu(timestamp, az=GRAVITY))
    for index in range(ticks):
        az = 11.1 if index % 2 == 0 else 9.2
        state = estimator.update(imu(timestamp, az=az, heading=heading, gyro=gyro))
        timestamp += step
    return state, timestamp
