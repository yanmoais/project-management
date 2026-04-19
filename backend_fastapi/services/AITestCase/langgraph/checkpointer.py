# -*- coding: utf-8 -*-
"""
LangGraph Checkpointer 配置
负责创建 LangGraph 所需的状态持久化实例
"""

import logging
import os

from backend_fastapi.core.config import settings

logger = logging.getLogger(__name__)

_CHECKPOINTER_INSTANCE = None
_CHECKPOINTER_CONTEXT = None


async def _resolve_checkpointer_instance(candidate):
    """
    解析 Checkpointer 工厂返回值
    参数：
        candidate (object): 工厂返回对象，可能是实例或异步上下文管理器
    返回：
        object: 可直接传给 LangGraph 的 Checkpointer 实例
    """
    global _CHECKPOINTER_CONTEXT

    if hasattr(candidate, "__aenter__") and hasattr(candidate, "__aexit__"):
                _CHECKPOINTER_CONTEXT = candidate
                return await candidate.__aenter__()
    return candidate


async def get_checkpointer():
    """
    获取 Checkpointer 实例
    参数：
        无
    返回：
        object: Checkpointer 实例
    """
    global _CHECKPOINTER_INSTANCE

    if _CHECKPOINTER_INSTANCE is not None:
        return _CHECKPOINTER_INSTANCE

    checkpoint_type = getattr(settings, "LANGGRAPH_CHECKPOINT_TYPE", "sqlite").lower()

    try:
        if checkpoint_type == "sqlite":
            from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

            db_path = getattr(settings, "LANGGRAPH_CHECKPOINT_URI", "data/checkpoints.db")
            base_dir = os.path.dirname(db_path) if os.path.dirname(db_path) else "."
            os.makedirs(base_dir, exist_ok=True)
            saver = await _resolve_checkpointer_instance(AsyncSqliteSaver.from_conn_string(db_path))
            if hasattr(saver, "setup"):
                await saver.setup()
            _CHECKPOINTER_INSTANCE = saver
            return _CHECKPOINTER_INSTANCE

        if checkpoint_type == "postgres":
            from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

            conn_string = getattr(settings, "LANGGRAPH_CHECKPOINT_URI", "")
            if not conn_string:
                raise ValueError("未配置 PostgreSQL Checkpoint 连接串")
            saver = await _resolve_checkpointer_instance(AsyncPostgresSaver.from_conn_string(conn_string))
            if hasattr(saver, "setup"):
                await saver.setup()
            _CHECKPOINTER_INSTANCE = saver
            return _CHECKPOINTER_INSTANCE

    except Exception as exc:
        logger.warning("创建 LangGraph Checkpointer 失败，改用内存模式：%s", exc)

    from langgraph.checkpoint.memory import InMemorySaver

    _CHECKPOINTER_INSTANCE = InMemorySaver()
    return _CHECKPOINTER_INSTANCE
