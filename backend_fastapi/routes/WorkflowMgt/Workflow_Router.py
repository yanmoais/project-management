# -*- coding: utf-8 -*-
"""
工作流管理路由 — 工作流定义、模板、完整数据的 CRUD 操作
"""

from fastapi import APIRouter, Depends, HTTPException, Query, Body
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from backend_fastapi.db.session import get_db
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.services.workflow_engine_service import WorkflowEngineService
from backend_fastapi.services.workflow_role_service import WorkflowRoleService
from .schemas import (
    WorkflowDefinitionCreate, WorkflowDefinitionUpdate,
    WorkflowFullSaveRequest, WorkflowFromTemplateRequest,
    RoleAssignmentCreate, RoleAssignmentBatchCreate,
)

router = APIRouter(tags=["工作流管理"])

# 服务实例
_engine_svc = WorkflowEngineService()
_role_svc = WorkflowRoleService()


# =====================================================================
# 工作流定义 CRUD
# =====================================================================

@router.get("/list")
async def get_workflow_list(
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
    scope_type: Optional[str] = Query(None, description="作用域类型：system/space/project"),
    space_id: Optional[int] = Query(None, description="项目空间ID"),
    project_id: Optional[int] = Query(None, description="项目ID"),
    entity_type: Optional[str] = Query(None, description="实体类型"),
    is_active: Optional[int] = Query(None, description="是否启用"),
    keyword: Optional[str] = Query(None, description="关键字搜索"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工作流定义列表（分页+条件筛选）
    参数：
        page       (int)      : 页码
        page_size  (int)      : 每页条数
        scope_type (str|None) : 作用域类型筛选
        space_id   (int|None) : 项目空间ID筛选
        project_id (int|None) : 项目ID筛选
        entity_type(str|None) : 实体类型筛选
        is_active  (int|None) : 是否启用筛选
        keyword    (str|None) : 关键字搜索
    返回：
        dict: { code, msg, data: { total, list } }
    """
    filters = {
        'scope_type': scope_type,
        'space_id': space_id,
        'project_id': project_id,
        'entity_type': entity_type,
        'is_active': is_active,
        'keyword': keyword,
    }
    data = await _engine_svc.get_workflow_list(db, filters, page, page_size)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/detail/{workflow_id}")
async def get_workflow_detail(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工作流定义详情
    参数：
        workflow_id (int) : 工作流ID
    返回：
        dict: 工作流定义详情
    """
    wf = await _engine_svc.get_workflow_by_id(db, workflow_id)
    if not wf:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return {"code": 200, "msg": "success", "data": wf}


@router.post("/create")
async def create_workflow(
    form: WorkflowDefinitionCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    创建工作流定义
    参数：
        form (WorkflowDefinitionCreate) : 创建参数
    返回：
        dict: 新创建的工作流定义
    """
    data = form.model_dump()
    result = await _engine_svc.create_workflow(db, data, current_user.nickname)
    return {"code": 200, "msg": "创建成功", "data": result}


@router.put("/update")
async def update_workflow(
    form: WorkflowDefinitionUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新工作流定义
    参数：
        form (WorkflowDefinitionUpdate) : 更新参数
    返回：
        dict: 更新后的工作流定义
    """
    data = form.model_dump(exclude_none=True)
    result = await _engine_svc.update_workflow(db, data, current_user.nickname)
    if not result:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return {"code": 200, "msg": "更新成功", "data": result}


@router.delete("/delete/{workflow_id}")
async def delete_workflow(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    删除工作流（逻辑删除）
    参数：
        workflow_id (int) : 工作流ID
    返回：
        dict: 操作结果
    """
    ok = await _engine_svc.delete_workflow(db, workflow_id, current_user.nickname)
    if not ok:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return {"code": 200, "msg": "删除成功"}


# =====================================================================
# 工作流完整数据（编辑器保存/加载）
# =====================================================================

@router.get("/full/{workflow_id}")
async def get_workflow_full_data(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工作流完整数据（节点+连线+角色+触发条件）
    参数：
        workflow_id (int) : 工作流ID
    返回：
        dict: 完整工作流数据
    """
    data = await _engine_svc.get_workflow_full_data(db, workflow_id)
    if not data:
        raise HTTPException(status_code=404, detail="工作流不存在")
    return {"code": 200, "msg": "success", "data": data}


@router.post("/full/save")
async def save_workflow_full_data(
    form: WorkflowFullSaveRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    保存工作流完整数据（全量覆盖）
    参数：
        form (WorkflowFullSaveRequest) : 完整数据
    返回：
        dict: 保存后的完整工作流数据
    """
    import logging as _logging
    _logger = _logging.getLogger(__name__)
    data = form.model_dump()
    try:
        result = await _engine_svc.save_workflow_full_data(db, data, current_user.nickname)
        return {"code": 200, "msg": "保存成功", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        _logger.exception("[工作流] 保存完整数据失败")
        raise HTTPException(status_code=500, detail=f"保存失败: {str(e)}")


# =====================================================================
# 从模板创建
# =====================================================================

@router.post("/from-template")
async def create_from_template(
    form: WorkflowFromTemplateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    从预设模板创建工作流
    参数：
        form (WorkflowFromTemplateRequest) : 模板创建参数
    返回：
        dict: 创建后的完整工作流数据
    """
    data = form.model_dump()
    try:
        result = await _engine_svc.create_from_template(db, data, current_user.nickname)
        return {"code": 200, "msg": "创建成功", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# =====================================================================
# 模板管理
# =====================================================================

@router.get("/templates")
async def get_template_list(
    entity_type: Optional[str] = Query(None, description="实体类型筛选"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工作流模板列表
    参数：
        entity_type (str|None) : 实体类型筛选
    返回：
        dict: 模板列表
    """
    data = await _engine_svc.get_template_list(db, entity_type)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/templates/{template_id}")
async def get_template_detail(
    template_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取模板详情
    参数：
        template_id (int) : 模板ID
    返回：
        dict: 模板详情
    """
    data = await _engine_svc.get_template_by_id(db, template_id)
    if not data:
        raise HTTPException(status_code=404, detail="模板不存在")
    return {"code": 200, "msg": "success", "data": data}


# =====================================================================
# 级联查找可用工作流
# =====================================================================

@router.get("/resolve")
async def resolve_workflow(
    entity_type: str = Query(..., description="实体类型"),
    project_id: Optional[int] = Query(None, description="项目ID"),
    space_id: Optional[int] = Query(None, description="项目空间ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    按 project → space → system 级联查找可用的工作流
    参数：
        entity_type (str)      : 实体类型
        project_id  (int|None) : 项目ID
        space_id    (int|None) : 项目空间ID
    返回：
        dict: 找到的工作流定义
    """
    data = await _engine_svc.resolve_workflow_for_entity(
        db, entity_type, project_id, space_id
    )
    return {"code": 200, "msg": "success", "data": data}


# =====================================================================
# 动态角色
# =====================================================================

@router.get("/dynamic-role-fields")
async def get_dynamic_role_fields(
    space_id: Optional[int] = Query(None, description="项目空间ID，不传则获取全部"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取所有动态角色字段定义（跨工作流去重合并）
    用于前端"设置显示字段"功能动态加载可选字段
    参数：
        space_id (int | None) : 项目空间ID
    返回：
        dict: 去重后的动态角色字段列表
    """
    data = await _role_svc.get_all_dynamic_role_fields(db, space_id)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/roles/{workflow_id}")
async def get_workflow_roles(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工作流的动态角色列表
    参数：
        workflow_id (int) : 工作流ID
    返回：
        dict: 角色列表
    """
    data = await _role_svc.get_roles_by_workflow(db, workflow_id)
    return {"code": 200, "msg": "success", "data": data}


@router.get("/role-assignments")
async def get_entity_role_assignments(
    entity_type: str = Query(..., description="实体类型"),
    entity_id: int = Query(..., description="实体ID"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取实体的角色人员分配列表
    参数：
        entity_type (str) : 实体类型
        entity_id   (int) : 实体ID
    返回：
        dict: 角色分配列表
    """
    data = await _role_svc.get_entity_role_assignments(db, entity_type, entity_id)
    return {"code": 200, "msg": "success", "data": data}


@router.post("/role-assignments/assign")
async def assign_role(
    form: RoleAssignmentCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    为实体分配角色人员
    参数：
        form (RoleAssignmentCreate) : 分配参数
    返回：
        dict: 分配记录
    """
    data = form.model_dump()
    result = await _role_svc.assign_role(
        db=db,
        entity_type=data['entity_type'],
        entity_id=data['entity_id'],
        role_id=data['role_id'],
        role_key=data['role_key'],
        user_id=data.get('user_id'),
        user_name=data.get('user_name'),
        assigned_by=current_user.nickname,
    )
    return {"code": 200, "msg": "分配成功", "data": result}


@router.post("/role-assignments/batch")
async def batch_assign_roles(
    form: RoleAssignmentBatchCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    批量分配角色人员
    参数：
        form (RoleAssignmentBatchCreate) : 批量分配参数
    返回：
        dict: 分配记录列表
    """
    data = form.model_dump()
    results = await _role_svc.batch_assign_roles(
        db=db,
        entity_type=data['entity_type'],
        entity_id=data['entity_id'],
        assignments=data['assignments'],
        assigned_by=current_user.nickname,
    )
    return {"code": 200, "msg": "批量分配成功", "data": results}


@router.delete("/role-assignments/{assignment_id}")
async def remove_role_assignment(
    assignment_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    删除角色分配记录
    参数：
        assignment_id (int) : 分配记录ID
    返回：
        dict: 操作结果
    """
    ok = await _role_svc.remove_role_assignment(db, assignment_id)
    if not ok:
        raise HTTPException(status_code=404, detail="分配记录不存在")
    return {"code": 200, "msg": "删除成功"}


@router.put("/role-assignments/update-users")
async def update_role_users(
    form: dict = Body(...),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新指定角色下的全部人员（整体替换）
    参数：
        form (dict) : {entity_type, entity_id, role_key, user_ids: [...], user_names: {id: name}}
    返回：
        dict: 新的角色分配记录列表
    """
    results = await _role_svc.update_role_users(
        db=db,
        entity_type=form['entity_type'],
        entity_id=form['entity_id'],
        role_key=form['role_key'],
        user_ids=form.get('user_ids', []),
        user_names=form.get('user_names', {}),
        assigned_by=current_user.nickname or current_user.username,
    )
    return {"code": 200, "msg": "更新成功", "data": results}
