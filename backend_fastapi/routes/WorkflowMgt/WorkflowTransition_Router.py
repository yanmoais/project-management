# -*- coding: utf-8 -*-
"""
工作流流转路由 — 实体状态流转、分支管理、流转日志查询
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from backend_fastapi.db.session import get_db
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService
from .schemas import (
    WorkflowTransitionRequest,
    BranchStatusUpdateRequest,
)

router = APIRouter(tags=["工作流流转"])

# 服务实例
_transition_svc = WorkflowTransitionService()


# =====================================================================
# 实体工作流状态
# =====================================================================

@router.get("/state")
async def get_entity_workflow_state(
    entity_type: str = Query(..., description="实体类型"),
    entity_id: int = Query(..., description="实体ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取实体当前工作流状态（含可用操作和分支状态）
    参数：
        entity_type (str) : 实体类型
        entity_id   (int) : 实体ID
    返回：
        dict: 实体工作流状态
    """
    data = await _transition_svc.get_entity_state(db, entity_type, entity_id)
    return {"code": 200, "msg": "success", "data": data}


@router.post("/init")
async def init_entity_workflow(
    entity_type: str = Query(..., description="实体类型"),
    entity_id: int = Query(..., description="实体ID"),
    workflow_id: int = Query(..., description="工作流ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    为实体初始化工作流状态（绑定到起始节点）
    参数：
        entity_type (str) : 实体类型
        entity_id   (int) : 实体ID
        workflow_id (int) : 工作流ID
    返回：
        dict: 初始化后的状态
    """
    try:
        data = await _transition_svc.init_entity_workflow(
            db, entity_type, entity_id, workflow_id
        )
        return {"code": 200, "msg": "初始化成功", "data": data}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =====================================================================
# 手动流转
# =====================================================================

@router.post("/transition")
async def manual_transition(
    form: WorkflowTransitionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    手动状态流转
    参数：
        form (WorkflowTransitionRequest) : 流转请求
    返回：
        dict: 流转后的状态
    """
    try:
        data = await _transition_svc.manual_transition(
            db=db,
            entity_type=form.entity_type,
            entity_id=form.entity_id,
            target_node_id=form.target_node_id,
            operator_id=current_user.user_id,
            operator_name=current_user.nickname,
            remark=form.remark,
        )
        return {"code": 200, "msg": "流转成功", "data": data}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =====================================================================
# 分支状态管理
# =====================================================================

@router.post("/branch/init")
async def init_branch_states(
    entity_type: str = Query(..., description="实体类型"),
    entity_id: int = Query(..., description="实体ID"),
    branch_group_id: int = Query(..., description="分支组节点ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    初始化分支组的所有分支执行状态
    参数：
        entity_type     (str) : 实体类型
        entity_id       (int) : 实体ID
        branch_group_id (int) : 分支组节点ID
    返回：
        dict: 分支状态列表
    """
    data = await _transition_svc.init_branch_states(
        db, entity_type, entity_id, branch_group_id
    )
    return {"code": 200, "msg": "初始化成功", "data": data}


@router.post("/branch/update")
async def update_branch_status(
    form: BranchStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新分支执行状态
    参数：
        form (BranchStatusUpdateRequest) : 更新请求
    返回：
        dict: 更新后的分支状态
    """
    data = await _transition_svc.update_branch_status(
        db=db,
        entity_type=form.entity_type,
        entity_id=form.entity_id,
        branch_node_id=form.branch_node_id,
        branch_status=form.branch_status,
    )
    if not data:
        raise HTTPException(status_code=404, detail="分支状态记录不存在")
    return {"code": 200, "msg": "更新成功", "data": data}


# =====================================================================
# 流转日志
# =====================================================================

@router.get("/logs")
async def get_transition_logs(
    entity_type: str = Query(..., description="实体类型"),
    entity_id: int = Query(..., description="实体ID"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(50, ge=1, le=200, description="每页条数"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取实体的流转日志列表
    参数：
        entity_type (str) : 实体类型
        entity_id   (int) : 实体ID
        page        (int) : 页码
        page_size   (int) : 每页条数
    返回：
        dict: { total, list } 日志列表
    """
    data = await _transition_svc.get_transition_logs(
        db, entity_type, entity_id, page, page_size
    )
    return {"code": 200, "msg": "success", "data": data}
