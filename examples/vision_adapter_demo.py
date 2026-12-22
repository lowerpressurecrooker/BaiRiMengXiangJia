"""用模拟检测结果跑通 视觉适配层 → 导航决策。"""

from navigation import ImuSample, NavigationCore
from vision import CameraModel, Detection, VisionAdapter


def main() -> None:
    core = NavigationCore.create()
    adapter = VisionAdapter(
        CameraModel(width_px=640, height_px=480, horizontal_fov_deg=60)
    )

    timestamp = 1.0
    for index in range(8):
        az = 11.1 if index % 2 == 0 else 9.2
        core.on_sensor_sample(ImuSample(timestamp, 0.0, 0.0, az, 0.0, 0.0))
        timestamp += 0.2

    detections = [Detection("person", 0.92, (280.0, 150.0, 360.0, 470.0))]
    vision = adapter.to_vision_result(detections, timestamp)
    print("VisionResult objects:", vision.objects)
    print("VisionResult free_space:", vision.free_space)

    event = core.on_vision_result(vision)
    print("NavigationEvent:", event.to_dict() if event else None)


if __name__ == "__main__":
    main()
