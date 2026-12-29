"""历史消息结构修复。

正常情况下，Agent 的 checkpoint 里每条带 tool_calls 的 AIMessage 后面
都应该紧跟一条对应的 ToolMessage。但 Agent 运行时存在多种"半截提交"的
可能，例如：

1. SSE 消费方提前退出（前端关页面、刷新、点停止、网络抖动），
   生成器关闭导致 astream_events 中断，model 节点已提交、tools 节点未提交；
2. 工具执行过程中被取消或抛出未捕获异常；
3. 上游模型返回致命错误（400/429 等）。

这些情况都会在 checkpoint 中留下"有 tool_calls、没有 tool 结果"的
AIMessage。OpenAI 兼容接口（包括 DeepSeek）要求每个 tool_call 都必须
有对应的 tool 消息，否则整个请求返回 400，且该会话会永久不可用。

这里在每次调用模型前对历史做一次结构修复：给缺失结果的 tool_call
补一条 error 状态的 ToolMessage，使对话始终满足接口要求。
"""

from langchain_core.messages import AIMessage, AnyMessage, ToolMessage

ORPHAN_TOOL_MESSAGE = (
    "该工具调用的结果丢失（可能是上一次对话被中断），"
    "没有可用的返回数据。如需继续，请重新调用该工具。"
)


def repair_tool_calls(messages: list[AnyMessage]) -> list[AnyMessage]:
    """补齐未被应答的 tool_calls，返回结构合法的消息列表。

    不修改入参，也不改变已有消息的顺序：缺失的 ToolMessage 紧跟在
    它所属的 AIMessage 之后插入。
    """

    answered = {
        message.tool_call_id
        for message in messages
        if isinstance(message, ToolMessage)
    }

    repaired: list[AnyMessage] = []

    for index, message in enumerate(messages):
        repaired.append(message)

        if not isinstance(message, AIMessage):
            continue

        call_ids = {
            call["id"]
            for call in (message.tool_calls or [])
            if call.get("id")
        }
        if not call_ids:
            continue

        # 紧随其后的 ToolMessage 属于本条 AIMessage 的应答，
        # 缺失结果需要和它们放在一起，因此插在它们之后。
        position = len(repaired)
        for following in messages[index + 1:]:
            if not isinstance(following, ToolMessage):
                break
            position += 1

        missing = [
            ToolMessage(
                content=ORPHAN_TOOL_MESSAGE,
                tool_call_id=call["id"],
                name=call.get("name"),
                status="error",
            )
            for call in (message.tool_calls or [])
            if call.get("id") and call["id"] not in answered
        ]
        answered.update(call_ids)

        if missing:
            repaired[position:position] = missing

    return repaired


def has_orphan_tool_calls(messages: list[AnyMessage]) -> bool:
    """判断历史中是否存在未被应答的 tool_calls。"""

    pending = {
        call["id"]
        for message in messages
        if isinstance(message, AIMessage)
        for call in (message.tool_calls or [])
        if call.get("id")
    }
    answered = {
        message.tool_call_id
        for message in messages
        if isinstance(message, ToolMessage)
    }
    return bool(pending - answered)
