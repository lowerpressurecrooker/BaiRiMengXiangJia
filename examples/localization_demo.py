"""用模拟数据跑通 PDR → 地标重置 → 决策引擎 → NavInterface。"""

from math import cos, pi

from navigation import (
    DecisionEngine,
    ImuSample,
    Landmark,
    LandmarkObservation,
    MotionState,
    SensorFusion,
    VisionObject,
    VisionResult,
)

GRAVITY = 9.81


def walk(fusion: SensorFusion, start: float, seconds: float, heading: float = 0.0) -> float:
    """喂入单峰步态，推进 PDR 位置，返回结束时间戳。"""

    freq, amplitude, dt = 1.7, 1.5, 0.02
    count = int(seconds / dt)
    for index in range(count):
        phase = 2 * pi * freq * (index * dt)
        az = GRAVITY + amplitude * (1 - cos(phase)) / 2
        fusion.on_imu(ImuSample(start + index * dt, 0.0, 0.0, az, 0.0, heading))
    return start + count * dt


def main() -> None:
    fusion = SensorFusion()
    fusion.add_landmark(Landmark("door_a", 5.0, 0.0))

    timestamp = walk(fusion, 1.0, 12.0)
    print("PDR pose:", fusion.pose())

    reset = fusion.on_landmarks(
        (LandmarkObservation("door_a", 0.9, 5.0, "front", 0.0, timestamp),)
    )
    print("After landmark reset:", reset)

    engine = DecisionEngine()
    engine.set_path([(5.0, 8.0), (12.0, 8.0)])
    motion = MotionState(timestamp, "walking")
    print("Navigating:", engine.update(VisionResult(timestamp, objects=()), motion, fusion.pose()).to_dict())

    vision = VisionResult(
        timestamp,
        objects=(VisionObject("person", 0.9, "front", 1.2, "high"),),
        free_space={"front": False, "left": True, "right": False},
    )
    print("Avoiding:", engine.update(vision, motion, fusion.pose()).to_dict())


if __name__ == "__main__":
    main()
