from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc, or_, and_
from sqlalchemy.orm import aliased
from backend_fastapi.db.session import get_automation_db, get_db
from backend_fastapi.models.automation_models import AutomationProject, AutomationExecution, Project
from backend_fastapi.models.pm_models import PMRequirement, PMSubRequirement, PMTask, PMProject, PMDefect, PMProjectSpace
from backend_fastapi.models.test_mgt_models import TestPlan
from backend_fastapi.models.release_models import PMReleasePlan, PMReleaseRequirement
from backend_fastapi.models.sys_models import SysUser, SysUserFollow, SysNotification
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.utils.space_permission_utils import calc_accessible_project_ids
from backend_fastapi.services.workflow_role_service import WorkflowRoleService
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
import random
import json

router = APIRouter(tags=["工作台"])

def parse_list_string(value):
    if not value:
        return value
    try:
        # Check if it looks like a list
        if isinstance(value, str) and value.strip().startswith('[') and value.strip().endswith(']'):
            parsed = json.loads(value)
            if isinstance(parsed, list) and len(parsed) > 0:
                return parsed[0]
    except:
        pass
    return value

@router.get("/")
@router.get("", include_in_schema=False)
async def get_workbench_data(
    current_user: SysUser = Depends(get_current_user),
    automation_db: AsyncSession = Depends(get_automation_db),
    main_db: AsyncSession = Depends(get_db)
):
    try:
        # 1. 统计数据
        # 自动化项目总数（del_flag=0）
        stmt_total_projects = select(func.count()).where(AutomationProject.del_flag == 0)
        total_projects = (await automation_db.execute(stmt_total_projects)).scalar() or 0

        # 执行次数
        stmt_total_executions = select(func.count()).select_from(AutomationExecution)
        total_executions = (await automation_db.execute(stmt_total_executions)).scalar() or 0

        # 计算当前用户基于项目空间权限可访问的项目ID列表
        # None=超管全量可见；[]=无任何权限；[...]=有限权限
        accessible_project_ids = await calc_accessible_project_ids(main_db, current_user)

        # 获取第一页数据（传入空间权限过滤参数）
        todos_data = await get_todos_data(current_user, main_db, page=1, page_size=5, accessible_project_ids=accessible_project_ids)
        activities_data = await get_activities_data(current_user, automation_db, main_db, page=1, page_size=5, accessible_project_ids=accessible_project_ids)
        followed_data = await get_followed_data(current_user, main_db, automation_db, page=1, page_size=5, accessible_project_ids=accessible_project_ids)
        
        data = {
            'greeting': f'Hi, {current_user.nickname or current_user.username}, 欢迎回来!',
            'stats': {
                'total_projects': total_projects,
                'total_executions': total_executions
            },
            'todos': todos_data['items'],
            'todos_total': todos_data['total'],
            'activities': activities_data['items'],
            'activities_total': activities_data['total'],
            'followed': followed_data['items'],
            'followed_total': followed_data['total']
        }
        
        return {'code': 200, 'msg': 'success', 'data': data}
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {'code': 500, 'msg': str(e), 'data': None}

