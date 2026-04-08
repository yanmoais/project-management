from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional

from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user, is_super_admin
from fastapi import HTTPException
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.services.cost_service import CostService
from backend_fastapi.utils.space_permission_utils import calc_accessible_project_ids
from backend_fastapi.routes.QualityMgt.release_cost_schemas import (
    WorklogCreate,
    WorklogUpdate,
    WorklogReview,
    MemberConfigCreate,
    MemberConfigUpdate,
    SyncAutoRequest,
)

router = APIRouter(tags=["人力投入管理"])

_cost_service = CostService()


# ──────────────────────────────────────────────────────────────
# 工时：综合统计分析接口
# ──────────────────────────────────────────────────────────────

@router.get("/overview", response_model=None)
async def get_effort_overview(
    project_id: Optional[int] = None,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取人力投入总览（多项目聚合，含汇总卡片与各类图表数据）

    参数：
        project_id (int) : 指定项目ID，不传则汇总所有有权限项目
        date_start (str) : 起始日期（YYYY-MM-DD），可选
        date_end   (str) : 截止日期（YYYY-MM-DD），可选

    返回：
        dict: 汇总卡片、项目占比、月度趋势、来源分布、工时类型分布
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if project_id is not None:
        # 指定了项目时只看该项目（仍需鉴权）
        if project_id not in accessible_project_ids:
            return {'message': '无权限查看该项目数据'}
        project_ids_filter = [project_id]
    else:
        project_ids_filter = accessible_project_ids

    return await _cost_service.get_effort_overview(db, project_ids_filter, date_start, date_end)


@router.get("/project/{project_id}/summary", response_model=None)
async def get_project_effort_summary(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取项目级人力投入详情（版本分布、成员排行、模块分布）

    参数：
        project_id (int) : 项目ID，必填
        date_start (str) : 起始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        dict: 项目维度多维度人力投入分析
    """
    return await _cost_service.get_project_effort_summary(db, project_id, date_start, date_end)


@router.get("/release/{release_id}/summary", response_model=None)
async def get_release_effort_summary(
    release_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取版本级人力投入详情（成员分布、模块占比）

    参数：
        release_id (int) : 发版计划ID，必填

    返回：
        dict: 版本维度人力投入详情
    """
    return await _cost_service.get_release_effort_summary(db, release_id)


@router.get("/requirement/{req_id}/summary", response_model=None)
async def get_requirement_effort_summary(
    req_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取需求级人力投入详情（各成员工时分布）

    参数：
        req_id (int) : 父需求ID，必填

    返回：
        dict: 需求维度人力投入详情
    """
    return await _cost_service.get_requirement_effort_summary(db, req_id)


@router.get("/member-input-rate", response_model=None)
async def get_member_input_rate(
    project_id: Optional[int] = None,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    release_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取成员投入率分析（实际工时占比 vs 计划投入率偏差分析）

    参数：
        project_id (int) : 指定项目，不传则汇总所有有权限项目
        date_start (str) : 起始日期，可选
        date_end   (str) : 截止日期，可选
        release_id (int) : 版本过滤，可选

    返回：
        list: 各成员投入率对象列表，含偏差状态（overloaded/underloaded/normal）
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if project_id is not None:
        project_ids_filter = [project_id] if project_id in accessible_project_ids else []
    else:
        project_ids_filter = accessible_project_ids

    return await _cost_service.get_member_input_rate(
        db, project_ids_filter, date_start, date_end, release_id
    )


@router.get("/duration-analysis", response_model=None)
async def get_duration_analysis(
    project_id: int,
    obj_type: str = Query(default='requirement', description='分析对象类型：requirement/defect'),
    release_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工期偏差分析（计划工期 vs 实际工期对比）

    参数：
        project_id (int) : 项目ID，必填
        obj_type   (str) : 分析对象类型：requirement/defect，默认 requirement
        release_id (int) : 版本过滤，可选

    返回：
        dict: 包含汇总统计和各对象明细列表
    """
    return await _cost_service.get_duration_analysis(db, project_id, release_id, obj_type)


@router.get("/effort-trend", response_model=None)
async def get_effort_trend(
    project_id: Optional[int] = None,
    granularity: str = Query(default='month', description='统计粒度：day/week/month'),
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工时趋势折线图数据（按天/周/月聚合）

    参数：
        project_id  (int) : 指定项目，不传则汇总所有有权限项目
        granularity (str) : 统计粒度：day/week/month，默认 month
        date_start  (str) : 起始日期，可选
        date_end    (str) : 截止日期，可选

    返回：
        list: 各时间点工时数据列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if project_id is not None:
        project_ids_filter = [project_id] if project_id in accessible_project_ids else []
    else:
        project_ids_filter = accessible_project_ids

    return await _cost_service.get_effort_trend(
        db, project_ids_filter, granularity, date_start, date_end
    )


# ──────────────────────────────────────────────────────────────
# 工时：自动推算触发
# ──────────────────────────────────────────────────────────────

@router.post("/worklog/sync-auto", response_model=None)
async def sync_auto_worklogs(
    body: SyncAutoRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    手动触发自动推算工时（系统从需求/缺陷/测试计划拉取时间数据生成工时记录）

    参数：
        body (SyncAutoRequest) : 包含 project_id 和 sync_scope（all/requirement/defect/test_plan）

    返回：
        dict: { created, skipped, errors }
    """
    result = await _cost_service.sync_auto_worklogs(
        db, body.project_id, body.sync_scope, current_user
    )
    return result


# ──────────────────────────────────────────────────────────────
# 工时：CRUD 接口（手动工时填报）
# ──────────────────────────────────────────────────────────────

@router.get("/worklog/list", response_model=None)
async def get_worklog_list(
    project_id: Optional[int] = None,
    release_id: Optional[int] = None,
    work_type: Optional[str] = None,
    source_type: Optional[str] = None,
    status: Optional[str] = None,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    user_id: Optional[int] = None,
    is_auto: Optional[int] = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工时记录列表（分页+多条件筛选，非管理员只能查看本人工时）

    参数：
        project_id  (int) : 项目ID，可选
        release_id  (int) : 版本ID，可选
        work_type   (str) : 工时类型，可选
        source_type (str) : 来源类型，可选
        status      (str) : 审核状态，可选
        date_start  (str) : 工作日起始日期，可选
        date_end    (str) : 工作日截止日期，可选
        user_id     (int) : 用户ID（管理员可指定），可选
        is_auto     (int) : 是否系统推算：0/1，可选
        page        (int) : 页码，默认 1
        page_size   (int) : 每页条数，默认 20

    返回：
        dict: { total, list }
    """
    filters = {
        'project_id': project_id,
        'release_id': release_id,
        'work_type': work_type,
        'source_type': source_type,
        'status': status,
        'date_start': date_start,
        'date_end': date_end,
        'user_id': user_id,
        'is_auto': is_auto,
    }
    admin = await is_super_admin(db, current_user)
    return await _cost_service.get_worklog_list(
        db, filters, page, page_size, current_user, is_admin=admin
    )


@router.post("/worklog/create", response_model=None)
async def create_worklog(
    body: WorklogCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    手动新增工时填报

    参数：
        body (WorklogCreate) : 工时填报请求体（含 project_id, work_date, work_hours 等）

    返回：
        dict: 新建的工时记录详情
    """
    record = await _cost_service.create_worklog(db, body.model_dump(), current_user)
    return record.to_dict()


@router.put("/worklog/{worklog_id}", response_model=None)
async def update_worklog(
    worklog_id: int,
    body: WorklogUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    修改手动工时填报（仅允许未确认的手动记录，且必须为本人）

    参数：
        worklog_id (int)          : 工时记录ID
        body       (WorklogUpdate) : 更新请求体（字段均可选）

    返回：
        dict: 更新后的工时记录详情
    """
    record = await _cost_service.update_worklog(
        db, worklog_id, body.model_dump(exclude_none=True), current_user
    )
    return record.to_dict()


@router.delete("/worklog/{worklog_id}", response_model=None)
async def delete_worklog(
    worklog_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    删除工时记录（仅允许手动填报且未确认的记录，且必须为本人）

    参数：
        worklog_id (int) : 工时记录ID

    返回：
        dict: { message: "删除成功" }
    """
    await _cost_service.delete_worklog(db, worklog_id, current_user)
    return {'message': '删除成功'}


@router.put("/worklog/{worklog_id}/review", response_model=None)
async def review_worklog(
    worklog_id: int,
    body: WorklogReview,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    确认或驳回工时记录（仅超级管理员可操作）

    参数：
        worklog_id (int)          : 工时记录ID
        body       (WorklogReview) : action（approved/rejected）及备注

    返回：
        dict: 更新后的工时记录详情
    """
    admin = await is_super_admin(db, current_user)
    if not admin:
        raise HTTPException(status_code=403, detail='仅管理员可进行工时审核操作')
    record = await _cost_service.review_worklog(
        db, worklog_id, body.action, body.remark or '', current_user
    )
    return record.to_dict()


# ──────────────────────────────────────────────────────────────
# 成员人力配置 CRUD
# ──────────────────────────────────────────────────────────────

@router.get("/member-config/list", response_model=None)
async def get_member_config_list(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取项目成员人力配置列表

    参数：
        project_id (int) : 项目ID，必填

    返回：
        list: 成员配置信息列表
    """
    return await _cost_service.get_member_config_list(db, project_id)


@router.post("/member-config/create", response_model=None)
async def create_member_config(
    body: MemberConfigCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    新增项目成员人力配置（同项目同成员不可重复）

    参数：
        body (MemberConfigCreate) : 配置请求体（含 project_id, user_id, plan_involvement 等）

    返回：
        dict: 新建的成员配置详情
    """
    record = await _cost_service.create_member_config(db, body.model_dump(), current_user)
    return record.to_dict()


@router.put("/member-config/{config_id}", response_model=None)
async def update_member_config(
    config_id: int,
    body: MemberConfigUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新成员人力配置

    参数：
        config_id (int)             : 配置记录ID
        body      (MemberConfigUpdate) : 更新请求体（字段均可选）

    返回：
        dict: 更新后的配置详情
    """
    record = await _cost_service.update_member_config(
        db, config_id, body.model_dump(exclude_none=True), current_user
    )
    return record.to_dict()


@router.delete("/member-config/{config_id}", response_model=None)
async def delete_member_config(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    删除成员人力配置（逻辑删除）

    参数：
        config_id (int) : 配置记录ID

    返回：
        dict: { message: "删除成功" }
    """
    await _cost_service.delete_member_config(db, config_id, current_user)
    return {'message': '删除成功'}


# ──────────────────────────────────────────────────────────────
# 前端视图专用接口（对应五大视图维度）
# ──────────────────────────────────────────────────────────────

@router.get("/space-overview", response_model=None)
async def get_space_overview(
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取工时总览（视图一）— 空间级汇总卡片 + 各项目工时分布（含缺陷修复占比）

    参数：
        date_start (str) : 开始日期（YYYY-MM-DD），可选
        date_end   (str) : 截止日期（YYYY-MM-DD），可选

    返回：
        dict: { summary, projects }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    return await _cost_service.get_space_overview(db, accessible_project_ids, date_start, date_end)


@router.get("/project/{project_id}/dashboard", response_model=None)
async def get_project_dashboard(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取项目级成本仪表盘（视图一下钻）— 汇总卡片 + TOP5成员 + 工时类型分布

    参数：
        project_id (int) : 项目ID，必填
        date_start (str) : 开始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        dict: { summary, top5_members, work_type_distribution }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        return {'message': '无权限查看该项目数据'}
    return await _cost_service.get_project_dashboard(db, project_id, date_start, date_end)


@router.get("/project/{project_id}/requirement-tree", response_model=None)
async def get_requirement_tree_effort(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取需求层级工时树（视图二）— 父需求→子需求→子任务，含工期偏差

    参数：
        project_id (int) : 项目ID，必填
        date_start (str) : 开始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        list: 树形结构需求列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        return []
    return await _cost_service.get_requirement_tree_effort(db, project_id, date_start, date_end)


@router.get("/project/{project_id}/release-effort", response_model=None)
async def get_release_effort_list(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取版本工时分析列表（视图三）— 计划/实际工期对比 + 工时汇总 + 完成率

    参数：
        project_id (int) : 项目ID，必填
        date_start (str) : 开始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        list: 各版本工时明细列表
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        return []
    return await _cost_service.get_release_effort_list(db, project_id, date_start, date_end)


@router.get("/project/{project_id}/member-effort", response_model=None)
async def get_member_effort_list(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取成员工时明细列表（视图四）— 含昵称、角色、主工时类型、占比

    参数：
        project_id (int) : 项目ID，必填
        date_start (str) : 开始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        list: 成员工时明细列表（按工时降序）
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        return []
    return await _cost_service.get_member_effort_list(db, project_id, date_start, date_end)


@router.get("/project/{project_id}/defect-effort", response_model=None)
async def get_defect_effort_analysis(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取缺陷工时专项分析（视图五）— 总量汇总 + 按严重程度分布

    参数：
        project_id (int) : 项目ID，必填
        date_start (str) : 开始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        dict: { summary, by_severity }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        return {'summary': {}, 'by_severity': []}
    return await _cost_service.get_defect_effort_analysis(db, project_id, date_start, date_end)


@router.get("/project/{project_id}/test-effort", response_model=None)
async def get_test_effort_analysis(
    project_id: int,
    date_start: Optional[str] = None,
    date_end: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取测试工时专项分析（视图五）— 总量汇总 + 按测试计划分布 + 用例通过率

    参数：
        project_id (int) : 项目ID，必填
        date_start (str) : 开始日期，可选
        date_end   (str) : 截止日期，可选

    返回：
        dict: { summary, by_plan }
    """
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    if accessible_project_ids is not None and project_id not in accessible_project_ids:
        return {'summary': {}, 'by_plan': []}
    return await _cost_service.get_test_effort_analysis(db, project_id, date_start, date_end)

