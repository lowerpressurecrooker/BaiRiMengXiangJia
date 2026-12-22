"""测试共用的小工具。"""

from __future__ import annotations

from navigation import ImuSample, MotionState, MotionStateEstimator

GRAVITY = 9.81


def imu(
    timestamp: float,
    az: float = GRAVITY,
    gyro: float = 0.0,
    heading: float = 0.0,
    ax: float = 0.0,
    ay: float = 0.0,
) -> ImuSample:
    return ImuSample(timestamp, ax, ay, az, gyro, heading)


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
