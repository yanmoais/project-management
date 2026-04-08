from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_, desc, func, and_
from typing import Optional
import io
import csv
from backend_fastapi.db.session import get_db
from backend_fastapi.models.pm_models import (
    PMProject, PMRequirement, PMSubRequirement,
    PMProjectSpaceMember, PMProjectSpaceDept
)
from backend_fastapi.models.sys_models import SysUser, SysUserDept
from backend_fastapi.core.deps import get_current_user, is_super_admin
from backend_fastapi.services.project_dashboard_service import ProjectDashboardService
from backend_fastapi.services.automation_service import AutomationService
from backend_fastapi.core.utils import fix_last_comment_time, serialize_ids_field, sync_ids_to_single, parse_ids_field
from .schemas import ProjectCreate, ProjectUpdate, ProjectResponse, ProjectListResponse
from datetime import datetime

router = APIRouter(tags=["项目管理"])


# =====================================================================
# 辅助函数：获取用户数据权限范围（可访问的项目ID条件子查询）
# =====================================================================

async def get_user_accessible_dept_ids(db: AsyncSession, current_user: SysUser) -> list:
    """
    获取当前用户所属的所有部门ID列表
    逻辑：主部门（sys_user.dept_id）+ 多部门关联表（sys_user_dept）
    Args:
        db: 数据库会话
        current_user: 当前登录用户对象
    Returns:
        用户所属部门ID列表
    """
    dept_ids = set()
    if current_user.dept_id:
        dept_ids.add(current_user.dept_id)
    stmt = select(SysUserDept.dept_id).where(SysUserDept.user_id == current_user.user_id)
    result = await db.execute(stmt)
    for did in result.scalars().all():
        dept_ids.add(did)
    return list(dept_ids)


async def build_project_access_filter(db: AsyncSession, current_user: SysUser, space_id: Optional[int] = None):
    """
    构建项目数据权限过滤条件
    数据权限规则：
      1. 超级管理员（拥有 role_key='admin' 角色）：不做部门限制，可选按空间过滤
      2. 普通用户：
         - 通过 project_space_dept 表判断用户所属部门是否被授权访问某个空间
         - 若用户部门在 project_space_dept 中关联了某空间，则该空间下的所有项目均可见
         - 兜底通道：用户在 project_space_member 表中直接被加入的空间，其项目也可见
         - 注意：不再使用 pm_project.dept_id 做项目级过滤，避免因项目创建者部门与
                 查询用户部门不一致导致的数据漏查问题（pm_project.dept_id 是创建者的
                 部门，与当前用户部门无必然关联，不应作为数据权限判断依据）
    Args:
        db: 数据库会话
        current_user: 当前用户
        space_id: 指定项目空间ID（可选）
    Returns:
        (过滤条件列表, 是否有访问权限标记)
    """
    filters = []

    # 超级管理员不做部门权限过滤，若指定了空间则仅按空间过滤后直接返回
    if await is_super_admin(db, current_user):
        if space_id:
            filters.append(PMProject.space_id == space_id)
        return filters, True

    # 获取用户部门ID列表（主部门 + 多部门关联）
    user_dept_ids = await get_user_accessible_dept_ids(db, current_user)

    # 通道1：通过 project_space_dept 表查找用户部门被授权的空间ID集合
    # del_flag == 0 防止已撤销的部门授权仍泄漏数据
    if user_dept_ids:
        dept_spaces_sub = select(PMProjectSpaceDept.space_id).where(
            PMProjectSpaceDept.dept_id.in_(user_dept_ids),
            PMProjectSpaceDept.del_flag == 0
        ).scalar_subquery()
    else:
        dept_spaces_sub = None

    # 通道2：通过 project_space_member 表查找用户直接加入的空间ID集合
    # del_flag == 0 防止已退出成员通过历史记录越权访问项目数据
    member_spaces_sub = select(PMProjectSpaceMember.space_id).where(
        PMProjectSpaceMember.user_id == current_user.user_id,
        PMProjectSpaceMember.del_flag == 0
    ).scalar_subquery()

    if space_id:
        # 指定空间模式：先锁定 space_id，再校验用户是否有权访问该空间
        # 权限判断基于空间授权关系（project_space_dept 或 project_space_member），
        # 而非项目自身的 dept_id，确保同一空间下所有项目均可被有授权部门的用户查看
        filters.append(PMProject.space_id == space_id)
        if dept_spaces_sub is not None:
            # 用户部门授权 OR 用户直接成员授权，满足其一即可访问该空间下的项目
            filters.append(
                or_(
                    PMProject.space_id.in_(dept_spaces_sub),
                    PMProject.space_id.in_(member_spaces_sub)
                )
            )
        else:
            # 用户无部门归属，仅通过成员表判断
            filters.append(PMProject.space_id.in_(member_spaces_sub))
    else:
        # 未指定空间模式：查找用户通过部门授权或成员授权可访问的所有空间，返回其下所有项目
        if dept_spaces_sub is not None:
            filters.append(
                or_(
                    PMProject.space_id.in_(dept_spaces_sub),
                    PMProject.space_id.in_(member_spaces_sub)
                )
            )
        else:
            # 用户无部门归属，仅通过成员表判断
            filters.append(PMProject.space_id.in_(member_spaces_sub))

    return filters, True


