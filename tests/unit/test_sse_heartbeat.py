# -*- coding: utf-8 -*-
"""
SSE 心跳包装器回归测试

测试场景：
  1. 长耗时业务事件期间，心跳不会取消内部生成器
"""

import asyncio
import os
import sys

import pytest


# 将项目根目录加入搜索路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend_fastapi.utils.sse_heartbeat import sse_heartbeat_wrapper


async def collect_sse_frames(generator):
    """
    收集完整 SSE 帧列表。
    参数：
        generator (AsyncGenerator): SSE 生成器
    返回：
        list[str]: 采集到的 SSE 帧列表
    """
    frames = []
    async for item in generator:
        frames.append(item)
    return frames


@pytest.mark.asyncio
async def test_sse_heartbeat_wrapper_should_keep_long_running_event_alive():
    """
    验证长耗时业务事件期间发送心跳时，不会取消内部生成器。
    参数：
        无
    返回：
        None: 通过断言验证先收到心跳，再收到业务事件，最后收到结束帧
    """

    async def delayed_event_generator():
        """
        构造一个会在心跳超时后才返回业务事件的生成器。
        参数：
            无
        返回：
            AsyncGenerator[str, None]: 延迟输出单条业务事件的生成器
        """
        await asyncio.sleep(0.2)
        yield 'data: {"event": "message", "content": "ok"}\n\n'

    frames = await collect_sse_frames(
        sse_heartbeat_wrapper(delayed_event_generator(), heartbeat_interval=0.1)
    )

    heartbeat_index = next(index for index, frame in enumerate(frames) if '"event": "heartbeat"' in frame)
    message_index = next(index for index, frame in enumerate(frames) if '"content": "ok"' in frame)
    done_index = next(index for index, frame in enumerate(frames) if 'data: [DONE]' in frame)

    assert heartbeat_index < message_index < done_index