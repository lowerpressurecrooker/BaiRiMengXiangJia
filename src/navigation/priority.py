"""导航事件的优先级比较（组员 B 与 C 的边界）。

B 负责给事件定优先级；C 用这里的比较结果决定是否打断当前播报。
"""

PRIORITY_RANK = {"low": 0, "normal": 1, "high": 2, "critical": 3}


def rank(priority: str) -> int:
    """把优先级文字转成可比较的数值，未知值按 normal 处理。"""

    return PRIORITY_RANK.get(priority, PRIORITY_RANK["normal"])


def is_urgent(priority: str) -> bool:
    """是否为需要立即播报的高等级提示。"""

    return rank(priority) >= PRIORITY_RANK["high"]


def should_interrupt(new_priority: str, playing_priority: str | None) -> bool:
    """新事件是否应打断正在播放的事件。

    紧急避障可以打断普通提示；同级或更低级不打断。
    """

    if playing_priority is None:
        return True
    return rank(new_priority) > rank(playing_priority)