@router.get("/statistics", response_model=None)
async def get_dashboard_statistics(
    space_id: Optional[int] = Query(None, description="按项目空间ID过滤，不传则返回可访问全量数据"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取项目概览统计数据
    权限：超级管理员返回全量（或指定空间）；普通用户仅返回所属部门可访问的数据（或指定空间）
    Args:
        space_id: 指定项目空间ID，传入则只统计该空间下的数据
    Returns:
        概览统计数据（KPI、图表数据等）
    """
    if await is_super_admin(db, current_user):
        # 超管：指定空间则过滤单空间，否则返回全量
        effective_space_ids = [space_id] if space_id else None
        data = await ProjectDashboardService.get_dashboard_stats(db, space_ids=effective_space_ids)
        return {"code": 200, "msg": "success", "data": data}

    # 普通用户：基于部门权限获取可访问的项目空间
    user_dept_ids = await get_user_accessible_dept_ids(db, current_user)

    # 基于部门权限找到可访问的空间
    accessible_space_ids = set()
    if user_dept_ids:
        stmt_dept_spaces = select(PMProjectSpaceDept.space_id).where(
            PMProjectSpaceDept.dept_id.in_(user_dept_ids)
        )
        result_ds = await db.execute(stmt_dept_spaces)
        accessible_space_ids.update(result_ds.scalars().all())

    # 兼容旧数据：成员表
    stmt_member_spaces = select(PMProjectSpaceMember.space_id).where(
        PMProjectSpaceMember.user_id == current_user.user_id
    )
    result_ms = await db.execute(stmt_member_spaces)
    accessible_space_ids.update(result_ms.scalars().all())

    # 若指定了空间，取指定空间与可访问空间的交集（防越权）
    if space_id:
        effective_space_ids = [space_id] if space_id in accessible_space_ids else []
    else:
        effective_space_ids = list(accessible_space_ids)

    data = await ProjectDashboardService.get_dashboard_stats(db, space_ids=effective_space_ids if effective_space_ids else [])
    return {"code": 200, "msg": "success", "data": data}


@router.get("/statistics/quality_trend", response_model=None)
async def get_quality_trend_api(
    start_date: str = Query(...),
    end_date: str = Query(...),
    space_id: Optional[int] = Query(None, description="按项目空间ID过滤，不传则返回可访问全量数据"),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取项目概览-质量态势数据
    权限：超级管理员返回全量（或指定空间）；普通用户仅返回所属部门可访问的数据（或指定空间）
    Args:
        start_date: 开始日期，格式 YYYY-MM-DD
        end_date: 结束日期，格式 YYYY-MM-DD
        space_id: 指定项目空间ID，传入则只统计该空间下的质量数据
    Returns:
        质量趋势图表数据
    """
    if await is_super_admin(db, current_user):
        effective_space_ids = [space_id] if space_id else None
        data = await ProjectDashboardService.get_quality_trend(db, start_date, end_date, space_ids=effective_space_ids)
        return {"code": 200, "msg": "success", "data": data}

    user_dept_ids = await get_user_accessible_dept_ids(db, current_user)
    accessible_space_ids = set()
    if user_dept_ids:
        stmt_dept_spaces = select(PMProjectSpaceDept.space_id).where(
            PMProjectSpaceDept.dept_id.in_(user_dept_ids)
        )
        result_ds = await db.execute(stmt_dept_spaces)
        accessible_space_ids.update(result_ds.scalars().all())

    stmt_member_spaces = select(PMProjectSpaceMember.space_id).where(
        PMProjectSpaceMember.user_id == current_user.user_id
    )
    result_ms = await db.execute(stmt_member_spaces)
    accessible_space_ids.update(result_ms.scalars().all())

    # 若指定了空间，取指定空间与可访问空间的交集（防越权）
    if space_id:
        effective_space_ids = [space_id] if space_id in accessible_space_ids else []
    else:
        effective_space_ids = list(accessible_space_ids)

    data = await ProjectDashboardService.get_quality_trend(
        db, start_date, end_date, space_ids=effective_space_ids if effective_space_ids else []
    )
    return {"code": 200, "msg": "success", "data": data}


@router.get("/counts", response_model=None)
async def get_project_counts(
    space_id: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取项目菜单数量统计
    权限逻辑：基于部门权限过滤可见项目，超级管理员不受限
    """
    access_filters, has_access = await build_project_access_filter(db, current_user, space_id)

    def apply_filters(stmt):
        for f in access_filters:
            stmt = stmt.where(f)
        stmt = stmt.where(PMProject.del_flag == 0)
        return stmt

    # 总数
    stmt_total = apply_filters(select(func.count(PMProject.project_id)))
    total = await db.scalar(stmt_total) or 0

    # 我的项目（我创建的）
    stmt_my = apply_filters(
        select(func.count(PMProject.project_id)).where(PMProject.create_by == current_user.username)
    )
    my_count = await db.scalar(stmt_my) or 0

    # 研发项目
    stmt_dev = apply_filters(
        select(func.count(PMProject.project_id)).where(PMProject.project_type == 'Development')
    )
    dev_count = await db.scalar(stmt_dev) or 0

    # 优化项目
    stmt_opt = apply_filters(
        select(func.count(PMProject.project_id)).where(PMProject.project_type == 'Optimization')
    )
    opt_count = await db.scalar(stmt_opt) or 0

    # 临时项目
    stmt_temp = apply_filters(
        select(func.count(PMProject.project_id)).where(PMProject.project_type == 'Temp')
    )
    temp_count = await db.scalar(stmt_temp) or 0

    return {
        "code": 200,
        "msg": "success",
        "data": {
            "total": total,
            "my": my_count,
            "development": dev_count,
            "optimization": opt_count,
            "temp": temp_count
        }
    }

@router.get("/list", response_model=None)
async def list_projects(
    page: int = 1,
    page_size: int = 10,
    project_name: Optional[str] = Query(None),
    status: Optional[str] = Query(None),
    project_type: Optional[str] = Query(None),
    owner_id: Optional[int] = Query(None),
    created_by: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    space_id: Optional[int] = Query(None),
    has_delay: Optional[bool] = Query(None),
    export: Optional[bool] = Query(False),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取项目列表
    权限逻辑：基于用户所属部门过滤可见项目，超级管理员不受限
    """
    # 获取权限过滤条件
    access_filters, _ = await build_project_access_filter(db, current_user, space_id)

    query = select(PMProject, SysUser.nickname.label("owner_name")).outerjoin(
        SysUser, PMProject.owner_id == SysUser.user_id
    ).where(PMProject.del_flag == 0)

    # 应用数据权限过滤
    for f in access_filters:
        query = query.where(f)

    # 业务筛选条件
    if project_name:
        query = query.where(PMProject.project_name.like(f"%{project_name}%"))
    if status:
        query = query.where(PMProject.status == status)
    if project_type:
        query = query.where(PMProject.project_type == project_type)
    if owner_id:
        query = query.where(PMProject.owner_id == owner_id)
    if created_by:
        query = query.where(PMProject.create_by == created_by)
    if start_date:
        query = query.where(PMProject.create_time >= datetime.strptime(start_date, '%Y-%m-%d'))
    if end_date:
        query = query.where(
            PMProject.create_time <= datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
        )
    if has_delay:
        # 筛选出有延期风险的项目
        query = query.where(PMProject.end_date < func.current_date())\
                     .where(PMProject.status.notin_(['Completed', 'Aborted', 'Suspended', 'Cancelled']))

    # 导出逻辑
    if export:
        query = query.order_by(desc(PMProject.create_time))
        result = await db.execute(query)
        projects = result.all()

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['项目代码', '项目名称', '类型', '状态', '负责人', '创建时间'])
        for project, owner_name in projects:
            writer.writerow([
                project.project_code,
                project.project_name,
                project.project_type,
                project.status,
                owner_name,
                project.create_time.strftime('%Y-%m-%d %H:%M:%S') if project.create_time else ''
            ])
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=projects.csv"}
        )

    # 总数统计
    count_query = select(func.count()).select_from(query.subquery())
    total = await db.scalar(count_query)

    # 分页
    query = query.offset((page - 1) * page_size).limit(page_size).order_by(desc(PMProject.create_time))
    result = await db.execute(query)
    projects = result.all()

    # 统计延期需求数量
    project_ids = [project.project_id for project, _ in projects]
    delayed_counts = {}
    suspended_counts = {}

    if project_ids:
        delayed_query = select(PMRequirement.project_id, func.count(PMRequirement.req_id))\
            .where(PMRequirement.project_id.in_(project_ids))\
            .where(
                or_(
                    and_(
                        PMRequirement.status == 'Completed',
                        PMRequirement.end_date.isnot(None),
                        PMRequirement.completed_at.isnot(None),
                        func.date(PMRequirement.completed_at) > PMRequirement.end_date
                    ),
                    and_(
                        PMRequirement.status.notin_(['Completed', 'Cancelled', 'Suspended']),
                        PMRequirement.end_date.isnot(None),
                        PMRequirement.end_date < func.current_date()
                    )
                )
            )\
            .group_by(PMRequirement.project_id)

        delayed_result = await db.execute(delayed_query)
        for pid, count in delayed_result.all():
            delayed_counts[pid] = count

        delayed_sub_query = select(PMRequirement.project_id, func.count(PMSubRequirement.sub_req_id))\
            .join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)\
            .where(PMRequirement.project_id.in_(project_ids))\
            .where(
                or_(
                    and_(
                        PMSubRequirement.status == 'online',
                        PMSubRequirement.end_date.isnot(None),
                        PMSubRequirement.completed_at.isnot(None),
                        func.date(PMSubRequirement.completed_at) > PMSubRequirement.end_date
                    ),
                    and_(
                        PMSubRequirement.status != 'online',
                        PMSubRequirement.end_date.isnot(None),
                        PMSubRequirement.end_date < func.current_date()
                    )
                )
            )\
            .group_by(PMRequirement.project_id)

        delayed_sub_result = await db.execute(delayed_sub_query)
        for pid, count in delayed_sub_result.all():
            delayed_counts[pid] = delayed_counts.get(pid, 0) + count

        suspended_query = select(PMRequirement.project_id, func.count(PMRequirement.req_id))\
            .where(PMRequirement.project_id.in_(project_ids))\
            .where(PMRequirement.status == 'Suspended')\
            .group_by(PMRequirement.project_id)

        suspended_result = await db.execute(suspended_query)
        for pid, count in suspended_result.all():
            suspended_counts[pid] = count

    rows = []
    for project, owner_name in projects:
        project_dict = project.__dict__
        project_dict['owner_name'] = owner_name
        project_dict['delayed_req_count'] = delayed_counts.get(project.project_id, 0)
        project_dict['suspended_req_count'] = suspended_counts.get(project.project_id, 0)
        # 将 owner_ids 从数据库原始 JSON 字符串转为列表，避免 Pydantic 校验失败
        project_dict['owner_ids'] = parse_ids_field(project.owner_ids)
        rows.append(ProjectResponse(**project_dict))

    return {"total": total, "rows": rows}

