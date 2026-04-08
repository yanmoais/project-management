from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional
from datetime import date
from fastapi import HTTPException
from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.services.release_service import ReleaseService
from backend_fastapi.utils.space_permission_utils import calc_accessible_project_ids
from backend_fastapi.routes.QualityMgt.release_cost_schemas import (
    ReleasePlanCreate,
    ReleasePlanUpdate,
    ReleaseStatusChange,
    ReleaseRequirementAdd,
    ReleaseRequirementUpdate,
    RollbackCreate,
)

router = APIRouter(tags=["发版计划管理"])

_release_service = ReleaseService()


@router.get("/list", response_model=None)
async def get_release_list(
    project_id: Optional[int] = None,
    status: Optional[str] = None,
    release_type: Optional[str] = None,
    is_hotfix: Optional[int] = None,
    owner_id: Optional[int] = None,
    planned_date_start: Optional[str] = None,
    planned_date_end: Optional[str] = None,
    keyword: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取发版计划列表（含项目空间权限过滤、多条件筛选、分页）

    参数：
        project_id         (int)  : 指定项目ID，可选
        status             (str)  : 状态筛选，可选
        release_type       (str)  : 发版类型筛选，可选
        is_hotfix          (int)  : 是否紧急修复，可选
        planned_date_start (str)  : 计划发版开始日期，可选
        planned_date_end   (str)  : 计划发版结束日期，可选
        keyword            (str)  : 关键词（搜索名称/编号），可选
        page               (int)  : 页码，默认 1
        page_size          (int)  : 每页条数，默认 20

    返回：
        dict: { total, list }（分页发版计划数据）
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    filters = {
        'project_id': project_id,
        'status': status,
        'release_type': release_type,
        'is_hotfix': is_hotfix,
        'owner_id': owner_id,
        'planned_date_start': planned_date_start,
        'planned_date_end': planned_date_end,
        'keyword': keyword,
    }
    return await _release_service.get_release_list(
        db, accessible_project_ids, filters, page, page_size
    )


@router.get("/status-counts", response_model=None)
async def get_release_status_counts(
    project_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    一次返回各状态的版本计数，供左侧导航栏徽标展示

    参数：
        project_id (int) : 当前选中的项目ID，可选

    返回：
        dict: { all, draft, scheduled, in_progress, released, rolled_back }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    return await _release_service.get_release_status_counts(
        db, accessible_project_ids, project_id
    )


@router.post("/create", response_model=None)
async def create_release(
    body: ReleasePlanCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    创建发版计划

    参数：
        body (ReleasePlanCreate) : 发版计划创建请求体

    返回：
        dict: 新建的发版计划详情
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    # 校验当前用户是否有权在该项目下创建发版计划
    if accessible_project_ids is not None and body.project_id not in accessible_project_ids:
        
        raise HTTPException(status_code=404, detail='项目不存在')
    record = await _release_service.create_release(db, body.model_dump(), current_user)
    return record.to_dict()


@router.get("/available-requirements", response_model=None)
async def get_available_requirements(
    project_id: int,
    req_type: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取可关联到发版计划的需求（父需求/子需求）列表

    参数：
        project_id (int) : 项目ID，必填
        req_type   (str) : 需求类型：requirement/sub_requirement，可选（不传则返回全部）

    返回：
        list: 可用需求列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    # 校验当前用户是否有权访问该项目的需求数据
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        
        raise HTTPException(status_code=404, detail='项目不存在')
    return await _release_service.get_available_requirements(db, project_id, req_type)


@router.get("/project/{project_id}/stats", response_model=None)
async def get_project_version_comparison(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取项目维度多版本对比统计数据

    参数：
        project_id (int) : 项目ID
        date_start (str) : 起始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        list: 各版本对比数据列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    # 校验当前用户是否有权访问该项目的统计数据
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        
        raise HTTPException(status_code=404, detail='项目不存在')
    return await _release_service.get_project_version_comparison(
        db, project_id, date_start, date_end
    )


@router.get("/{release_id}", response_model=None)
async def get_release_detail(
    release_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取发版计划详情（含需求数、缺陷数等汇总冗余字段）

    参数：
        release_id (int) : 发版计划ID

    返回：
        dict: 发版计划详情字典
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    record = await _release_service.get_release_detail(db, release_id, accessible_project_ids)
    return {
        'code': 200,
        'msg': 'success',
        'data': record.to_dict()
    }


@router.put("/{release_id}", response_model=None)
async def update_release(
    release_id: int,
    body: ReleasePlanUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新发版计划基本信息

    参数：
        release_id (int)              : 发版计划ID
        body       (ReleasePlanUpdate) : 更新请求体（字段均可选）

    返回：
        dict: 更新后的发版计划详情
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    record = await _release_service.update_release(
        db, release_id, body.model_dump(exclude_none=True), current_user, accessible_project_ids
    )
    return {'code': 200, 'msg': 'success', 'data': record.to_dict()}


@router.delete("/{release_id}", response_model=None)
async def delete_release(
    release_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    删除发版计划（仅允许草稿/已取消状态进行逻辑删除）

    参数：
        release_id (int) : 发版计划ID

    返回：
        dict: { message: "删除成功" }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    await _release_service.delete_release(db, release_id, current_user, accessible_project_ids)
    return {'message': '删除成功'}


@router.put("/{release_id}/status", response_model=None)
async def change_release_status(
    release_id: int,
    body: ReleaseStatusChange,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    变更发版计划状态（通过状态机校验合法流转）

    参数：
        release_id (int)               : 发版计划ID
        body       (ReleaseStatusChange) : 目标状态和变更说明

    返回：
        dict: 更新后的发版计划详情
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    record = await _release_service.change_status(
        db,
        release_id,
        body.to_status,
        body.remark,
        current_user,
        body.extra_data,
        accessible_project_ids,
    )
    return {'code': 200, 'msg': 'success', 'data': record.to_dict()}


@router.get("/{release_id}/requirements", response_model=None)
async def get_release_requirements(
    release_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取发版计划关联的需求列表

    参数：
        release_id (int) : 发版计划ID

    返回：
        list: 关联需求列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    return await _release_service.get_release_requirements(db, release_id, accessible_project_ids)


@router.post("/{release_id}/requirements", response_model=None)
async def add_requirements_to_release(
    release_id: int,
    body: ReleaseRequirementAdd,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    批量关联需求到发版计划

    参数：
        release_id (int)                  : 发版计划ID
        body       (ReleaseRequirementAdd) : 需求列表（含 req_id / sub_req_id / req_type）

    返回：
        dict: { added, skipped }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    return await _release_service.add_requirements_to_release(
        db, release_id, body.requirements, current_user, accessible_project_ids
    )


@router.put("/{release_id}/requirements/{record_id}", response_model=None)
async def update_release_requirement(
    release_id: int,
    record_id: int,
    body: ReleaseRequirementUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新发版计划关联需求的纳入状态、回滚标记等信息

    参数：
        release_id (int)                     : 发版计划ID
        record_id  (int)                     : 关联记录ID（pm_release_requirement.id）
        body       (ReleaseRequirementUpdate) : 更新请求体

    返回：
        dict: 更新后的关联记录详情
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    record = await _release_service.update_release_requirement(
        db, release_id, record_id, body.model_dump(exclude_none=True), current_user, accessible_project_ids
    )
    return record.to_dict()


@router.delete("/{release_id}/requirements/{record_id}", response_model=None)
async def remove_release_requirement(
    release_id: int,
    record_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    移除发版计划关联的需求记录

    参数：
        release_id (int) : 发版计划ID
        record_id  (int) : 关联记录ID

    返回：
        dict: { message: "移除成功" }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    await _release_service.remove_release_requirement(db, release_id, record_id, current_user, accessible_project_ids)
    return {'message': '移除成功'}


@router.post("/{release_id}/rollback", response_model=None)
async def execute_rollback(
    release_id: int,
    body: RollbackCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    执行发版回滚操作（创建回滚记录，触发状态流转到 rolled_back）

    参数：
        release_id (int)          : 发版计划ID
        body       (RollbackCreate) : 回滚操作请求体

    返回：
        dict: 新建回滚记录详情
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    result = await _release_service.execute_rollback(
        db, release_id, body.model_dump(), current_user, accessible_project_ids
    )
    return {'code': 200, 'msg': 'success', 'data': result}


@router.get("/{release_id}/rollback/history", response_model=None)
async def get_rollback_history(
    release_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取发版计划的回滚历史记录

    参数：
        release_id (int) : 发版计划ID

    返回：
        list: 回滚记录列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    return await _release_service.get_rollback_history(db, release_id, accessible_project_ids)


@router.get("/{release_id}/timeline", response_model=None)
async def get_release_timeline(
    release_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取发版计划状态变更时间线（操作日志流）

    参数：
        release_id (int) : 发版计划ID

    返回：
        list: 状态变更日志列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    return await _release_service.get_release_timeline(db, release_id, accessible_project_ids)


@router.get("/{release_id}/statistics", response_model=None)
async def get_release_statistics(
    release_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取发版计划统计数据（需求完成率、缺陷密度、延期天数）

    参数：
        release_id (int) : 发版计划ID

    返回：
        dict: 发版统计指标字典
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    return await _release_service.get_release_statistics(db, release_id, accessible_project_ids)
