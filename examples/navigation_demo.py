"""用模拟数据跑通 IMU → 导航决策 → 播报事件。"""

from navigation import ImuSample, NavigationCore, VisionObject, VisionResult


def sample(timestamp: float, vertical: float, gyro: float = 0.0, heading: float = 0.0) -> ImuSample:
    return ImuSample(
        timestamp=timestamp,
        acceleration_x=0.0,
        acceleration_y=0.0,
        acceleration_z=vertical,
        gyro_z_deg_s=gyro,
        heading_deg=heading,
    )


def feed_walking(
    core: NavigationCore, start: float, ticks: int,
    heading: float = 0.0, gyro: float = 0.0, step: float = 0.2,
) -> float:
    """喂入交替的垂直加速度，模拟正常行走步态。"""

    timestamp = start
    for index in range(ticks):
        vertical = 11.1 if index % 2 == 0 else 9.2
        core.on_sensor_sample(sample(timestamp, vertical, gyro, heading))
        timestamp += step
    return timestamp


def show(label: str, event) -> None:
    text = event.text if event else ""
    print(f"[{label}] {text or '（无提示）'}")


def main() -> None:
    core = NavigationCore.create()

    timestamp = feed_walking(core, 1.0, 6)

    timestamp += 0.2
    event = core.on_vision_result(
        VisionResult(
            timestamp=timestamp,
            objects=(VisionObject("box", 0.92, "front", 1.5, "high"),),
            free_space={"front": False, "left": True, "right": False},
        )
    )
    show("障碍物(左侧可通行)", event)

    timestamp = feed_walking(core, timestamp, 3)
    event = core.on_vision_result(
        VisionResult(
            timestamp=timestamp,
            objects=(VisionObject("stairs", 0.9, "front", 2.0, "critical"),),
            free_space={"front": True},
        )
    )
    show("台阶", event)

    timestamp = feed_walking(core, timestamp, 13)
    event = core.on_vision_result(
        VisionResult(timestamp=timestamp, objects=(), free_space={"front": True})
    )
    show("视觉漏检(维持提示)", event)

    timestamp = feed_walking(core, timestamp, 2, heading=30.0, gyro=60.0)
    event = core.on_vision_result(
        VisionResult(
            timestamp=timestamp,
            objects=(VisionObject("box", 0.95, "front", 1.0, "high"),),
            free_space={"front": False, "left": True, "right": True},
        )
    )
    show("转身时过滤", event)

    timestamp = feed_walking(core, timestamp, 18, heading=30.0)
    event = core.on_vision_result(
        VisionResult(
            timestamp=timestamp,
            objects=(),
            free_space={"front": False, "left": True, "right": True},
        )
    )
    show("路口", event)


if __name__ == "__main__":
    main()
