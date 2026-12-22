"""用模拟数据跑通 IMU → 导航决策 → 播报事件。"""

from navigation import ImuSample, NavigationCore, VisionObject, VisionResult


def main() -> None:
    core = NavigationCore.create()
    for tick in range(1, 5):
        core.on_sensor_sample(
            ImuSample(
                timestamp=float(tick),
                acceleration_x=0.0,
                acceleration_y=0.0,
                acceleration_z=11.1,
                gyro_z_deg_s=0.0,
                heading_deg=0.0,
            )
        )

    vision = VisionResult(
        timestamp=4.0,
        objects=(VisionObject("box", 0.92, "front", 1.5, "high"),),
        free_space={"left": True, "front": False, "right": False},
    )
    event = core.on_vision_result(vision)
    print(event.to_dict() if event else "当前无需提醒")


if __name__ == "__main__":
    main()
