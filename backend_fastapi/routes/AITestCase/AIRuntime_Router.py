# -*- coding: utf-8 -*-
"""
AI 测试用例生成 — 运行时路由
提供上下文快照等 LangGraph 运行时辅助接口
"""

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from backend_fastapi.core.deps import get_current_user
from backend_fastapi.db.session import get_db
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.services.AITestCase.context_snapshot_service import ContextSnapshotService

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AI测试用例运行时"])


@router.get("/context/snapshot/{session_id}")
async def get_context_snapshot(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取指定会话的最新上下文快照
    参数：
        session_id (int): 会话ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 上下文快照信息
    """
    try:
        service = ContextSnapshotService()
        snapshot = await service.get_latest_snapshot_with_validation(db=db, session_id=session_id)
        return {"code": 200, "msg": "查询成功", "data": snapshot}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("获取上下文快照失败: %s", exc)
        raise HTTPException(status_code=500, detail="获取上下文快照失败")