@router.get("/todos")
async def get_todos(
    page: int = 1,
    page_size: int = 10,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    try:
        # 计算当前用户基于项目空间权限可访问的项目ID列表
        accessible_project_ids = await calc_accessible_project_ids(db, current_user)
        data = await get_todos_data(current_user, db, page, page_size, accessible_project_ids)
        return {'code': 200, 'msg': 'success', 'data': data}
    except Exception as e:
        return {'code': 500, 'msg': str(e), 'data': None}

@router.get("/todos/grouped")
async def get_todos_grouped(
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    获取按发版计划聚合的待办树形数据
    返回：
        按版本分组的待办列表，未关联版本的归入独立组
    """
    try:
        accessible_project_ids = await calc_accessible_project_ids(db, current_user)
        data = await get_todos_grouped_data(current_user, db, accessible_project_ids)
        return {'code': 200, 'msg': 'success', 'data': data}
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {'code': 500, 'msg': str(e), 'data': None}

@router.get("/activities")
async def get_activities(
    page: int = 1,
    page_size: int = 10,
    current_user: SysUser = Depends(get_current_user),
    automation_db: AsyncSession = Depends(get_automation_db),
    main_db: AsyncSession = Depends(get_db)
):
    try:
        # 计算当前用户基于项目空间权限可访问的项目ID列表
        accessible_project_ids = await calc_accessible_project_ids(main_db, current_user)
        data = await get_activities_data(current_user, automation_db, main_db, page, page_size, accessible_project_ids)
        return {'code': 200, 'msg': 'success', 'data': data}
    except Exception as e:
        return {'code': 500, 'msg': str(e), 'data': None}

@router.get("/followed")
async def get_followed(
    page: int = 1,
    page_size: int = 10,
    type: str = None,
    current_user: SysUser = Depends(get_current_user),
    automation_db: AsyncSession = Depends(get_automation_db),
    main_db: AsyncSession = Depends(get_db)
):
    try:
        # 计算当前用户基于项目空间权限可访问的项目ID列表
        accessible_project_ids = await calc_accessible_project_ids(main_db, current_user)
        data = await get_followed_data(current_user, main_db, automation_db, page, page_size, type, accessible_project_ids)
        return {'code': 200, 'msg': 'success', 'data': data}
    except Exception as e:
        return {'code': 500, 'msg': str(e), 'data': None}

from pydantic import BaseModel

class FollowRequest(BaseModel):
    target_id: int
    target_type: str # requirement, sub_requirement, task, automation_project

@router.post("/follow")
async def follow_item(
    req: FollowRequest,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Check if already followed
    stmt = select(SysUserFollow).where(
        SysUserFollow.user_id == current_user.user_id,
        SysUserFollow.target_id == req.target_id,
        SysUserFollow.target_type == req.target_type
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    
    if existing:
        return {'code': 200, 'msg': '已关注', 'data': None}
        
    new_follow = SysUserFollow(
        user_id=current_user.user_id,
        target_id=req.target_id,
        target_type=req.target_type,
        create_time=datetime.now()
    )
    db.add(new_follow)
    await db.commit()
    
    return {'code': 200, 'msg': '关注成功', 'data': None}

@router.post("/unfollow")
async def unfollow_item(
    req: FollowRequest,
    current_user: SysUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    stmt = select(SysUserFollow).where(
        SysUserFollow.user_id == current_user.user_id,
        SysUserFollow.target_id == req.target_id,
        SysUserFollow.target_type == req.target_type
    )
    existing = (await db.execute(stmt)).scalar_one_or_none()
    
    if not existing:
        return {'code': 404, 'msg': '未关注', 'data': None}
        
    await db.delete(existing)
    await db.commit()
    
    return {'code': 200, 'msg': '取消关注成功', 'data': None}

async def get_todos_data(current_user, db, page=1, page_size=10, accessible_project_ids: Optional[List] = None):
    """
    获取当前用户的待办事项列表（含空间权限过滤）
    权限规则：仅展示用户在可访问项目空间范围内被分配的需求/子需求/任务/缺陷
    Args:
        current_user: 当前登录用户
        db: 主数据库会话
        page: 当前页码
        page_size: 每页条数
        accessible_project_ids: 可访问项目ID列表（None=超管全量，[]=无任何权限，[...]=有限）
    Returns:
        分页待办数据字典
    """
    # 无任何可访问项目，提前返回空结果
    if accessible_project_ids is not None and len(accessible_project_ids) == 0:
        return {'items': [], 'total': 0, 'page': page, 'page_size': page_size}

    user_id = current_user.user_id
    items = []

    # 用户角色别名
    Assignee = aliased(SysUser)
    Developer = aliased(SysUser)
    Tester = aliased(SysUser)

    # 1. 分配给当前用户的需求（含空间权限过滤）
    stmt_req = select(
        PMRequirement,
        PMProject.project_name,
        PMProjectSpace.name.label('space_name'),
        Assignee.nickname.label('assignee_name'),
        Developer.nickname.label('developer_name'),
        Tester.nickname.label('tester_name')
    ).outerjoin(
        PMProject, PMRequirement.project_id == PMProject.project_id
    ).outerjoin(
        PMProjectSpace, PMProject.space_id == PMProjectSpace.id
    ).outerjoin(
        Assignee, PMRequirement.assignee_id == Assignee.user_id
    ).outerjoin(
        Developer, PMRequirement.developer_id == Developer.user_id
    ).outerjoin(
        Tester, PMRequirement.tester_id == Tester.user_id
    ).where(
        PMRequirement.assignee_id == user_id,
        PMRequirement.status.notin_(['completed', 'closed', 'cancelled']),
        PMRequirement.del_flag == 0
    ).order_by(desc(PMRequirement.update_time))
    # 空间权限过滤：仅展示可访问项目下的需求
    if accessible_project_ids is not None:
        stmt_req = stmt_req.where(PMRequirement.project_id.in_(accessible_project_ids))

    reqs = (await db.execute(stmt_req)).all()
    for r, project_name, space_name, assignee_name, developer_name, tester_name in reqs:
        items.append({
            'id': r.req_id,
            'title': r.title,
            'code': r.req_code,
            'type': 'requirement',
            'type_label': '需求',
            'status': r.status,
            'priority': r.priority,
            'project_name': project_name,
            'space_name': space_name,
            'owner': assignee_name or r.assignee_id,
            'created_by': r.create_by,
            'developer': developer_name,
            'tester': tester_name,
            'risk_level': r.risk_level,
            'progress': r.progress,
            'start_time': r.start_date.strftime('%Y-%m-%d') if r.start_date else None,
            'end_date': r.end_date.strftime('%Y-%m-%d') if r.end_date else None,
            'completed_at': r.completed_at.strftime('%Y-%m-%d %H:%M:%S') if r.completed_at else None,
            'deadline': r.end_date.strftime('%Y-%m-%d') if r.end_date else None,
            'created_at': r.create_time.strftime('%Y-%m-%d %H:%M:%S') if r.create_time else None,
            'update_time': r.update_time
        })

    # 2. 分配给当前用户的子需求（含空间权限过滤）
    stmt_sub = select(
        PMSubRequirement,
        PMProject.project_name,
        PMProjectSpace.name.label('space_name'),
        Assignee.nickname.label('assignee_name'),
        Developer.nickname.label('developer_name'),
        Tester.nickname.label('tester_name')
    ).outerjoin(
        PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id
    ).outerjoin(
        PMProject, PMRequirement.project_id == PMProject.project_id
    ).outerjoin(
        PMProjectSpace, PMProject.space_id == PMProjectSpace.id
    ).outerjoin(
        Assignee, PMSubRequirement.assignee_id == Assignee.user_id
    ).outerjoin(
        Developer, PMSubRequirement.developer_id == Developer.user_id
    ).outerjoin(
        Tester, PMSubRequirement.tester_id == Tester.user_id
    ).where(
        PMSubRequirement.assignee_id == user_id,
        PMSubRequirement.status.notin_(['online', 'closed']),
        PMSubRequirement.del_flag == 0
    ).order_by(desc(PMSubRequirement.update_time))
    # 空间权限过滤：通过父需求的 project_id 限制（outerjoin 后 NULL 自动被排除）
    if accessible_project_ids is not None:
        stmt_sub = stmt_sub.where(PMRequirement.project_id.in_(accessible_project_ids))

    subs = (await db.execute(stmt_sub)).all()
    for s, project_name, space_name, assignee_name, developer_name, tester_name in subs:
        items.append({
            'id': s.sub_req_id,
            'title': s.title,
            'code': s.sub_req_code,
            'type': 'sub_requirement',
            'type_label': '子需求',
            'status': s.status,
            'priority': s.priority,
            'project_name': project_name,
            'space_name': space_name,
            'owner': assignee_name or s.assignee_id,
            'created_by': s.create_by,
            'developer': developer_name,
            'tester': tester_name,
            'risk_level': s.risk_level,
            'start_time': s.start_date.strftime('%Y-%m-%d') if s.start_date else None,
            'end_date': s.end_date.strftime('%Y-%m-%d') if s.end_date else None,
            'completed_at': s.completed_at.strftime('%Y-%m-%d %H:%M:%S') if s.completed_at else None,
            'deadline': s.end_date.strftime('%Y-%m-%d') if s.end_date else None,
            'created_at': s.create_time.strftime('%Y-%m-%d %H:%M:%S') if s.create_time else None,
            'update_time': s.update_time
        })

    # 3. 分配给当前用户的任务（含空间权限过滤）
    Req = aliased(PMRequirement)
    SubReq = aliased(PMSubRequirement)
    ParentReq = aliased(PMRequirement)
    Proj = aliased(PMProject)
    ProjSpace = aliased(PMProjectSpace)

    stmt_task = select(
        PMTask,
        Proj.project_name,
        ProjSpace.name.label('space_name'),
        Assignee.nickname.label('assignee_name'),
        Developer.nickname.label('developer_name'),
        Tester.nickname.label('tester_name')
    ).outerjoin(
        Req, PMTask.requirement_id == Req.req_id
    ).outerjoin(
        SubReq, PMTask.sub_requirement_id == SubReq.sub_req_id
    ).outerjoin(
        ParentReq, SubReq.requirement_id == ParentReq.req_id
    ).outerjoin(
        Proj, func.coalesce(Req.project_id, ParentReq.project_id) == Proj.project_id
    ).outerjoin(
        ProjSpace, Proj.space_id == ProjSpace.id
    ).outerjoin(
        Assignee, PMTask.assignee_id == Assignee.user_id
    ).outerjoin(
        Developer, PMTask.developer_id == Developer.user_id
    ).outerjoin(
        Tester, PMTask.tester_id == Tester.user_id
    ).where(
        or_(
            PMTask.assignee_id == user_id,
            # 兼容工作流创建的子任务（仅设置了 assignee_ids JSON 字段的历史数据）
            func.JSON_CONTAINS(PMTask.assignee_ids, str(user_id)) == 1
        ),
        PMTask.status.notin_(['completed', 'closed']),
        PMTask.del_flag == 0
    ).order_by(desc(PMTask.update_time))
    # 空间权限过滤：任务通过直接需求或子需求父链追溯项目ID
    if accessible_project_ids is not None:
        stmt_task = stmt_task.where(
            or_(
                Req.project_id.in_(accessible_project_ids),
                ParentReq.project_id.in_(accessible_project_ids)
            )
        )

    tasks = (await db.execute(stmt_task)).all()
    for t, project_name, space_name, assignee_name, developer_name, tester_name in tasks:
        items.append({
            'id': t.task_id,
            'title': t.title,
            'code': t.task_code,
            'type': 'task',
            'type_label': '任务',
            'status': t.status,
            'priority': t.priority,
            'project_name': project_name,
            'space_name': space_name,
            'requirement_id': t.requirement_id,
            'sub_requirement_id': t.sub_requirement_id,
            'owner': assignee_name or t.assignee_id,
            'created_by': t.create_by,
            'developer': developer_name,
            'tester': tester_name,
            'estimate_time': t.estimate_time,
            'start_time': t.start_date.strftime('%Y-%m-%d') if t.start_date else None,
            'end_date': t.end_date.strftime('%Y-%m-%d') if t.end_date else None,
            'completed_at': t.completed_at.strftime('%Y-%m-%d %H:%M:%S') if t.completed_at else None,
            'deadline': t.end_date.strftime('%Y-%m-%d') if t.end_date else None,
            'created_at': t.create_time.strftime('%Y-%m-%d %H:%M:%S') if t.create_time else None,
            'update_time': t.update_time
        })

    # 4. 分配给（或由）当前用户报告的缺陷（含空间权限过滤）
    stmt_defect = select(
        PMDefect,
        PMProject.project_name,
        PMProjectSpace.name.label('space_name'),
        Assignee.nickname.label('assignee_name'),
        Developer.nickname.label('developer_name'),
        Tester.nickname.label('tester_name')
    ).outerjoin(
        PMProject, PMDefect.project_id == PMProject.project_id
    ).outerjoin(
        PMProjectSpace, PMProject.space_id == PMProjectSpace.id
    ).outerjoin(
        Assignee, PMDefect.assignee_id == Assignee.user_id
    ).outerjoin(
        Developer, PMDefect.assignee_id == Developer.user_id
    ).outerjoin(
        Tester, PMDefect.reporter_id == Tester.user_id
    ).where(
        or_(
            PMDefect.assignee_id == user_id,
            PMDefect.reporter_id == user_id
        ),
        PMDefect.status.notin_(['Closed', 'Rejected']),
        PMDefect.del_flag == 0
    ).order_by(desc(PMDefect.update_time))
    # 空间权限过滤：仅展示可访问项目下的缺陷
    if accessible_project_ids is not None:
        stmt_defect = stmt_defect.where(PMDefect.project_id.in_(accessible_project_ids))

    defects = (await db.execute(stmt_defect)).all()
    for d, project_name, space_name, assignee_name, developer_name, tester_name in defects:
        items.append({
            'id': d.defect_id,
            'title': d.title,
            'code': d.defect_code,
            'type': 'defect',
            'type_label': '缺陷',
            'status': d.status,
            'priority': d.priority,
            'project_name': project_name,
            'space_name': space_name,
            'owner': assignee_name or d.assignee_id,
            'created_by': d.create_by,
            'start_time': d.create_time.strftime('%Y-%m-%d') if d.create_time else None,
            'end_date': d.due_date.strftime('%Y-%m-%d') if d.due_date else None,
            'completed_at': d.completed_at.strftime('%Y-%m-%d %H:%M:%S') if d.completed_at else None,
            'deadline': d.due_date.strftime('%Y-%m-%d') if d.due_date else None,
            'created_at': d.create_time.strftime('%Y-%m-%d %H:%M:%S') if d.create_time else None,
            'update_time': d.update_time,
            'developer': developer_name,
            'tester': tester_name
        })

    # 5. 当前用户负责的测试计划（含空间权限过滤）
    Owner = aliased(SysUser)
    stmt_plan = select(
        TestPlan,
        PMProject.project_name,
        PMProjectSpace.name.label('space_name'),
        Owner.nickname.label('owner_name')
    ).outerjoin(
        PMProject, TestPlan.project_id == PMProject.project_id
    ).outerjoin(
        PMProjectSpace, PMProject.space_id == PMProjectSpace.id
    ).outerjoin(
        Owner, TestPlan.owner_id == Owner.user_id
    ).where(
        TestPlan.owner_id == user_id,
        TestPlan.status == 1,  # 1=开启（进行中），0=关闭
        TestPlan.del_flag == 0
    ).order_by(desc(TestPlan.update_time))
    if accessible_project_ids is not None:
        stmt_plan = stmt_plan.where(TestPlan.project_id.in_(accessible_project_ids))

    plans = (await db.execute(stmt_plan)).all()
    for p, project_name, space_name, owner_name in plans:
        items.append({
            'id': p.plan_id,
            'title': p.plan_name,
            'code': p.version or '',
            'type': 'test_plan',
            'type_label': '测试计划',
            'status': p.status,
            'priority': None,
            'project_name': project_name,
            'space_name': space_name,
            'owner': owner_name or p.owner_id,
            'created_by': p.create_by,
            'developer': None,
            'tester': owner_name,
            'start_time': p.start_time.strftime('%Y-%m-%d') if p.start_time else None,
            'end_date': p.end_time.strftime('%Y-%m-%d') if p.end_time else None,
            'completed_at': None,
            'deadline': p.end_time.strftime('%Y-%m-%d') if p.end_time else None,
            'created_at': p.create_time.strftime('%Y-%m-%d %H:%M:%S') if p.create_time else None,
            'update_time': p.update_time
        })

    # 6. 当前用户负责的发版计划（含空间权限过滤，排除终态）
    stmt_release = select(
        PMReleasePlan,
        PMProject.project_name,
        PMProjectSpace.name.label('space_name'),
        Owner.nickname.label('owner_name')
    ).outerjoin(
        PMProject, PMReleasePlan.project_id == PMProject.project_id
    ).outerjoin(
        PMProjectSpace, PMProject.space_id == PMProjectSpace.id
    ).outerjoin(
        Owner, PMReleasePlan.owner_id == Owner.user_id
    ).where(
        PMReleasePlan.owner_id == user_id,
        PMReleasePlan.status.notin_(['cancelled', 'archived']),
        PMReleasePlan.del_flag == 0
    ).order_by(desc(PMReleasePlan.update_time))
    if accessible_project_ids is not None:
        stmt_release = stmt_release.where(PMReleasePlan.project_id.in_(accessible_project_ids))

    releases = (await db.execute(stmt_release)).all()
    for rel, project_name, space_name, owner_name in releases:
        items.append({
            'id': rel.release_id,
            'title': rel.release_name,
            'code': rel.release_no or '',
            'type': 'release',
            'type_label': '发版计划',
            'status': rel.status,
            'priority': None,
            'project_name': project_name,
            'space_name': space_name,
            'owner': owner_name or rel.owner_id,
            'created_by': rel.create_by,
            'developer': None,
            'tester': None,
            'start_time': rel.create_time.strftime('%Y-%m-%d') if rel.create_time else None,
            'end_date': rel.planned_date.strftime('%Y-%m-%d') if rel.planned_date else None,
            'completed_at': rel.actual_release_date.strftime('%Y-%m-%d %H:%M:%S') if rel.actual_release_date else None,
            'deadline': rel.planned_date.strftime('%Y-%m-%d') if rel.planned_date else None,
            'created_at': rel.create_time.strftime('%Y-%m-%d %H:%M:%S') if rel.create_time else None,
            'update_time': rel.update_time
        })

    # Sort all by update_time desc
    items.sort(key=lambda x: x['update_time'] or datetime.min, reverse=True)

    # ----------------------------------------------------------------
    # 批量查询动态角色分配，合并到每条待办数据中
    # 注意：task 类型的动态角色分配记录存储在其父需求上，
    #       需用 requirement_id 以 entity_type='requirement' 查询
    # ----------------------------------------------------------------
    _role_svc = WorkflowRoleService()
    type_id_map = {}
    # 收集 task 关联的 requirement_id，用于查询需求级别的角色分配
    task_req_ids = set()
    for item in items:
        entity_type = item.get('type', '')
        entity_id = item.get('id')
        if entity_type and entity_id:
            type_id_map.setdefault(entity_type, []).append(entity_id)
        # task 类型额外收集其父需求 ID
        if entity_type == 'task' and item.get('requirement_id'):
            task_req_ids.add(item['requirement_id'])

    role_maps = {}
    for entity_type, entity_ids in type_id_map.items():
        role_maps[entity_type] = await _role_svc.get_batch_entity_role_assignments(
            db, entity_type, entity_ids
        )

    # 为 task 补充查询其父需求的角色分配（去除已查询过的需求 ID）
    existing_req_ids = set(role_maps.get('requirement', {}).keys())
    missing_req_ids = list(task_req_ids - existing_req_ids)
    if missing_req_ids:
        req_role_map = await _role_svc.get_batch_entity_role_assignments(
            db, 'requirement', missing_req_ids
        )
        role_maps.setdefault('requirement', {}).update(req_role_map)

    for item in items:
        entity_type = item.get('type', '')
        entity_id = item.get('id')
        assignments = role_maps.get(entity_type, {}).get(entity_id, {})
        # task 自身无角色分配时，回退到父需求的角色分配
        if not assignments and entity_type == 'task' and item.get('requirement_id'):
            assignments = role_maps.get('requirement', {}).get(item['requirement_id'], {})
        item['dynamic_role_assignments'] = assignments

    total = len(items)
    start = (page - 1) * page_size
    end = start + page_size
    paged_items = items[start:end]
    
    # Clean up datetime objects for JSON response
    for i in paged_items:
        if isinstance(i.get('update_time'), datetime):
            i['update_time'] = i['update_time'].strftime('%Y-%m-%d %H:%M:%S')

    return {'items': paged_items, 'total': total, 'page': page, 'page_size': page_size}


# ========== 发版计划状态中文映射 ==========
RELEASE_STATUS_LABEL = {
    'draft': '草稿', 'scheduled': '已排期', 'in_progress': '发版中',
    'released': '已上线', 'rolled_back': '已回滚',
    'partially_rolled_back': '部分回滚', 're_planning': '重新规划中',
    'cancelled': '已取消', 'archived': '已归档'
}

# ========== 测试计划状态中文映射 ==========
TEST_PLAN_STATUS_LABEL = {0: '已关闭', 1: '进行中', 2: '已结束'}


async def get_todos_grouped_data(current_user, db, accessible_project_ids: Optional[List] = None):
    """
    获取按发版计划聚合的待办树形数据
    参数：
        current_user: 当前登录用户
        db: 主数据库会话
        accessible_project_ids: 可访问项目ID列表
    返回：
        {'groups': [...], 'total': int}
    """
    if accessible_project_ids is not None and len(accessible_project_ids) == 0:
        return {'groups': [], 'total': 0}

    user_id = current_user.user_id

    # 1. 获取全量扁平待办（不分页，获取全部）
    all_data = await get_todos_data(current_user, db, page=1, page_size=99999, accessible_project_ids=accessible_project_ids)
    all_items = all_data['items']

    # 2. 查询用户负责的活跃发版计划
    Owner = aliased(SysUser)
    stmt_release = select(
        PMReleasePlan,
        PMProject.project_name,
        Owner.nickname.label('owner_name')
    ).outerjoin(
        PMProject, PMReleasePlan.project_id == PMProject.project_id
    ).outerjoin(
        Owner, PMReleasePlan.owner_id == Owner.user_id
    ).where(
        PMReleasePlan.owner_id == user_id,
        PMReleasePlan.status.notin_(['cancelled', 'archived']),
        PMReleasePlan.del_flag == 0
    ).order_by(desc(PMReleasePlan.update_time))
    if accessible_project_ids is not None:
        stmt_release = stmt_release.where(PMReleasePlan.project_id.in_(accessible_project_ids))

    release_rows = (await db.execute(stmt_release)).all()

    # 3. 查询所有活跃发版计划关联的需求/子需求
    release_ids = [r.release_id for r, _, _ in release_rows]
    # release_id → set of (req_id, sub_req_id) 关联映射
    release_req_map = {}  # release_id → {'req_ids': set, 'sub_req_ids': set}
    if release_ids:
        stmt_rel_req = select(PMReleaseRequirement).where(
            PMReleaseRequirement.release_id.in_(release_ids),
            PMReleaseRequirement.inclusion_status == 'included',
            PMReleaseRequirement.is_primary == 1
        )
        rel_reqs = (await db.execute(stmt_rel_req)).scalars().all()
        for rr in rel_reqs:
            if rr.release_id not in release_req_map:
                release_req_map[rr.release_id] = {'req_ids': set(), 'sub_req_ids': set()}
            if rr.req_id:
                release_req_map[rr.release_id]['req_ids'].add(rr.req_id)
            if rr.sub_req_id:
                release_req_map[rr.release_id]['sub_req_ids'].add(rr.sub_req_id)

    # 4. 查询关联需求下的测试计划和缺陷（通过 requirement_id 关联）
    # 需要用到所有被关联的需求ID
    all_linked_req_ids = set()
    for info in release_req_map.values():
        all_linked_req_ids.update(info['req_ids'])

    # 需求ID → 关联的缺陷ID集合 (缺陷通过 linked_req_id 关联)
    req_defect_map = {}  # req_id → set of defect_id
    if all_linked_req_ids:
        stmt_defect_link = select(PMDefect.defect_id, PMDefect.linked_req_id).where(
            PMDefect.linked_req_id.in_(all_linked_req_ids),
            PMDefect.del_flag == 0
        )
        defect_links = (await db.execute(stmt_defect_link)).all()
        for d_id, r_id in defect_links:
            req_defect_map.setdefault(r_id, set()).add(d_id)

    # 需求ID → 关联的测试计划ID集合 (测试计划通过 project_id 关联，这里简化为同项目下用户负责的)
    # 测试计划待办已在 all_items 中，通过 project_id 建立索引
    # 需求ID → 关联的任务ID集合
    req_task_map = {}  # req_id → set of task_id
    sub_req_task_map = {}  # sub_req_id → set of task_id
    for item in all_items:
        if item['type'] == 'task':
            if item.get('requirement_id'):
                req_task_map.setdefault(item['requirement_id'], set()).add(item['id'])
            if item.get('sub_requirement_id'):
                sub_req_task_map.setdefault(item['sub_requirement_id'], set()).add(item['id'])

    # 5. 构建分组 — 将待办项索引化
    item_map = {}  # (type, id) → item
    claimed_keys = set()  # 已被版本组认领的待办key

    for item in all_items:
        key = (item['type'], item['id'])
        item_map[key] = item

    groups = []

    for rel, project_name, owner_name in release_rows:
        group_children = []
        linked_info = release_req_map.get(rel.release_id, {'req_ids': set(), 'sub_req_ids': set()})

        # 发版计划自身（如果在待办列表中）
        release_key = ('release', rel.release_id)
        if release_key in item_map:
            claimed_keys.add(release_key)

        # 遍历关联需求，构建需求→子项结构
        for req_id in linked_info['req_ids']:
            req_key = ('requirement', req_id)
            req_item = item_map.get(req_key)
            req_children = []

            # 该需求下的子需求
            for sub_key, sub_item in item_map.items():
                if sub_item['type'] == 'sub_requirement' and sub_key not in claimed_keys:
                    # 子需求通过 linked sub_req_ids 或不在关联表中但属于该父需求下
                    if sub_item['id'] in linked_info['sub_req_ids']:
                        child_copy = {**sub_item, 'children': []}
                        # 该子需求下的任务
                        for task_id in sub_req_task_map.get(sub_item['id'], set()):
                            task_key = ('task', task_id)
                            if task_key in item_map and task_key not in claimed_keys:
                                child_copy['children'].append(item_map[task_key])
                                claimed_keys.add(task_key)
                        req_children.append(child_copy)
                        claimed_keys.add(sub_key)

            # 该需求下的任务（直接关联）
            for task_id in req_task_map.get(req_id, set()):
                task_key = ('task', task_id)
                if task_key in item_map and task_key not in claimed_keys:
                    req_children.append(item_map[task_key])
                    claimed_keys.add(task_key)

            # 该需求关联的缺陷
            for defect_id in req_defect_map.get(req_id, set()):
                defect_key = ('defect', defect_id)
                if defect_key in item_map and defect_key not in claimed_keys:
                    req_children.append(item_map[defect_key])
                    claimed_keys.add(defect_key)

            if req_item:
                req_node = {**req_item, 'children': req_children}
                group_children.append(req_node)
                claimed_keys.add(req_key)
            elif req_children:
                # 需求本身不在待办中但其子项在
                for child in req_children:
                    group_children.append(child)

        # 关联子需求（直接关联到版本而非通过父需求）
        for sub_req_id in linked_info['sub_req_ids']:
            sub_key = ('sub_requirement', sub_req_id)
            if sub_key in item_map and sub_key not in claimed_keys:
                group_children.append(item_map[sub_key])
                claimed_keys.add(sub_key)

        count = _count_tree_items(group_children)
        if release_key in item_map:
            count += 1  # 加上发版计划自身

        groups.append({
            'group_type': 'release',
            'group_id': rel.release_id,
            'group_title': rel.release_name,
            'group_status': rel.status,
            'group_status_label': RELEASE_STATUS_LABEL.get(rel.status, rel.status),
            'project_name': project_name,
            'count': count,
            'release_item': item_map.get(release_key),
            'children': group_children
        })

    # 6. 未关联版本的待办归入独立组
    ungrouped = []
    for item in all_items:
        key = (item['type'], item['id'])
        if key not in claimed_keys:
            ungrouped.append(item)

    if ungrouped:
        groups.append({
            'group_type': 'ungrouped',
            'group_id': None,
            'group_title': '未关联版本',
            'group_status': None,
            'group_status_label': None,
            'project_name': None,
            'count': len(ungrouped),
            'release_item': None,
            'children': ungrouped
        })

    total = sum(g['count'] for g in groups)
    return {'groups': groups, 'total': total}


def _count_tree_items(children):
    """
    递归统计树形子节点数量
    参数：
        children: 子节点列表
    返回：
        int: 节点总数
    """
    count = 0
    for child in children:
        count += 1
        if 'children' in child and child['children']:
            count += _count_tree_items(child['children'])
    return count


async def get_activities_data(current_user: SysUser, automation_db: AsyncSession, main_db: AsyncSession, page: int, page_size: int, accessible_project_ids: Optional[List] = None):
    """
    获取当前用户的近期动态列表（含空间权限过滤）
    权限规则：PM 相关动态（需求/子需求/任务/缺陷）仅展示可访问项目空间范围内的数据；
              自动化执行记录属于独立体系，不受 PM 空间权限限制。
    Args:
        current_user: 当前登录用户
        automation_db: 自动化平台数据库会话
        main_db: 主数据库会话
        page: 当前页码
        page_size: 每页条数
        accessible_project_ids: 可访问项目ID列表（None=超管全量，[]=无任何权限，[...]=有限）
    Returns:
        分页动态数据字典
    """
    # 无任何可访问项目，直接返回空
    if accessible_project_ids is not None and len(accessible_project_ids) == 0:
        return {'items': [], 'total': 0}

    # 1. 自动化执行记录（独立体系，不受 PM 空间权限限制）
    stmt_exec = select(
        AutomationExecution,
        AutomationProject.product_package_names
    ).outerjoin(
        AutomationProject, AutomationExecution.project_id == AutomationProject.id
    ).where(
        AutomationExecution.executed_by == current_user.username
    ).order_by(desc(AutomationExecution.start_time))

    # 2. 当前用户创建/更新的需求（含空间权限过滤）
    stmt_req = select(PMRequirement, PMProject.project_name).outerjoin(
        PMProject, PMRequirement.project_id == PMProject.project_id
    ).where(
        or_(
            PMRequirement.create_by == current_user.username,
            PMRequirement.update_by == current_user.username
        )
    ).order_by(desc(PMRequirement.update_time))
    if accessible_project_ids is not None:
        stmt_req = stmt_req.where(PMRequirement.project_id.in_(accessible_project_ids))

    # 3. 当前用户创建/更新的任务（含空间权限过滤）
    Req = aliased(PMRequirement)
    SubReq = aliased(PMSubRequirement)
    ParentReq = aliased(PMRequirement)
    Proj = aliased(PMProject)

    stmt_task = select(
        PMTask,
        Proj.project_name
    ).outerjoin(
        Req, PMTask.requirement_id == Req.req_id
    ).outerjoin(
        SubReq, PMTask.sub_requirement_id == SubReq.sub_req_id
    ).outerjoin(
        ParentReq, SubReq.requirement_id == ParentReq.req_id
    ).outerjoin(
        Proj, func.coalesce(Req.project_id, ParentReq.project_id) == Proj.project_id
    ).where(
        or_(
            PMTask.create_by == current_user.username,
            PMTask.update_by == current_user.username
        )
    ).order_by(desc(PMTask.update_time))
    if accessible_project_ids is not None:
        stmt_task = stmt_task.where(
            or_(
                Req.project_id.in_(accessible_project_ids),
                ParentReq.project_id.in_(accessible_project_ids)
            )
        )

    # 4. 当前用户创建/更新的子需求（含空间权限过滤）
    stmt_sub = select(PMSubRequirement, PMProject.project_name).outerjoin(
        PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id
    ).outerjoin(
        PMProject, PMRequirement.project_id == PMProject.project_id
    ).where(
        or_(
            PMSubRequirement.create_by == current_user.username,
            PMSubRequirement.update_by == current_user.username
        )
    ).order_by(desc(PMSubRequirement.update_time))
    if accessible_project_ids is not None:
        stmt_sub = stmt_sub.where(PMRequirement.project_id.in_(accessible_project_ids))

    # 5. 自动化项目（独立体系，不受 PM 空间权限限制）
    stmt_auto_proj = select(AutomationProject).where(
        AutomationProject.created_by == current_user.username
    ).order_by(desc(AutomationProject.updated_at))

    # 6. 当前用户创建/更新的缺陷（含空间权限过滤）
    stmt_defect = select(PMDefect, PMProject.project_name).outerjoin(
        PMProject, PMDefect.project_id == PMProject.project_id
    ).where(
        or_(
            PMDefect.create_by == current_user.username,
            PMDefect.update_by == current_user.username
        )
    ).order_by(desc(PMDefect.update_time))
    if accessible_project_ids is not None:
        stmt_defect = stmt_defect.where(PMDefect.project_id.in_(accessible_project_ids))

    # Execute queries
    execs = (await automation_db.execute(stmt_exec.limit(50))).all()
    req_rows = (await main_db.execute(stmt_req.limit(50))).all()
    task_rows = (await main_db.execute(stmt_task.limit(50))).all()
    sub_rows = (await main_db.execute(stmt_sub.limit(50))).all()
    auto_projs = (await automation_db.execute(stmt_auto_proj.limit(50))).scalars().all()
    defect_rows = (await main_db.execute(stmt_defect.limit(50))).all()
    
    activities = []
    for e, package_names in execs:
        target_name = parse_list_string(e.process_name)
        project_name = parse_list_string(package_names) or '自动化项目'

        activities.append({
            'id': e.id,
            'time': e.start_time,
            'target_type': 'automation_project',
            'target_name': target_name,
            'project_name': project_name,
            'action': '执行了',
            'result': e.status,
            'content': f"执行了自动化测试: {target_name}",
            'status': e.status
        })
        
    for r, pname in req_rows:
        if r.create_by == current_user.username:
            activities.append({
                'id': r.req_id,
                'time': r.create_time,
                'target_type': 'requirement',
                'target_name': r.title,
                'project_name': pname,
                'action': '新建了',
                'result': r.status,
                'content': f"新建了需求: {r.title}",
                'status': r.status
            })
        if r.update_by == current_user.username and r.update_time and r.create_time and r.update_time > r.create_time + timedelta(seconds=1):
            activities.append({
                'id': r.req_id,
                'time': r.update_time,
                'target_type': 'requirement',
                'target_name': r.title,
                'project_name': pname,
                'action': '更新了',
                'result': r.status,
                'content': f"更新了需求: {r.title}",
                'status': r.status
            })

    for s, pname in sub_rows:
        if s.create_by == current_user.username:
            activities.append({
                'id': s.sub_req_id,
                'time': s.create_time,
                'target_type': 'sub_requirement',
                'target_name': s.title,
                'project_name': pname,
                'action': '新建了',
                'result': s.status,
                'content': f"新建了子需求: {s.title}",
                'status': s.status
            })
        if s.update_by == current_user.username and s.update_time and s.create_time and s.update_time > s.create_time + timedelta(seconds=1):
            activities.append({
                'id': s.sub_req_id,
                'time': s.update_time,
                'target_type': 'sub_requirement',
                'target_name': s.title,
                'project_name': pname,
                'action': '更新了',
                'result': s.status,
                'content': f"更新了子需求: {s.title}",
                'status': s.status
            })
        
    for t, pname in task_rows:
        if t.create_by == current_user.username:
            activities.append({
                'id': t.task_id,
                'requirement_id': t.requirement_id,
                'sub_requirement_id': t.sub_requirement_id,
                'time': t.create_time,
                'target_type': 'task',
                'target_name': t.title,
                'project_name': pname,
                'action': '新建了',
                'result': t.status,
                'content': f"新建了任务: {t.title}",
                'status': t.status
            })
        if t.update_by == current_user.username and t.update_time and t.create_time and t.update_time > t.create_time + timedelta(seconds=1):
            activities.append({
                'id': t.task_id,
                'requirement_id': t.requirement_id,
                'sub_requirement_id': t.sub_requirement_id,
                'time': t.update_time,
                'target_type': 'task',
                'target_name': t.title,
                'project_name': pname,
                'action': '更新了',
                'result': t.status,
                'content': f"更新了任务: {t.title}",
                'status': t.status
            })

    for p in auto_projs:
        status_val = p.des_status or p.status
        target_name = parse_list_string(p.process_name)
        project_name = parse_list_string(p.product_package_names)

        if p.created_at:
            activities.append({
                'id': p.id,
                'time': p.created_at,
                'target_type': 'automation_project',
                'target_name': target_name,
                'project_name': project_name,
                'action': '新建了',
                'result': status_val,
                'content': f"新建了自动化项目: {target_name}",
                'status': status_val
            })
        if p.updated_at and p.created_at and p.updated_at > p.created_at + timedelta(seconds=1):
             activities.append({
                'id': p.id,
                'time': p.updated_at,
                'target_type': 'automation_project',
                'target_name': target_name,
                'project_name': project_name,
                'action': '更新了',
                'result': status_val,
                'content': f"更新了自动化项目: {target_name}",
                'status': status_val
             })

    for d, pname in defect_rows:
        if d.create_by == current_user.username:
            activities.append({
                'id': d.defect_id,
                'time': d.create_time,
                'target_type': 'defect',
                'target_name': d.title,
                'project_name': pname,
                'action': '新建了',
                'result': d.status,
                'content': f"新建了缺陷: {d.title}",
                'status': d.status
            })
        if d.update_by == current_user.username and d.update_time and d.create_time and d.update_time > d.create_time + timedelta(seconds=1):
            activities.append({
                'id': d.defect_id,
                'time': d.update_time,
                'target_type': 'defect',
                'target_name': d.title,
                'project_name': pname,
                'action': '更新了',
                'result': d.status,
                'content': f"更新了缺陷: {d.title}",
                'status': d.status
            })
        
    # Sort
    activities.sort(key=lambda x: x['time'] or datetime.min, reverse=True)
    
    total = len(activities)
    start = (page - 1) * page_size
    end = start + page_size
    paged_items = activities[start:end]
    
    for i in paged_items:
        if isinstance(i.get('time'), datetime):
            i['time'] = i['time'].strftime('%Y-%m-%d %H:%M:%S')
            
    return {'items': paged_items, 'total': total}

async def get_followed_data(current_user, main_db, automation_db, page=1, page_size=10, target_type=None, accessible_project_ids: Optional[List] = None):
    """
    获取当前用户的关注列表（含空间权限过滤）
    权限规则：PM 类关注项（需求/子需求/任务/缺陷）须校验归属项目在可访问范围内；
              自动化项目属于独立体系，不受 PM 空间权限限制。
    Args:
        current_user: 当前登录用户
        main_db: 主数据库会话
        automation_db: 自动化平台数据库会话
        page: 当前页码
        page_size: 每页条数
        target_type: 关注类型过滤（可选）
        accessible_project_ids: 可访问项目ID列表（None=超管全量，[]=无权限，[...]=有限）
    Returns:
        分页关注数据字典
    """
    user_id = current_user.user_id

    # 构建可访问项目集合，O(1) 查询（None 代表超管全量无限制）
    accessible_set = None
    if accessible_project_ids is not None:
        accessible_set = set(accessible_project_ids)

    stmt = select(SysUserFollow).where(
        SysUserFollow.user_id == user_id
    )
    stmt_count = select(func.count()).where(SysUserFollow.user_id == user_id)

    if target_type:
        if target_type == 'requirement':
            stmt = stmt.where(SysUserFollow.target_type.in_(['requirement', 'sub_requirement']))
            stmt_count = stmt_count.where(SysUserFollow.target_type.in_(['requirement', 'sub_requirement']))
        else:
            stmt = stmt.where(SysUserFollow.target_type == target_type)
            stmt_count = stmt_count.where(SysUserFollow.target_type == target_type)

    stmt = stmt.order_by(desc(SysUserFollow.create_time))

    total = (await main_db.execute(stmt_count)).scalar() or 0

    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    follows = (await main_db.execute(stmt)).scalars().all()

    items = []
    for f in follows:
        item = {
            'follow_id': f.follow_id,
            'target_id': f.target_id,
            'target_type': f.target_type,
            'follow_time': f.create_time.strftime('%Y-%m-%d %H:%M:%S') if f.create_time else None
        }

        if f.target_type == 'requirement':
            res = (await main_db.execute(
                select(PMRequirement).where(PMRequirement.req_id == f.target_id)
            )).scalar_one_or_none()
            if res:
                # 空间权限过滤：需求所在项目须在可访问范围内
                if accessible_set is not None and res.project_id not in accessible_set:
                    continue
                item['title'] = res.title
                item['status'] = res.status
                item['priority'] = res.priority
                item['code'] = res.req_code
                item['type_label'] = '需求'

        elif f.target_type == 'sub_requirement':
            # 同时获取子需求及其父需求的 project_id，用于空间权限校验
            sub_row = (await main_db.execute(
                select(PMSubRequirement, PMRequirement.project_id.label('project_id'))
                .outerjoin(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)
                .where(PMSubRequirement.sub_req_id == f.target_id)
            )).one_or_none()
            if sub_row:
                res, proj_id = sub_row
                # 空间权限过滤：通过父需求的 project_id 校验
                if accessible_set is not None and proj_id not in accessible_set:
                    continue
                item['title'] = res.title
                item['status'] = res.status
                item['priority'] = res.priority
                item['code'] = res.sub_req_code
                item['type_label'] = '子需求'

        elif f.target_type == 'task':
            res = (await main_db.execute(
                select(PMTask).where(PMTask.task_id == f.target_id)
            )).scalar_one_or_none()
            if res:
                # 空间权限过滤：向上追溯任务所属项目ID
                if accessible_set is not None:
                    task_project_id = None
                    if res.requirement_id:
                        # 直接关联需求 → 从需求取 project_id
                        task_project_id = (await main_db.execute(
                            select(PMRequirement.project_id).where(
                                PMRequirement.req_id == res.requirement_id
                            )
                        )).scalar_one_or_none()
                    elif res.sub_requirement_id:
                        # 通过子需求 → 父需求取 project_id
                        task_project_id = (await main_db.execute(
                            select(PMRequirement.project_id)
                            .join(PMSubRequirement, PMRequirement.req_id == PMSubRequirement.requirement_id)
                            .where(PMSubRequirement.sub_req_id == res.sub_requirement_id)
                        )).scalar_one_or_none()
                    if task_project_id not in accessible_set:
                        continue
                item['title'] = res.title
                item['status'] = res.status
                item['priority'] = res.priority
                item['code'] = res.task_code
                item['type_label'] = '任务'
                item['requirement_id'] = res.requirement_id
                item['sub_requirement_id'] = res.sub_requirement_id

        elif f.target_type == 'defect':
            res = (await main_db.execute(
                select(PMDefect).where(PMDefect.defect_id == f.target_id)
            )).scalar_one_or_none()
            if res:
                # 空间权限过滤：缺陷直接关联 project_id
                if accessible_set is not None and res.project_id not in accessible_set:
                    continue
                item['title'] = res.title
                item['status'] = res.status
                item['priority'] = res.priority
                item['code'] = res.defect_code
                item['type_label'] = '缺陷'

        elif f.target_type == 'automation_project':
            # 自动化项目属于独立体系，不受 PM 空间权限限制，直接展示
            res = (await automation_db.execute(
                select(AutomationProject).where(AutomationProject.id == f.target_id)
            )).scalar_one_or_none()
            if res:
                item['title'] = parse_list_string(res.process_name)
                item['status'] = res.status
                item['priority'] = 'Normal'
                item['code'] = str(res.id)
                item['type_label'] = '自动化项目'

        if 'title' in item:  # 仅当目标数据仍存在时才加入列表
            items.append(item)

    return {'items': items, 'total': total}
