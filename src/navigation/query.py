"""用户追问与控制命令处理（组员 B ↔ C）。

C 的语音模块把识别出的用户问题或命令转成文字后交给这里，B 用最新空间状态
回答，并返回给 C 去播报。对应架构里的 `UserQuery` → 决策模块这一条回路。
"""

from __future__ import annotations

from dataclasses import dataclass

from .models import SpatialState
from .planner import STOP

_MEMORY_S = 3.0
_WALK_SPEED_M_S = 1.2
_STOP_WORDS = ("停", "停下", "别动", "停止", "不要走")
_REPEAT_WORDS = ("再说一遍", "重复", "没听清", "再说一次")
_FRONT_WORDS = ("前面", "前方", "前边", "正前方", "什么", "还有啥")
_HOWTO_WORDS = ("怎么走", "往哪走", "往哪边走", "下一步", "接下来怎么走")
_ETA_WORDS = ("还有多远", "多远", "多久到", "多久能到", "到哪了", "到了吗")


@dataclass(frozen=True)
class QueryResponse:
    """对一次用户追问的应答。"""

    handled: bool
    text: str
    action: str | None = None
    priority: str = "normal"

    def to_dict(self) -> dict[str, object]:
        return {"handled": self.handled, "text": self.text,
                "action": self.action, "priority": self.priority}


class QueryHandler:
    """基于关键词的轻量意图匹配；起步阶段够用，后续可换成 NLU 模型。"""

    def answer(
        self,
        query_text: str,
        state: SpatialState | None,
        last_text: str | None = None,
        last_action: str | None = None,
        distance_to_goal_m: float | None = None,
    ) -> QueryResponse:
        query = query_text.strip()

        if any(word in query for word in _STOP_WORDS):
            return QueryResponse(True, "已暂停，请注意安全。", STOP, "high")

        if any(word in query for word in _REPEAT_WORDS):
            if last_text:
                return QueryResponse(True, last_text, last_action)
            return QueryResponse(True, "目前没有需要重复的提示。")

        if any(word in query for word in _ETA_WORDS):
            return QueryResponse(True, _eta_text(distance_to_goal_m))

        if any(word in query for word in _HOWTO_WORDS):
            if last_action:
                return QueryResponse(True, f"请{last_action}。", last_action)
            if state is None:
                return QueryResponse(True, "我还没看清周围环境，请稍等。")
            return QueryResponse(True, _front_text(state))

        if state is None:
            return QueryResponse(True, "我还没看清周围环境，请稍等。")

        if "左" in query:
            return QueryResponse(True, _side_text("左", state.left_passable))
        if "右" in query:
            return QueryResponse(True, _side_text("右", state.right_passable))
        if any(word in query for word in _FRONT_WORDS):
            return QueryResponse(True, _front_text(state))

        return QueryResponse(False, "")


def _eta_text(distance_to_goal_m: float | None) -> str:
    if distance_to_goal_m is None:
        return "还没有设定目的地。"
    if distance_to_goal_m <= 1.0:
        return "你已经到达目的地附近。"
    seconds = distance_to_goal_m / _WALK_SPEED_M_S
    return f"距目标约 {distance_to_goal_m:.1f} 米，大约需要 {seconds:.0f} 秒。"


def _side_text(side: str, passable: bool | None) -> str:
    if passable is True:
        return f"{side}侧可以通行。"
    if passable is False:
        return f"{side}侧有障碍，请小心。"
    return f"{side}侧暂时看不清，请谨慎。"


def _front_text(state: SpatialState) -> str:
    parts: list[str] = []
    obstacle = state.recent_obstacle
    if (
        obstacle is not None
        and state.recent_obstacle_age_s is not None
        and state.recent_obstacle_age_s <= _MEMORY_S
    ):
        if obstacle.distance_m is not None:
            parts.append(f"前方约 {obstacle.distance_m:.1f} 米有{obstacle.type}")
        else:
            parts.append(f"前方有{obstacle.type}")
    elif state.zone == "stairs":
        parts.append("前方有台阶或楼梯")
    elif state.zone == "door":
        parts.append("前方有门")
    elif state.zone == "junction":
        parts.append("前方是路口")

    if not parts:
        if state.front_passable is False:
            return "前方有障碍，请小心。"
        return "前方暂时没有明显障碍。"

    text = "，".join(parts)
    if state.obstacle_approaching:
        text += "，正在靠近"
    return text + "。"
