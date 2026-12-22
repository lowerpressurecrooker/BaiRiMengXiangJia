"""模拟手机 App 启动流程：加载配置 → 构造入口 → 断点恢复（组员 B）。

演示三件事：
1. 从 JSON 加载 `NavigationConfig` 并套用到 `NavigationCore`；
2. 启用上下台阶/连续障碍分段状态机；
3. 保存并恢复路径进度与位姿（模拟 App 重启）。
"""

from math import cos, pi

from navigation import (
    ImuSample,
    NavigationConfig,
    NavigationCore,
    NavigationSegmenter,
    SessionRecorder,
    VisionResult,
)

GRAVITY = 9.81


def walk(start: float, seconds: float, dt: float = 0.02, heading: float = 0.0):
    count = int(seconds / dt)
    for index in range(count):
        timestamp = start + index * dt
        phase = 2 * pi * 1.7 * (index * dt)
        az = GRAVITY + 1.5 * (1 - cos(phase)) / 2
        yield ImuSample(timestamp, 0.0, 0.0, az, 0.0, heading)


def main() -> None:
    # 1. App 启动：加载一份配置（这里用默认值并写出一份示例配置）。
    config = NavigationConfig()
    config.save("app_config.json")
    print("已写出 app_config.json")

    recorder = SessionRecorder()
    core = NavigationCore.create(recorder)
    config.apply_core(core)
    core.decision.planner.segmenter = NavigationSegmenter()

    # 2. 设定一条多目标路径，走一小段。
    core.set_path([(0.0, 10.0), (0.0, 20.0)])
    timestamp = 1.0
    for sample in walk(1.0, 6.0):
        core.on_sensor_sample(sample)
        timestamp = sample.timestamp
    interface = core.on_vision_result(VisionResult(timestamp, objects=()))
    print(
        f"路径进度：{interface.waypoint_index + 1}/{interface.waypoints_total}，"
        f"动作：{interface.action}"
    )

    # 3. 模拟 App 重启：导出状态，换一个新入口恢复。
    state = core.export_state()
    restarted = NavigationCore.create()
    restarted.import_state(state)
    print(f"重启后目标点：{restarted.decision.goal}，位姿 x={restarted.pose.x:.1f}")

    recorder.save("app_session.json")
    print("已写出 app_session.json")


if __name__ == "__main__":
    main()
