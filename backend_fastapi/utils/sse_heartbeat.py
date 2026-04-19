# -*- coding: utf-8 -*-
"""
SSE 心跳包装器
为任意 AsyncGenerator[str, None] 注入周期性心跳事件与事件 ID
"""

import asyncio
import json
import logging
import time
from typing import AsyncGenerator

logger = logging.getLogger(__name__)

# 心跳间隔（秒）
HEARTBEAT_INTERVAL = 15


async def sse_heartbeat_wrapper(
    inner_generator: AsyncGenerator[str, None],
    heartbeat_interval: int = HEARTBEAT_INTERVAL,
) -> AsyncGenerator[str, None]:
    """
    为 SSE 流注入心跳和事件 ID
    参数：
        inner_generator (AsyncGenerator[str, None]): 原始 SSE 事件生成器
        heartbeat_interval (int): 心跳间隔秒数，默认 15
    返回：
        AsyncGenerator[str, None]: 包含心跳的 SSE 事件流
    """
    event_id = 0
    pending_event_task = None
    gen_iter = None

    try:
        gen_iter = inner_generator.__aiter__()
        pending_event_task = asyncio.create_task(gen_iter.__anext__())

        while True:
            done, _ = await asyncio.wait({pending_event_task}, timeout=heartbeat_interval)

            if pending_event_task in done:
                try:
                    event_data = pending_event_task.result()
                except StopAsyncIteration:
                    break

                event_id += 1
                yield f"id: {event_id}\n{event_data}"
                pending_event_task = asyncio.create_task(gen_iter.__anext__())
                continue

            event_id += 1
            heartbeat_payload = json.dumps(
                {"event": "heartbeat", "timestamp": int(time.time())},
                ensure_ascii=False,
            )
            yield f"id: {event_id}\ndata: {heartbeat_payload}\n\n"

        event_id += 1
        yield f"id: {event_id}\ndata: [DONE]\n\n"

    except Exception as exc:
        logger.exception("SSE 心跳包装器异常: %s", exc)
        error_payload = json.dumps(
            {"event": "error", "message": "SSE 连接异常中断"},
            ensure_ascii=False,
        )
        yield f"data: {error_payload}\n\n"
    finally:
        if pending_event_task is not None and not pending_event_task.done():
            pending_event_task.cancel()
            try:
                await pending_event_task
            except (asyncio.CancelledError, StopAsyncIteration):
                pass
            except Exception:
                pass

        if gen_iter is not None and hasattr(gen_iter, "aclose"):
            try:
                await gen_iter.aclose()
            except Exception:
                pass