@router.post("/", response_model=ProjectResponse)
async def create_project(
    project_in: ProjectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建项目
    """
    # Check if project name exists
    query = select(PMProject).where(PMProject.project_name == project_in.project_name)
    result = await db.execute(query)
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="项目名称已存在")

    # Generate project_code: P-YYYYMMDD-SEQUENCE
    today_str = datetime.now().strftime('%Y%m%d')
    prefix = f"P-{today_str}-"
    
    # Find the max sequence for today
    query_code = select(PMProject.project_code).where(PMProject.project_code.like(f"{prefix}%")).order_by(desc(PMProject.project_code)).limit(1)
    result_code = await db.execute(query_code)
    last_code = result_code.scalar_one_or_none()
    
    if last_code:
        try:
            last_seq = int(last_code.split('-')[-1])
            new_seq = last_seq + 1
        except ValueError:
            new_seq = 0
    else:
        new_seq = 0
        
    project_code = f"{prefix}{new_seq}"

    project_data = project_in.model_dump()
    project_data['project_code'] = project_code

    new_project = PMProject(**project_data)
    new_project.create_by = current_user.username
    new_project.create_time = datetime.now()
    new_project.update_by = current_user.username
    new_project.update_time = datetime.now()

    db.add(new_project)
    await db.commit()
    await db.refresh(new_project)

    # 触发项目创建通知
    await AutomationService.trigger_event(
        'project:create',
        {'project_id': new_project.project_id, 'trigger': 'project_create'},
        db,
        current_user.nickname or current_user.username
    )
    
    return new_project

@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: int,
    project_in: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新项目
    """
    query = select(PMProject).where(PMProject.project_id == project_id)
    result = await db.execute(query)
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    update_data = project_in.model_dump(exclude_unset=True)

    # 多选人员字段处理：_ids → JSON 序列化，同步首个值到 _id
    if 'owner_ids' in update_data:
        update_data['owner_ids'] = serialize_ids_field(update_data['owner_ids'])
        update_data['owner_id'] = sync_ids_to_single(update_data.get('owner_ids'))

    # 记录变更前的原始负责人，用于判断是否触发分配通知
    original_owner_id = project.owner_id

    # 修复评论时间为北京时间（仅当 comments 有实际内容时才处理）
    if 'comments' in update_data and update_data['comments']:
        update_data['comments'] = fix_last_comment_time(update_data['comments'])

    for field, value in update_data.items():
        setattr(project, field, value)

    project.update_by = current_user.username
    project.update_time = datetime.now()

    await db.commit()
    await db.refresh(project)

    operator = current_user.nickname or current_user.username

    # 触发评论通知（严格判断：comments 字段存在且有实际内容，非 null/空）
    if 'comments' in update_data and update_data.get('comments'):
        await AutomationService.trigger_event(
            'project:comment',
            {'project_id': project.project_id, 'trigger': 'project_comment'},
            db,
            operator
        )

    # 触发负责人变更通知（owner_id 存在于更新字段，且与原值不同）
    if 'owner_id' in update_data and update_data.get('owner_id') != original_owner_id:
        await AutomationService.trigger_event(
            'project:assign',
            {'project_id': project.project_id, 'trigger': 'project_assign', 'new_owner_id': update_data['owner_id']},
            db,
            operator
        )

    # 触发项目信息更新通知（状态或优先级发生变更时）
    if 'status' in update_data or 'priority' in update_data:
        await AutomationService.trigger_event(
            'project:update',
            {'project_id': project.project_id, 'trigger': 'project_update'},
            db,
            operator
        )

    return project

@router.delete("/{project_id}")
async def delete_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    删除项目
    """
    query = select(PMProject).where(PMProject.project_id == project_id)
    result = await db.execute(query)
    project = result.scalar_one_or_none()
    
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    await db.delete(project)
    await db.commit()
    return {"code": 200, "msg": "删除成功"}

@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取项目详情
    权限：超级管理员无限制；普通用户需校验所属部门与项目归属部门是否匹配
    """
    query = select(PMProject, SysUser.nickname.label("owner_name"))\
        .outerjoin(SysUser, PMProject.owner_id == SysUser.user_id)\
        .where(PMProject.project_id == project_id)
    result = await db.execute(query)
    row = result.first()

    if not row:
        raise HTTPException(status_code=404, detail="项目不存在")

    project, owner_name = row

    # 权限校验（超级管理员跳过部门限制）
    if not await is_super_admin(db, current_user):
        user_dept_ids = await get_user_accessible_dept_ids(db, current_user)
        has_access = False

        if project.dept_id and user_dept_ids:
            # 新逻辑：项目有归属部门，用户部门与项目部门匹配
            has_access = project.dept_id in user_dept_ids
        elif project.space_id:
            # 旧逻辑兼容：通过成员表判断
            stmt_check = select(PMProjectSpaceMember).where(
                and_(
                    PMProjectSpaceMember.space_id == project.space_id,
                    PMProjectSpaceMember.user_id == current_user.user_id
                )
            )
            member = await db.scalar(stmt_check)
            has_access = member is not None
        else:
            has_access = True

        if not has_access:
            raise HTTPException(status_code=403, detail="无权访问该项目")

    project_dict = project.__dict__
    project_dict['owner_name'] = owner_name
    # 将 owner_ids 从数据库原始 JSON 字符串转为列表
    project_dict['owner_ids'] = parse_ids_field(project.owner_ids)
    return ProjectResponse(**project_dict)


