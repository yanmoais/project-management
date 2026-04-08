from fastapi import APIRouter, Depends, HTTPException, Body
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, desc, func, or_, and_
from typing import List, Optional
from datetime import datetime
import io
import csv

from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user, is_super_admin
from backend_fastapi.core.utils import serialize_ids_field, sync_ids_to_single
from backend_fastapi.models.sys_models import SysUser, SysUserFollow
from backend_fastapi.models.pm_models import PMRequirement, PMModule, PMProject, PMTask, PMSubRequirement
from backend_fastapi.models.workflow_models import WfBranchExecutionState, WfEntityWorkflowState
from backend_fastapi.models.release_models import PMReleasePlan, PMReleaseRequirement
from backend_fastapi.routes.RequirementMgt.schemas import (
    RequirementCreate, RequirementUpdate, RequirementResponse,
    ModuleCreate, ModuleResponse,
    TaskCreate, TaskUpdate, TaskResponse,
    SubRequirementCreate, SubRequirementUpdate, SubRequirementResponse
)
from backend_fastapi.services.automation_service import AutomationService
from backend_fastapi.utils.user_utils import enrich_usernames_with_nicknames
from backend_fastapi.utils.space_permission_utils import calc_accessible_project_ids

from backend_fastapi.models.sys_dict_models import SysDictType, SysDictData
from backend_fastapi.core.constants import REQUIREMENT_STATUS_PROGRESS_MAP
from backend_fastapi.core.utils import fix_last_comment_time
from backend_fastapi.services.workflow_role_service import WorkflowRoleService

import json
import logging
from redis import asyncio as aioredis
from backend_fastapi.core.config import settings

logger = logging.getLogger(__name__)

# Redis connection
redis = aioredis.from_url(settings.REDIS_URL, decode_responses=True)

router = APIRouter(tags=["需求管理"])

# --- 需求管理接口 ---

@router.post("/follow/{req_id}", response_model=dict)
async def toggle_follow_requirement(
    req_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    切换关注状态 (关注/取消关注)
    """
    # Check if already followed in SysUserFollow
    stmt = select(SysUserFollow).where(
        SysUserFollow.user_id == current_user.user_id,
        SysUserFollow.target_id == req_id,
        SysUserFollow.target_type == 'requirement'
    )
    result = await db.execute(stmt)
    follow = result.scalar_one_or_none()
    
    if follow:
        # Unfollow
        await db.delete(follow)
        await db.commit()
        return {'code': 200, 'msg': '取消关注成功', 'data': {'is_followed': False}}
    else:
        # Follow
        # Verify requirement exists first
        req_stmt = select(PMRequirement).where(PMRequirement.req_id == req_id)
        req_result = await db.execute(req_stmt)
        if not req_result.scalar_one_or_none():
             return {'code': 404, 'msg': '需求不存在', 'data': None}
             
        new_follow = SysUserFollow(
            user_id=current_user.user_id,
            target_id=req_id,
            target_type='requirement'
        )
        db.add(new_follow)
        await db.commit()
        return {'code': 200, 'msg': '关注成功', 'data': {'is_followed': True}}

@router.post("/sub_requirements/follow/{sub_req_id}", response_model=dict)
async def toggle_follow_sub_requirement(
    sub_req_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    切换关注子需求状态 (关注/取消关注)
    """
    # Check if already followed in SysUserFollow
    stmt = select(SysUserFollow).where(
        SysUserFollow.user_id == current_user.user_id,
        SysUserFollow.target_id == sub_req_id,
        SysUserFollow.target_type == 'sub_requirement'
    )
    result = await db.execute(stmt)
    follow = result.scalar_one_or_none()
    
    if follow:
        # Unfollow
        await db.delete(follow)
        await db.commit()
        return {'code': 200, 'msg': '取消关注成功', 'data': {'is_followed': False}}
    else:
        # Follow
        # Verify sub-requirement exists first
        sub_req_stmt = select(PMSubRequirement).where(PMSubRequirement.sub_req_id == sub_req_id)
        sub_req_result = await db.execute(sub_req_stmt)
        if not sub_req_result.scalar_one_or_none():
             return {'code': 404, 'msg': '子需求不存在', 'data': None}
             
        new_follow = SysUserFollow(
            user_id=current_user.user_id,
            target_id=sub_req_id,
            target_type='sub_requirement'
        )
        db.add(new_follow)
        await db.commit()
        return {'code': 200, 'msg': '关注成功', 'data': {'is_followed': True}}

@router.get("/search", response_model=List[dict])
async def search_requirements(
    query: str,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    搜索需求和子需求（含空间权限过滤）
    权限规则：仅返回用户可访问项目空间范围内的需求/子需求
    Args:
        query: 搜索关键词（标题或编号）
    Returns:
        匹配的需求列表（最多20条）
    """
    if not query:
        return []

    # 计算当前用户可访问的项目ID范围（None=超管全量，[]=无权限，[...]=有限）
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)
    # 无任何可访问项目，提前返回空
    if accessible_project_ids is not None and not accessible_project_ids:
        return []

    results = []
    seen_ids = set()

    # 1. 搜索父需求（含空间权限过滤）
    stmt_req = select(PMRequirement).where(
        or_(
            PMRequirement.title.like(f"%{query}%"),
            PMRequirement.req_code.like(f"%{query}%")
        )
    ).where(PMRequirement.del_flag == 0)
    if accessible_project_ids is not None:
        stmt_req = stmt_req.where(PMRequirement.project_id.in_(accessible_project_ids))
    stmt_req = stmt_req.limit(20)

    res_req = await db.execute(stmt_req)
    reqs = res_req.scalars().all()

    for r in reqs:
        if r.req_id not in seen_ids:
            results.append({
                "req_id": r.req_id,
                "req_code": r.req_code,
                "title": r.title
            })
            seen_ids.add(r.req_id)

    # 2. 搜索子需求（通过父需求关联项目，同样受空间权限过滤）
    stmt_sub = select(PMSubRequirement, PMRequirement).join(
        PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id
    ).where(
        or_(
            PMSubRequirement.title.like(f"%{query}%"),
            PMSubRequirement.sub_req_code.like(f"%{query}%")
        )
    ).where(PMSubRequirement.del_flag == 0)
    if accessible_project_ids is not None:
        stmt_sub = stmt_sub.where(PMRequirement.project_id.in_(accessible_project_ids))
    stmt_sub = stmt_sub.limit(20)

    res_sub = await db.execute(stmt_sub)
    subs = res_sub.all()

    for sub, parent in subs:
        if parent.req_id not in seen_ids:
            results.append({
                "req_id": parent.req_id,
                "req_code": parent.req_code,
                "title": f"{parent.title} (包含子需求: {sub.title})"
            })
            seen_ids.add(parent.req_id)

    return results

@router.get("/list", response_model=None)
async def get_requirement_list(
    project_id: Optional[int] = None,
    module_id: Optional[int] = None,
    search_term: Optional[str] = None,
    req_id: Optional[int] = None,
    type: Optional[str] = None,
    status: Optional[str] = None,
    filter_status: Optional[str] = None,  # 特殊状态筛选：active, pending, completed, delayed
    priority: Optional[str] = None,
    assignee_id: Optional[str] = None,  # 支持逗号分隔的多个负责人ID，如 "1,2,3"
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    is_followed: Optional[bool] = False,
    is_recent: Optional[bool] = False,  # 预留
    only_parents: Optional[bool] = False,
    export: Optional[bool] = False,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取需求列表（含项目空间权限过滤）
    权限规则：
      - 超级管理员：全量可见（不受空间限制）
      - 普通用户：仅可见其通过项目空间（个人成员/部门授权/空间创建者）有权访问的项目下的需求
    完整权限链路：项目空间 → 归属项目（pm_project.space_id）→ 需求（pm_requirement.project_id）
    """
    # ----------------------------------------------------------------
    # 第一步：计算可访问项目范围（权限链路：项目空间 → 项目）
    # ----------------------------------------------------------------
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # 无任何可访问项目，立即返回空结果（避免空 IN 子句的 SQL 异常）
    if accessible_project_ids is not None and not accessible_project_ids:
        return {
            'code': 200,
            'msg': 'success',
            'data': {'items': [], 'total': 0, 'page': page, 'page_size': page_size}
        }

    # ----------------------------------------------------------------
    # 第二步：构建基础查询（含项目范围限制）
    # ----------------------------------------------------------------
    stmt = select(PMRequirement).where(PMRequirement.del_flag == 0)

    # 基础筛选（指定项目 / 全局上下文）
    if project_id:
        # 指定了项目：校验该项目是否在可访问范围内
        if accessible_project_ids is not None and project_id not in accessible_project_ids:
            # 无权访问该项目，返回空结果（不报 403，保持前端一致体验）
            return {
                'code': 200,
                'msg': 'success',
                'data': {'items': [], 'total': 0, 'page': page, 'page_size': page_size}
            }
        stmt = stmt.where(PMRequirement.project_id == project_id)
    else:
        # 未指定项目：按可访问项目范围全局过滤
        if accessible_project_ids is not None:
            stmt = stmt.where(PMRequirement.project_id.in_(accessible_project_ids))
    if module_id:
        stmt = stmt.where(PMRequirement.module_id == module_id)
    
    # 日期筛选 (暂定仅作用于父需求，如需混合筛选可移至下方 mixed 逻辑)
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            stmt = stmt.where(PMRequirement.start_date >= start_dt)
        except ValueError:
            pass
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            stmt = stmt.where(PMRequirement.start_date <= end_dt)
        except ValueError:
            pass

    # 混合筛选逻辑: (Parent Match) OR (EXISTS Child Match)
    parent_mixed = []
    child_mixed = []

    if type:
        if type == 'unclassified':
             parent_mixed.append(or_(PMRequirement.type.not_in(['product', 'tech', 'bug']), PMRequirement.type == None))
             child_mixed.append(or_(PMSubRequirement.type.not_in(['product', 'tech', 'bug']), PMSubRequirement.type == None))
        else:
            # 支持逗号分隔的多值筛选，如 type="product,tech"
            type_list = [t.strip() for t in type.split(',') if t.strip()]
            if len(type_list) > 1:
                parent_mixed.append(PMRequirement.type.in_(type_list))
                child_mixed.append(PMSubRequirement.type.in_(type_list))
            else:
                parent_mixed.append(PMRequirement.type == type_list[0])
                child_mixed.append(PMSubRequirement.type == type_list[0])
            
    if status:
        # 支持逗号分隔的多值筛选
        status_list = [s.strip() for s in status.split(',') if s.strip()]
        if len(status_list) > 1:
            parent_mixed.append(PMRequirement.status.in_(status_list))
            child_mixed.append(PMSubRequirement.status.in_(status_list))
        else:
            parent_mixed.append(PMRequirement.status == status_list[0])
            child_mixed.append(PMSubRequirement.status == status_list[0])
        
    if filter_status:
        if filter_status == 'active':
            parent_mixed.append(PMRequirement.status.notin_(['completed', 'closed', 'suspended']))
            child_mixed.append(PMSubRequirement.status.notin_(['online', 'accepting','testing']))
        elif filter_status == 'pending':
            parent_mixed.append(PMRequirement.status == 'draft')
            child_mixed.append(PMSubRequirement.status == 'not_started')
        elif filter_status == 'completed':
            parent_mixed.append(PMRequirement.status.in_(['completed', 'closed', 'Completed']))
            child_mixed.append(PMSubRequirement.status.in_(['online']))
        elif filter_status == 'delayed':
            parent_mixed.append(PMRequirement.end_date.isnot(None))
            parent_mixed.append(
                or_(
                    and_(PMRequirement.completed_at.isnot(None), func.date(PMRequirement.completed_at) > PMRequirement.end_date),
                    and_(PMRequirement.completed_at.is_(None), func.current_date() > PMRequirement.end_date)
                )
            )
            child_mixed.append(PMSubRequirement.end_date.isnot(None))
            child_mixed.append(
                or_(
                    and_(PMSubRequirement.completed_at.isnot(None), func.date(PMSubRequirement.completed_at) > PMSubRequirement.end_date),
                    and_(PMSubRequirement.completed_at.is_(None), func.current_date() > PMSubRequirement.end_date)
                )
            )
        
    if priority:
        # 支持逗号分隔的多值筛选
        priority_list = [p.strip() for p in priority.split(',') if p.strip()]
        if len(priority_list) > 1:
            parent_mixed.append(PMRequirement.priority.in_(priority_list))
            child_mixed.append(PMSubRequirement.priority.in_(priority_list))
        else:
            parent_mixed.append(PMRequirement.priority == priority_list[0])
            child_mixed.append(PMSubRequirement.priority == priority_list[0])
        
    if assignee_id:
        # 支持逗号分隔的多值筛选，如 assignee_id="1,2,3"
        assignee_id_list = [int(a.strip()) for a in str(assignee_id).split(',') if a.strip().isdigit()]
        if len(assignee_id_list) > 1:
            parent_mixed.append(PMRequirement.assignee_id.in_(assignee_id_list))
            child_mixed.append(PMSubRequirement.assignee_id.in_(assignee_id_list))
        elif len(assignee_id_list) == 1:
            parent_mixed.append(PMRequirement.assignee_id == assignee_id_list[0])
            child_mixed.append(PMSubRequirement.assignee_id == assignee_id_list[0])
    
    if search_term:
        term = f"%{search_term}%"
        parent_mixed.append(or_(PMRequirement.title.like(term), PMRequirement.req_code.like(term)))
        child_mixed.append(or_(PMSubRequirement.title.like(term), PMSubRequirement.sub_req_code.like(term)))
    
    if req_id:
        parent_mixed.append(PMRequirement.req_id == req_id)
        child_mixed.append(PMSubRequirement.requirement_id == req_id)

    # 应用混合筛选
    if parent_mixed or child_mixed:
        # 如果只有一边有条件(理论上同步添加)，保持健壮性
        parent_cond = and_(*parent_mixed) if parent_mixed else True
        
        # 只有当有子需求相关的筛选条件时，才进行 EXISTS 查询
        if child_mixed:
            child_exists = select(1).where(
                PMSubRequirement.requirement_id == PMRequirement.req_id,
                PMSubRequirement.del_flag == 0,
                and_(*child_mixed)
            ).exists()
            
            stmt = stmt.where(or_(parent_cond, child_exists))
        else:
            stmt = stmt.where(parent_cond)
    
    # --- 核心修改：计算每个需求的进度 (进度 = (子需求进度总和 + 子任务进度总和) / (子需求数 + 子任务数)) ---
    # 尝试从 Redis 缓存获取状态映射
    status_map = {}
    redis_key = "sys:dict:requirement_status_progress"
    
    try:
        cached_map = await redis.get(redis_key)
        if cached_map:
            status_map = json.loads(cached_map)
    except Exception as e:
        print(f"Failed to read from Redis: {e}")

    # 如果缓存未命中，尝试从数据库字典获取
    if not status_map:
        try:
            # 获取 dict_id
            type_stmt = select(SysDictType).where(SysDictType.dict_type == 'requirement_status_progress')
            type_res = await db.execute(type_stmt)
            dict_type = type_res.scalar_one_or_none()
            
            if dict_type:
                data_stmt = select(SysDictData).where(SysDictData.dict_id == dict_type.dict_id, SysDictData.status == 1)
                data_res = await db.execute(data_stmt)
                dict_data = data_res.scalars().all()
                
                for d in dict_data:
                    # Value is string in DB, convert to int
                    try:
                        status_map[d.dict_label] = int(d.dict_value)
                    except:
                        pass
                
                # 写入 Redis 缓存 (过期时间 1 小时)
                if status_map:
                    try:
                        await redis.set(redis_key, json.dumps(status_map), ex=3600)
                    except Exception as e:
                        print(f"Failed to write to Redis: {e}")
        except Exception as e:
            print(f"Failed to load status map from DB: {e}")
        
    # 如果数据库也没数据，回退到常量文件
    if not status_map:
        status_map = REQUIREMENT_STATUS_PROGRESS_MAP

    if is_followed:
        stmt = stmt.join(
            SysUserFollow, 
            (SysUserFollow.target_id == PMRequirement.req_id) & (SysUserFollow.target_type == 'requirement')
        ).where(SysUserFollow.user_id == current_user.user_id)
    
    if only_parents:
        stmt = stmt.where(PMRequirement.parent_id == None)
            
    # search_term 和 req_id 已在上方混合逻辑中处理，此处移除重复处理
     
    # Export logic
    if export:
        stmt = stmt.order_by(desc(PMRequirement.create_time))
        result = await db.execute(stmt)
        requirements = result.scalars().all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', '标题', '类型', '状态', '优先级', '创建人', '创建时间'])
        for r in requirements:
            writer.writerow([
                r.req_code, 
                r.title, 
                r.type, 
                r.status, 
                r.priority, 
                r.create_by, 
                r.create_time.strftime('%Y-%m-%d %H:%M:%S') if r.create_time else ''
            ])
            
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment;filename=requirements.csv"}
        )

    # Pagination
    # Count total first
    # 注意：如果是 is_followed 模式，total 的计算需要包含子需求，这里的 count 只计算了父需求。
    # 但由于分页逻辑比较复杂，混合列表的分页很难做准确。
    # 鉴于“我的关注”通常数量不多，我们可以先获取所有关注项，然后在内存分页。
    # 或者，我们接受 total 只显示父需求数量的瑕疵（或者稍微修正一下）。
    
    # 考虑到用户体验，如果 is_followed=True，我们禁用数据库分页，改用内存分页。
    
    if is_followed:
        # 获取所有符合条件的父需求 (不分页)
        stmt = stmt.distinct().order_by(desc(PMRequirement.create_time))
        result = await db.execute(stmt)
        requirements = result.scalars().all()
        
        # 获取所有符合条件的子需求
        sub_stmt = select(PMSubRequirement, PMRequirement.project_id).join(
            PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id
        ).join(
            SysUserFollow,
            (SysUserFollow.target_id == PMSubRequirement.sub_req_id) & (SysUserFollow.target_type == 'sub_requirement')
        ).where(
            SysUserFollow.user_id == current_user.user_id,
            PMSubRequirement.del_flag == 0
        )
        
        if search_term:
             sub_stmt = sub_stmt.where(or_(
                PMSubRequirement.title.like(f"%{search_term}%"),
                PMSubRequirement.sub_req_code.like(f"%{search_term}%")
            ))
            
        # Apply filters to sub_stmt
        if type:
            if type == 'unclassified':
                 sub_stmt = sub_stmt.where(or_(
                     PMSubRequirement.type.not_in(['product', 'tech', 'bug']),
                     PMSubRequirement.type == None
                 ))
            else:
                sub_stmt = sub_stmt.where(PMSubRequirement.type == type)
        
        if status:
            sub_stmt = sub_stmt.where(PMSubRequirement.status == status)
            
        if filter_status:
            if filter_status == 'active':
                sub_stmt = sub_stmt.where(PMSubRequirement.status.notin_(['online', 'not_started']))
            elif filter_status == 'pending':
                sub_stmt = sub_stmt.where(PMSubRequirement.status == 'not_started')
            elif filter_status == 'completed':
                sub_stmt = sub_stmt.where(PMSubRequirement.status.in_(['online']))
            elif filter_status == 'delayed':
                sub_stmt = sub_stmt.where(PMSubRequirement.end_date.isnot(None)).where(
                    or_(
                        and_(PMSubRequirement.completed_at.isnot(None), func.date(PMSubRequirement.completed_at) > PMSubRequirement.end_date),
                        and_(PMSubRequirement.completed_at.is_(None), func.current_date() > PMSubRequirement.end_date)
                    )
                )
            
        if priority:
            sub_stmt = sub_stmt.where(PMSubRequirement.priority == priority)
            
        if assignee_id:
            sub_stmt = sub_stmt.where(PMSubRequirement.assignee_id == assignee_id)
            
        if project_id:
            # 注意：PMRequirement 已经 JOIN 进来
            sub_stmt = sub_stmt.where(PMRequirement.project_id == project_id)

        if module_id:
            sub_stmt = sub_stmt.where(PMRequirement.module_id == module_id)

        # 空间权限过滤：通过父需求的 project_id 限制子需求范围
        # 此处的 accessible_project_ids 已在函数入口处计算，project_id 指定时已校验
        if accessible_project_ids is not None and not project_id:
            sub_stmt = sub_stmt.where(PMRequirement.project_id.in_(accessible_project_ids))
            
        sub_stmt = sub_stmt.distinct()
        sub_result = await db.execute(sub_stmt)
        sub_req_data = sub_result.all() # list of (PMSubRequirement, project_id)
        
        # 构建混合列表
        req_map = {}
        items = []
        
        # 1. 处理父需求
        for r in requirements:
            item = r.to_dict()
            item['is_followed'] = True
            item['children'] = [] # 初始化 children 为空，确保只包含关注的子需求
            req_map[r.req_id] = item
            items.append(item)
            
        # 2. 处理子需求
        for sub_req, project_id in sub_req_data:
            sub_item = sub_req.to_dict()
            # 适配前端字段
            sub_item['req_id'] = f"sub_{sub_req.sub_req_id}" # 使用字符串ID避免冲突
            sub_item['original_req_id'] = sub_req.sub_req_id
            sub_item['req_code'] = sub_req.sub_req_code
            sub_item['is_sub'] = True
            sub_item['parent_id'] = sub_req.requirement_id
            sub_item['children'] = []
            sub_item['is_followed'] = True
            sub_item['project_id'] = project_id
            
            # 逻辑判断：如果父需求在列表中，加入 children；否则作为独立项
            if sub_req.requirement_id in req_map:
                req_map[sub_req.requirement_id]['children'].append(sub_item)
            else:
                 # 如果父需求不在列表中（只关注了子需求），则作为顶级项展示
                 # 为了避免前端表格缩进（前端根据 parent_id 判断缩进），我们将 parent_id 设为 None
                 # 但保留 real_parent_id 供详情页使用
                 sub_item['real_parent_id'] = sub_req.requirement_id
                 sub_item['parent_id'] = None
                 items.append(sub_item)
        
        # 3. 内存分页
        total = len(items)
        start = (page - 1) * page_size
        end = start + page_size
        paged_items = items[start:end]
        
        # --- 针对 is_followed=True 的进度计算补丁 ---
        # 提取当前分页中的需求ID (is_sub=False)
        paged_req_ids = [i['req_id'] for i in paged_items if not i.get('is_sub')]
        
        if paged_req_ids:
            # 批量查询子需求
            sub_stmt_prog = select(PMSubRequirement).where(
                PMSubRequirement.requirement_id.in_(paged_req_ids),
                PMSubRequirement.del_flag == 0
            )
            sub_res_prog = await db.execute(sub_stmt_prog)
            all_sub_reqs_prog = sub_res_prog.scalars().all()
            
            # 批量查询子任务
            tasks_stmt_prog = select(PMTask).where(
                or_(
                    PMTask.requirement_id.in_(paged_req_ids),
                    PMTask.sub_requirement_id.in_([s.sub_req_id for s in all_sub_reqs_prog])
                ),
                PMTask.del_flag == 0
            )
            tasks_res_prog = await db.execute(tasks_stmt_prog)
            all_tasks_prog = tasks_res_prog.scalars().all()
            
            # 计算进度并更新 paged_items
            for item in paged_items:
                if item.get('is_sub'):
                    continue
                    
                rid = item['req_id']
                # 找出子项
                my_sub = [s for s in all_sub_reqs_prog if s.requirement_id == rid]
                my_sub_ids = [s.sub_req_id for s in my_sub]
                
                my_tasks_direct = [t for t in all_tasks_prog if t.requirement_id == rid]
                my_tasks_sub = [t for t in all_tasks_prog if t.sub_requirement_id in my_sub_ids]
                
                # 去重任务 (有些任务可能既有 requirement_id 又有 sub_requirement_id)
                my_tasks = {t.task_id: t for t in my_tasks_direct + my_tasks_sub}.values()
                
                all_subs = list(my_sub) + list(my_tasks)
                cnt = len(all_subs)
                
                if cnt > 0:
                    prog_sum = 0
                    for sub in all_subs:
                        p = getattr(sub, 'progress', None)
                        if p is not None:
                            prog_sum += p
                        else:
                            st = getattr(sub, 'status', 'not_started')
                            prog_sum += status_map.get(st, 0)
                    item['progress'] = round(prog_sum / cnt)
                else:
                    # 无子项，使用自身进度
                    st = item.get('status', 'not_started')
                    item['progress'] = status_map.get(st, 0)

        # ----------------------------------------------------------------
        # is_followed 路径：批量补充发版计划名称
        # ----------------------------------------------------------------
        # 收集当前分页所有父需求和子需求的 ID
        paged_req_ids_for_release = [i['req_id'] for i in paged_items if not i.get('is_sub')]
        paged_sub_req_ids_for_release = [i['original_req_id'] for i in paged_items if i.get('is_sub') and i.get('original_req_id')]

        # 父需求 -> 发版计划映射（仅取主版本关联，is_primary=1）
        followed_req_release_map: dict[int, list[str]] = {}
        if paged_req_ids_for_release:
            rr_f_stmt = (
                select(PMReleaseRequirement.req_id, PMReleasePlan.release_name)
                .join(PMReleasePlan, PMReleaseRequirement.release_id == PMReleasePlan.release_id)
                .where(
                    PMReleaseRequirement.req_id.in_(paged_req_ids_for_release),
                    PMReleaseRequirement.req_id.isnot(None),
                    PMReleaseRequirement.is_primary == 1,
                    PMReleasePlan.del_flag == 0
                )
            )
            rr_f_res = await db.execute(rr_f_stmt)
            for _req_id, _rname in rr_f_res.all():
                followed_req_release_map.setdefault(_req_id, []).append(_rname)

        # 子需求 -> 发版计划映射（仅取主版本关联，is_primary=1）
        followed_sub_release_map: dict[int, list[str]] = {}
        if paged_sub_req_ids_for_release:
            srr_f_stmt = (
                select(PMReleaseRequirement.sub_req_id, PMReleasePlan.release_name)
                .join(PMReleasePlan, PMReleaseRequirement.release_id == PMReleasePlan.release_id)
                .where(
                    PMReleaseRequirement.sub_req_id.in_(paged_sub_req_ids_for_release),
                    PMReleaseRequirement.sub_req_id.isnot(None),
                    PMReleaseRequirement.is_primary == 1,
                    PMReleasePlan.del_flag == 0
                )
            )
            srr_f_res = await db.execute(srr_f_stmt)
            for _sub_id, _rname in srr_f_res.all():
                followed_sub_release_map.setdefault(_sub_id, []).append(_rname)

        # 写入 release_names
        for item in paged_items:
            if item.get('is_sub'):
                orig_id = item.get('original_req_id')
                names = followed_sub_release_map.get(orig_id, [])
            else:
                names = followed_req_release_map.get(item.get('req_id'), [])
            item['release_names'] = '，'.join(names) if names else None

        return {
            'code': 200, 
            'msg': 'success', 
            'data': {
                'items': paged_items,
                'total': total,
                'page': page,
                'page_size': page_size
            }
        }

    # 标准分页逻辑 (非关注列表)
    count_stmt = select(func.count()).select_from(stmt.subquery())
    result_count = await db.execute(count_stmt)
    total = result_count.scalar()
    
    stmt = stmt.order_by(desc(PMRequirement.create_time))
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    
    result = await db.execute(stmt)
    requirements = result.scalars().all()
    
    # Check follow status for current page items
    followed_ids = set()
    req_ids = [r.req_id for r in requirements]
    if req_ids:
        follow_stmt = select(SysUserFollow.target_id).where(
            SysUserFollow.user_id == current_user.user_id,
            SysUserFollow.target_id.in_(req_ids),
            SysUserFollow.target_type == 'requirement'
        )
        follow_res = await db.execute(follow_stmt)
        followed_ids = set(follow_res.scalars().all())

    # --- 核心修改：计算每个需求的进度 (进度 = (子需求进度总和 + 子任务进度总和) / (子需求数 + 子任务数)) ---
    # 尝试从 Redis 缓存获取状态映射
    status_map = {}
    redis_key = "sys:dict:requirement_status_progress"
    
    try:
        cached_map = await redis.get(redis_key)
        if cached_map:
            status_map = json.loads(cached_map)
    except Exception as e:
        print(f"Failed to read from Redis: {e}")

    # 如果缓存未命中，尝试从数据库字典获取
    if not status_map:
        try:
            # 获取 dict_id
            type_stmt = select(SysDictType).where(SysDictType.dict_type == 'requirement_status_progress')
            type_res = await db.execute(type_stmt)
            dict_type = type_res.scalar_one_or_none()
            
            if dict_type:
                data_stmt = select(SysDictData).where(SysDictData.dict_id == dict_type.dict_id, SysDictData.status == 1)
                data_res = await db.execute(data_stmt)
                dict_data = data_res.scalars().all()
                
                for d in dict_data:
                    # Value is string in DB, convert to int
                    try:
                        status_map[d.dict_label] = int(d.dict_value)
                    except:
                        pass
                
                # 写入 Redis 缓存 (过期时间 1 小时)
                if status_map:
                    try:
                        await redis.set(redis_key, json.dumps(status_map), ex=3600)
                    except Exception as e:
                        print(f"Failed to write to Redis: {e}")
        except Exception as e:
            print(f"Failed to load status map from DB: {e}")
        
    # 如果数据库也没数据，回退到常量文件
    if not status_map:
        status_map = REQUIREMENT_STATUS_PROGRESS_MAP
    
    # 批量查询关联的子需求
    sub_reqs_stmt = select(PMSubRequirement).where(
        PMSubRequirement.requirement_id.in_(req_ids),
        PMSubRequirement.del_flag == 0
    )
    
    # Apply filters to sub_reqs_stmt (standard pagination)
    if type:
        if type == 'unclassified':
             sub_reqs_stmt = sub_reqs_stmt.where(or_(
                 PMSubRequirement.type.not_in(['product', 'tech', 'bug']),
                 PMSubRequirement.type == None
             ))
        else:
            sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.type == type)
            
    if status:
        sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.status == status)
        
    if filter_status:
        if filter_status == 'active':
            sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.status.notin_(['online', 'not_started']))
        elif filter_status == 'pending':
            sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.status == 'not_started')
        elif filter_status == 'completed':
            sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.status.in_(['online']))
        elif filter_status == 'delayed':
            sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.end_date.isnot(None)).where(
                or_(
                    and_(PMSubRequirement.completed_at.isnot(None), func.date(PMSubRequirement.completed_at) > PMSubRequirement.end_date),
                    and_(PMSubRequirement.completed_at.is_(None), func.current_date() > PMSubRequirement.end_date)
                )
            )
        
    if priority:
        sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.priority == priority)
        
    if assignee_id:
        sub_reqs_stmt = sub_reqs_stmt.where(PMSubRequirement.assignee_id == assignee_id)
        
    # 增加排序，确保子需求顺序正确
    sub_reqs_stmt = sub_reqs_stmt.order_by(PMSubRequirement.sort_order)
    sub_reqs_res = await db.execute(sub_reqs_stmt)
    all_sub_reqs = sub_reqs_res.scalars().all()
    
    # 批量查询关联的子任务 (直接关联父需求的，或关联子需求的)
    # 1. 直接关联父需求的任务
    tasks_stmt_direct = select(PMTask).where(
        PMTask.requirement_id.in_(req_ids),
        PMTask.del_flag == 0
    )
    tasks_direct_res = await db.execute(tasks_stmt_direct)
    all_tasks_direct = tasks_direct_res.scalars().all()
    
    # 2. 关联子需求的任务 (需要先拿到子需求ID列表)
    sub_req_ids = [s.sub_req_id for s in all_sub_reqs]
    all_tasks_sub = []
    if sub_req_ids:
        tasks_stmt_sub = select(PMTask).where(
            PMTask.sub_requirement_id.in_(sub_req_ids),
            PMTask.del_flag == 0
        )
        tasks_sub_res = await db.execute(tasks_stmt_sub)
        all_tasks_sub = tasks_sub_res.scalars().all()

    # 组装数据并计算进度
    final_items = []
    for r in requirements:
        item = r.to_dict()
        item['is_followed'] = r.req_id in followed_ids
        
        # 找出该需求下的所有子项
        my_sub_reqs = [s for s in all_sub_reqs if s.requirement_id == r.req_id]
        my_tasks_direct = [t for t in all_tasks_direct if t.requirement_id == r.req_id]
        
        # 找出该需求下子需求的子任务
        my_sub_req_ids = [s.sub_req_id for s in my_sub_reqs]
        my_tasks_sub = [t for t in all_tasks_sub if t.sub_requirement_id in my_sub_req_ids]
        
        all_my_items = my_sub_reqs + my_tasks_direct + my_tasks_sub
        total_count = len(all_my_items)
        
        # 构建 children 结构
        item['children'] = []
        for sub_req in my_sub_reqs:
            sub_item = sub_req.to_dict()
            sub_item['req_id'] = f"sub_{sub_req.sub_req_id}"
            sub_item['original_req_id'] = sub_req.sub_req_id
            sub_item['req_code'] = sub_req.sub_req_code
            sub_item['is_sub'] = True
            sub_item['parent_id'] = sub_req.requirement_id
            sub_item['children'] = []
            
            # Check follow status for sub-requirements if needed (optional optimization)
            # Currently frontend might assume parent follow implies child follow or separate
            # For now let's leave is_followed False for children unless we query it
            
            item['children'].append(sub_item)
            
        if total_count > 0:
            total_progress = 0
            for sub_item in all_my_items:
                # 优先使用 progress 字段 (如果模型中有)，否则使用 status 映射
                p = getattr(sub_item, 'progress', None)
                if p is not None:
                    total_progress += p
                else:
                    status = getattr(sub_item, 'status', 'not_started')
                    total_progress += status_map.get(status, 0)
            
            item['progress'] = round(total_progress / total_count)
        else:
            # 无子项，使用自身进度 (status 映射)
            item['progress'] = status_map.get(r.status, 0)
            
        final_items.append(item)
    
    # 统一映射用户昵称
    await enrich_usernames_with_nicknames(db, final_items)

    # ----------------------------------------------------------------
    # 批量查询发版计划名称，合并到每条需求/子需求数据中
    # 父需求：通过 pm_release_requirement.req_id 关联
    # 子需求：通过 pm_release_requirement.sub_req_id 关联
    # ----------------------------------------------------------------
    # 查询父需求对应的发版计划
    req_release_map: dict[int, list[str]] = {}
    if req_ids:
        rr_stmt = (
            select(PMReleaseRequirement.req_id, PMReleasePlan.release_name)
            .join(PMReleasePlan, PMReleaseRequirement.release_id == PMReleasePlan.release_id)
            .where(
                PMReleaseRequirement.req_id.in_(req_ids),
                PMReleaseRequirement.req_id.isnot(None),
                PMReleaseRequirement.is_primary == 1,
                PMReleasePlan.del_flag == 0
            )
        )
        rr_res = await db.execute(rr_stmt)
        for _req_id, _release_name in rr_res.all():
            req_release_map.setdefault(_req_id, []).append(_release_name)

    # 查询子需求对应的发版计划（仅取主版本关联，is_primary=1）
    sub_release_map: dict[int, list[str]] = {}
    if sub_req_ids:
        srr_stmt = (
            select(PMReleaseRequirement.sub_req_id, PMReleasePlan.release_name)
            .join(PMReleasePlan, PMReleaseRequirement.release_id == PMReleasePlan.release_id)
            .where(
                PMReleaseRequirement.sub_req_id.in_(sub_req_ids),
                PMReleaseRequirement.sub_req_id.isnot(None),
                PMReleaseRequirement.is_primary == 1,
                PMReleasePlan.del_flag == 0
            )
        )
        srr_res = await db.execute(srr_stmt)
        for _sub_req_id, _release_name in srr_res.all():
            sub_release_map.setdefault(_sub_req_id, []).append(_release_name)

    # 将 release_names 写入每条数据（父需求及其 children 子需求）
    for item in final_items:
        names = req_release_map.get(item.get('req_id'), [])
        item['release_names'] = '，'.join(names) if names else None
        
        # 处理评论的倒序
        if item.get('comments'):
            try:
                if isinstance(item['comments'], str):
                    comments_list = json.loads(item['comments'])
                else:
                    comments_list = item['comments']
                comments_list.sort(key=lambda x: x.get('create_time', ''), reverse=True)
                item['comments'] = json.dumps(comments_list, ensure_ascii=False)
            except Exception:
                pass
                
        for child in item.get('children', []):
            orig_id = child.get('original_req_id')
            child_names = sub_release_map.get(orig_id, [])
            child['release_names'] = '，'.join(child_names) if child_names else None
            
            # 处理子需求评论的倒序
            if child.get('comments'):
                try:
                    if isinstance(child['comments'], str):
                        child_comments_list = json.loads(child['comments'])
                    else:
                        child_comments_list = child['comments']
                    child_comments_list.sort(key=lambda x: x.get('create_time', ''), reverse=True)
                    child['comments'] = json.dumps(child_comments_list, ensure_ascii=False)
                except Exception:
                    pass

    # ----------------------------------------------------------------
    # 批量查询动态角色分配，合并到每条需求/子需求数据中
    # ----------------------------------------------------------------
    _role_svc = WorkflowRoleService()
    all_entity_ids = list(req_ids)
    sub_entity_ids = []
    for item in final_items:
        for child in item.get('children', []):
            orig_id = child.get('original_req_id')
            if orig_id:
                sub_entity_ids.append(orig_id)

    # 父需求的动态角色分配
    req_role_map = {}
    if all_entity_ids:
        req_role_map = await _role_svc.get_batch_entity_role_assignments(
            db, 'requirement', all_entity_ids
        )
    # 子需求的动态角色分配
    sub_role_map = {}
    if sub_entity_ids:
        sub_role_map = await _role_svc.get_batch_entity_role_assignments(
            db, 'sub_requirement', sub_entity_ids
        )

    # 将 dynamic_role_assignments 写入每条数据
    for item in final_items:
        item['dynamic_role_assignments'] = req_role_map.get(item.get('req_id'), {})
        for child in item.get('children', []):
            orig_id = child.get('original_req_id')
            child['dynamic_role_assignments'] = sub_role_map.get(orig_id, {})

    return {
        'code': 200, 
        'msg': 'success', 
        'data': {
            'items': final_items,
            'total': total,
            'page': page,
            'page_size': page_size
        }
    }

@router.post("/create", response_model=dict)
async def create_requirement(
    req_in: RequirementCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建需求
    """
    try:
        # 处理模块即时创建
        final_module_id = None
        if req_in.module_id is not None:
            if isinstance(req_in.module_id, int):
                final_module_id = req_in.module_id
            elif isinstance(req_in.module_id, str):
                if req_in.module_id.isdigit():
                    final_module_id = int(req_in.module_id)
                else:
                    # 尝试查找是否存在同名模块
                    stmt = select(PMModule).where(
                        PMModule.module_name == req_in.module_id,
                        PMModule.project_id == req_in.project_id
                    )
                    result = await db.execute(stmt)
                    existing_module = result.scalar_one_or_none()
                    
                    if existing_module:
                        final_module_id = existing_module.module_id
                    else:
                        # 创建新模块
                        new_module = PMModule(
                            module_name=req_in.module_id,
                            project_id=req_in.project_id,
                            description=f"Auto created for requirement",
                            create_by=current_user.username
                        )
                        db.add(new_module)
                        await db.flush() # 获取 ID 但不提交事务
                        final_module_id = new_module.module_id

        new_req = PMRequirement(
            title=req_in.title,
            type=req_in.type,
            priority=req_in.priority,
            status=req_in.status,
            project_id=req_in.project_id,
            module_id=final_module_id,
            parent_id=req_in.parent_id,
            assignee_id=req_in.assignee_id,
            developer_id=req_in.developer_id,
            tester_id=req_in.tester_id,
            accepter_id=req_in.accepter_id,
            start_date=req_in.start_date,
            end_date=req_in.end_date,
            description=req_in.description,
            iteration_id=req_in.iteration_id,
            risk_level=req_in.risk_level,
            tags=req_in.tags,
            attachments=req_in.attachments,
            comments=req_in.comments,
            create_by=current_user.username
        )
        db.add(new_req)
        await db.commit()
        await db.refresh(new_req)
        
        # 生成 req_code
        stmt = select(PMRequirement.req_code).order_by(desc(PMRequirement.req_code)).limit(1)
        result = await db.execute(stmt)
        last_req_code = result.scalar_one_or_none()
        
        if last_req_code and last_req_code.isdigit():
            new_req.req_code = str(int(last_req_code) + 1)
        else:
            new_req.req_code = "100000001"
            
        db.add(new_req)
        await db.commit()
        await db.refresh(new_req)
        
        # 触发自动化助手 - 需求分配事件
        if new_req.assignee_id:
            await AutomationService.trigger_event(
                'requirement:assign',
                {'requirement_id': new_req.req_id, 'assignee_id': new_req.assignee_id, 'trigger': 'requirement_create'},
                db,
                current_user.nickname or current_user.username
            )
        else:
             await AutomationService.trigger_event(
                'requirement:update',
                {'requirement_id': new_req.req_id, 'trigger': 'requirement_create'},
                db,
                current_user.nickname or current_user.username
            )
        
        return {'code': 200, 'msg': 'success', 'data': new_req.to_dict()}
    except Exception as e:
        import traceback
        print(f"Error creating requirement: {e}\n{traceback.format_exc()}")
        return {'code': 500, 'msg': f"Server Error: {str(e)}", 'data': None}


@router.put("/update", response_model=dict)
async def update_requirement(
    req_in: RequirementUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新需求
    """
    stmt = select(PMRequirement).where(PMRequirement.req_id == req_in.req_id)
    result = await db.execute(stmt)
    req = result.scalar_one_or_none()
    
    if not req:
        return {'code': 404, 'msg': '需求不存在', 'data': None}
        
    update_data = req_in.dict(exclude_unset=True)
    if 'req_id' in update_data:
        del update_data['req_id']
        
    # 修复评论时间为北京时间
    if 'comments' in update_data:
        update_data['comments'] = fix_last_comment_time(update_data['comments'])
        
    # 如果状态变更为 completed 或 online，更新 completed_at
    if update_data.get('status') in ['completed', 'online']:
        update_data['completed_at'] = datetime.now()
    elif update_data.get('status') and update_data.get('status') not in ['completed', 'online']:
        # 如果状态变为非完成态，清除实际完成时间
        update_data['completed_at'] = None
        
    # 实际开始时间：父需求从「草稿/待内审」扭转到「待开发评审」及之后的状态时自动落值
    # 兼容只有父需求（无子需求拆分）的场景
    if update_data.get('status'):
        old_status = req.status
        new_status = update_data['status']
        pre_start_statuses = ['draft', 'pending']  # 尚未真正启动的状态
        if old_status in pre_start_statuses and new_status not in pre_start_statuses and not req.started_at:
            update_data['started_at'] = datetime.now()
        elif new_status in pre_start_statuses:
            update_data['started_at'] = None
        
    update_data['update_by'] = current_user.username

    # 多选人员字段处理：_ids → JSON 序列化，同步首个值到 _id
    _MULTI_PERSON_FIELDS = {
        'assignee_ids': 'assignee_id',
        'developer_ids': 'developer_id',
        'tester_ids': 'tester_id',
        'accepter_ids': 'accepter_id',
    }
    for ids_field, id_field in _MULTI_PERSON_FIELDS.items():
        if ids_field in update_data:
            update_data[ids_field] = serialize_ids_field(update_data[ids_field])
            update_data[id_field] = sync_ids_to_single(update_data.get(ids_field))
    
    # 检测成员字段变更（转单场景）
    member_fields = {'assignee_id': '负责人', 'developer_id': '开发人员', 'tester_id': '测试人员'}
    changed_members = {}
    for field, label in member_fields.items():
        if field in update_data and update_data[field] != getattr(req, field):
            changed_members[field] = {
                'label': label,
                'old': getattr(req, field),
                'new': update_data[field],
            }
    transfer_remark = update_data.pop('transfer_remark', None)
    
    # 检查状态变更并触发工作流流转
    new_status = update_data.get('status')
    if new_status and new_status != req.status:
        try:
            from backend_fastapi.models.workflow_models import WfEntityWorkflowState, WfWorkflowNode
            from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService
            from backend_fastapi.services.workflow_engine_service import WorkflowEngineService
            
            # 查询是否绑定工作流
            state_stmt = select(WfEntityWorkflowState).where(
                WfEntityWorkflowState.entity_type == 'requirement',
                WfEntityWorkflowState.entity_id == req.req_id,
                WfEntityWorkflowState.del_flag == 0,
            )
            state = (await db.execute(state_stmt)).scalar_one_or_none()
            
            # 如果未绑定工作流，尝试自动初始化
            if not state:
                logger.info(f"[状态直改] 需求#{req.req_id} 未绑定工作流，尝试自动初始化")
                _engine_svc = WorkflowEngineService()
                wf_def = await _engine_svc.resolve_workflow_for_entity(
                    db, entity_type='requirement', project_id=req.project_id
                )
                if wf_def:
                    _wf_transition = WorkflowTransitionService()
                    init_result = await _wf_transition.init_entity_workflow(
                        db=db,
                        entity_type='requirement',
                        entity_id=req.req_id,
                        workflow_id=wf_def['workflow_id'],
                    )
                    logger.info(
                        f"[状态直改] 需求#{req.req_id} 工作流自动初始化完成，"
                        f"workflow_id={wf_def['workflow_id']}, 起始节点={init_result.get('current_node_name')}"
                    )
                    # 重新查询刚创建的工作流状态
                    state = (await db.execute(state_stmt)).scalar_one_or_none()
                else:
                    logger.warning(f"[状态直改] 需求#{req.req_id} 所属项目#{req.project_id} 未配置工作流，跳过流转")
            
            if state:
                logger.info(
                    f"[状态直改] 需求#{req.req_id} 检测到状态变更 {req.status}→{new_status}，"
                    f"当前工作流节点ID={state.current_node_id}, workflow_id={state.workflow_id}"
                )
                # 寻找匹配该状态的工作流节点
                target_node_stmt = select(WfWorkflowNode).where(
                    WfWorkflowNode.workflow_id == state.workflow_id,
                    WfWorkflowNode.node_key == new_status,
                    WfWorkflowNode.del_flag == 0,
                )
                target_nodes = (await db.execute(target_node_stmt)).scalars().all()
                if not target_nodes:
                    logger.warning(
                        f"[状态直改] 需求#{req.req_id} workflow_id={state.workflow_id} "
                        f"中未找到 node_key='{new_status}' 的节点，跳过流转"
                    )
                else:
                    # 如果有多个相同标识的节点，优先选 normal/branch_group 类型的节点
                    target_node = next((n for n in target_nodes if n.node_type in ['normal', 'branch_group']), target_nodes[0])
                    logger.info(
                        f"[状态直改] 需求#{req.req_id} 目标节点: node_id={target_node.node_id}, "
                        f"node_key={target_node.node_key}, node_type={target_node.node_type}"
                    )
                    
                    _wf_transition = WorkflowTransitionService()
                    transition_result = await _wf_transition.manual_transition(
                        db=db,
                        entity_type='requirement',
                        entity_id=req.req_id,
                        target_node_id=target_node.node_id,
                        operator_id=current_user.user_id,
                        operator_name=current_user.nickname or current_user.username,
                        remark='[状态直改]同步推进工作流',
                        force=True
                    )
                    logger.info(
                        f"[状态直改] 需求#{req.req_id} 工作流流转完成，"
                        f"最终节点={transition_result.get('current_node_name')}, "
                        f"分支状态数量={len(transition_result.get('branch_states', []))}"
                    )
                    # 工作流已负责更新实体状态，避免重复更新
                    update_data.pop('status', None)
        except Exception as e:
            import traceback
            logger.error(
                f"[状态直改] 需求#{req.req_id} 状态变更触发工作流流转失败: {e}\n"
                f"{traceback.format_exc()}"
            )

    stmt = update(PMRequirement).where(PMRequirement.req_id == req_in.req_id).values(**update_data)
    await db.execute(stmt)
    await db.commit()
    await db.refresh(req)
    
    # 记录成员变更日志并触发通知
    if changed_members:
        from backend_fastapi.models.pm_models import PMMemberChangeLog
        from backend_fastapi.models.sys_models import SysUser as SysUserModel
        for field, info in changed_members.items():
            # 查询新旧用户昵称
            old_name = ''
            if info['old']:
                old_user = (await db.execute(
                    select(SysUserModel.nickname).where(SysUserModel.user_id == info['old'])
                )).scalar_one_or_none()
                old_name = old_user or str(info['old'])
            new_user = (await db.execute(
                select(SysUserModel.nickname).where(SysUserModel.user_id == info['new'])
            )).scalar_one_or_none()
            new_name = new_user or str(info['new'])
            log_entry = PMMemberChangeLog(
                entity_type='requirement',
                entity_id=req.req_id,
                field_name=field,
                field_label=info['label'],
                old_user_id=info['old'],
                old_user_name=old_name,
                new_user_id=info['new'],
                new_user_name=new_name,
                operator_id=current_user.user_id,
                operator_name=current_user.nickname or current_user.username,
                remark=transfer_remark,
            )
            db.add(log_entry)
        await db.commit()
        # 触发成员变更事件（含转单详情）
        await AutomationService.trigger_event(
            'requirement:assign',
            {
                'requirement_id': req.req_id,
                'changed_members': changed_members,
                'transfer_remark': transfer_remark or '',
            },
            db,
            current_user.nickname or current_user.username
        )
    elif 'comments' in update_data:
        # 如果是评论更新，触发评论事件
        await AutomationService.trigger_event(
            'requirement:comment',
            {'requirement_id': req.req_id, 'trigger': 'requirement_comment'},
            db,
            current_user.nickname or current_user.username
        )
    else:
        await AutomationService.trigger_event(
            'requirement:update', 
            {'requirement_id': req.req_id, 'trigger': 'requirement_update'},
            db, 
            current_user.nickname or current_user.username
        )
    
    return {'code': 200, 'msg': 'success', 'data': req.to_dict()}

@router.get("/statistics", response_model=dict)
async def get_requirement_statistics(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取需求统计信息（含项目空间权限过滤）
    权限规则：左侧导航栏的所有数字（各类型计数、项目归属列表、我的关注）
              均遵循与主列表相同的空间权限过滤规则，确保数据一致性。
    完整权限链路：项目空间 → 归属项目（pm_project.space_id）→ 需求（pm_requirement.project_id）
    Returns:
        包含 all/unclassified/product/tech/bug/follow/projects 的统计字典
    """
    # ----------------------------------------------------------------
    # 第一步：计算当前用户可访问的项目ID范围
    # ----------------------------------------------------------------
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # 无任何可访问项目，直接返回全零统计
    if accessible_project_ids is not None and not accessible_project_ids:
        return {
            'code': 200,
            'msg': 'success',
            'data': {
                'all': 0, 'unclassified': 0,
                'product': 0, 'tech': 0, 'bug': 0,
                'follow': 0, 'projects': []
            }
        }

    # ----------------------------------------------------------------
    # 第二步：按类型统计（含空间权限过滤）
    # ----------------------------------------------------------------
    stmt_type = select(
        PMRequirement.type,
        func.count(PMRequirement.req_id)
    ).where(PMRequirement.del_flag == 0)
    if accessible_project_ids is not None:
        stmt_type = stmt_type.where(PMRequirement.project_id.in_(accessible_project_ids))
    stmt_type = stmt_type.group_by(PMRequirement.type)

    result_type = await db.execute(stmt_type)
    type_stats = result_type.all()
    type_data = {t[0]: t[1] for t in type_stats}

    # ----------------------------------------------------------------
    # 第三步：按项目统计（含空间权限过滤）
    # ----------------------------------------------------------------
    stmt_project = select(
        PMProject.project_id,
        PMProject.project_name,
        func.count(PMRequirement.req_id)
    ).join(
        PMRequirement,
        PMProject.project_id == PMRequirement.project_id
    ).where(
        PMRequirement.del_flag == 0
    )
    if accessible_project_ids is not None:
        stmt_project = stmt_project.where(PMProject.project_id.in_(accessible_project_ids))
    stmt_project = stmt_project.group_by(PMProject.project_id, PMProject.project_name)

    result_project = await db.execute(stmt_project)
    project_stats = result_project.all()
    projects_data = [
        {'project_id': p[0], 'project_name': p[1], 'count': p[2]}
        for p in project_stats
    ]

    # ----------------------------------------------------------------
    # 第四步：统计我的关注（含空间权限过滤）
    # ----------------------------------------------------------------
    # 关注的父需求（在可访问项目范围内）
    stmt_follow_req = select(func.count(SysUserFollow.follow_id)).join(
        PMRequirement,
        (SysUserFollow.target_id == PMRequirement.req_id) & (SysUserFollow.target_type == 'requirement')
    ).where(
        SysUserFollow.user_id == current_user.user_id,
        PMRequirement.del_flag == 0
    )
    if accessible_project_ids is not None:
        stmt_follow_req = stmt_follow_req.where(PMRequirement.project_id.in_(accessible_project_ids))

    # 关注的子需求（通过父需求追溯 project_id，在可访问项目范围内）
    stmt_follow_sub = select(func.count(SysUserFollow.follow_id)).join(
        PMSubRequirement,
        (SysUserFollow.target_id == PMSubRequirement.sub_req_id) & (SysUserFollow.target_type == 'sub_requirement')
    ).join(
        PMRequirement,
        PMSubRequirement.requirement_id == PMRequirement.req_id
    ).where(
        SysUserFollow.user_id == current_user.user_id,
        PMSubRequirement.del_flag == 0
    )
    if accessible_project_ids is not None:
        stmt_follow_sub = stmt_follow_sub.where(PMRequirement.project_id.in_(accessible_project_ids))

    count_req = (await db.execute(stmt_follow_req)).scalar() or 0
    count_sub = (await db.execute(stmt_follow_sub)).scalar() or 0
    follow_count = count_req + count_sub

    # ----------------------------------------------------------------
    # 第五步：汇总返回
    # ----------------------------------------------------------------
    total_count = sum(type_data.values())
    product_count = type_data.get('product', 0)
    tech_count = type_data.get('tech', 0)
    bug_count = type_data.get('bug', 0)
    unclassified_count = total_count - product_count - tech_count - bug_count

    return {
        'code': 200,
        'msg': 'success',
        'data': {
            'all': total_count,
            'unclassified': unclassified_count,
            'product': product_count,
            'tech': tech_count,
            'bug': bug_count,
            'follow': follow_count,
            'projects': projects_data
        }
    }

@router.delete("/{req_id}", response_model=dict)
async def delete_requirement(
    req_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    删除需求
    """
    stmt = update(PMRequirement).where(PMRequirement.req_id == req_id).values(del_flag=1)
    await db.execute(stmt)
    await db.commit()

    return {'code': 200, 'msg': 'success', 'data': None}

@router.get("/{req_id}", response_model=dict)
async def get_requirement_detail(
    req_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    获取需求详情
    """
    stmt = select(PMRequirement).where(
        PMRequirement.req_id == req_id,
        PMRequirement.del_flag == 0
    )
    result = await db.execute(stmt)
    req = result.scalar_one_or_none()

    if not req:
        return {'code': 404, 'msg': '需求不存在', 'data': None}

    data = req.to_dict()
    # 统一映射用户昵称
    await enrich_usernames_with_nicknames(db, data)

    return {'code': 200, 'msg': 'success', 'data': data}

@router.put("/update_sort", response_model=dict)
async def update_requirement_sort(
    sort_data: List[dict], # [{"req_id": 1, "sort_order": 1}, ...]
    db: AsyncSession = Depends(get_db)
):
    """
    更新需求排序
    """
    for item in sort_data:
        stmt = update(PMRequirement).where(PMRequirement.req_id == item['req_id']).values(sort_order=item['sort_order'])
        await db.execute(stmt)

    await db.commit()
    return {'code': 200, 'msg': 'success', 'data': None}


# --- 模块管理接口 ---

@router.get("/module/list", response_model=dict)
async def get_module_list(
    project_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    获取模块列表
    """
    stmt = select(PMModule)
    if project_id:
        stmt = stmt.where(PMModule.project_id == project_id)

    result = await db.execute(stmt)
    modules = result.scalars().all()

    return {'code': 200, 'msg': 'success', 'data': [m.to_dict() for m in modules]}

@router.post("/module/create", response_model=dict)
async def create_module(
    module_in: ModuleCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建模块
    """
    new_module = PMModule(
        module_name=module_in.module_name,
        project_id=module_in.project_id,
        description=module_in.description,
        create_by=current_user.nickname or current_user.username
    )
    db.add(new_module)
    await db.commit()
    await db.refresh(new_module)

    return {'code': 200, 'msg': 'success', 'data': new_module.to_dict()}
@router.delete("/{req_id}", response_model=dict)
async def delete_requirement(
    req_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    删除需求（软删除，级联软删子需求、子任务及工作流状态）
    参数：
        req_id: 需求ID
    """
    # 1. 软删需求本体
    await db.execute(
        update(PMRequirement).where(PMRequirement.req_id == req_id).values(del_flag=1)
    )

    # 2. 级联软删该需求下的子需求
    await db.execute(
        update(PMSubRequirement)
        .where(PMSubRequirement.requirement_id == req_id, PMSubRequirement.del_flag == 0)
        .values(del_flag=1)
    )

    # 3. 查询该需求下所有有效子任务（含直接挂需求 + 挂子需求的任务）
    task_stmt = select(PMTask).where(
        PMTask.requirement_id == req_id,
        PMTask.del_flag == 0
    )
    tasks = (await db.execute(task_stmt)).scalars().all()

    # 4. 级联软删子任务
    await db.execute(
        update(PMTask)
        .where(PMTask.requirement_id == req_id, PMTask.del_flag == 0)
        .values(del_flag=1)
    )

    # 5. 级联软删子任务关联的工作流分支执行状态
    branch_ids = [t.workflow_branch_id for t in tasks if t.workflow_branch_id]
    if branch_ids:
        await db.execute(
            update(WfBranchExecutionState)
            .where(
                WfBranchExecutionState.entity_type == 'requirement',
                WfBranchExecutionState.entity_id == req_id,
                WfBranchExecutionState.branch_node_id.in_(branch_ids),
                WfBranchExecutionState.del_flag == 0,
            )
            .values(del_flag=1)
        )

    # 6. 级联软删需求工作流状态
    await db.execute(
        update(WfEntityWorkflowState)
        .where(
            WfEntityWorkflowState.entity_type == 'requirement',
            WfEntityWorkflowState.entity_id == req_id,
            WfEntityWorkflowState.del_flag == 0,
        )
        .values(del_flag=1)
    )

    await db.commit()
    return {'code': 200, 'msg': 'success', 'data': None}


@router.get("/{req_id}", response_model=dict)
async def get_requirement_detail(
    req_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    获取需求详情
    Args:
        req_id: 需求ID（必须为整数）
    """
    stmt = select(PMRequirement).where(
        PMRequirement.req_id == req_id,
        PMRequirement.del_flag == 0
    )
    result = await db.execute(stmt)
    req = result.scalar_one_or_none()

    if not req:
        return {'code': 404, 'msg': '需求不存在', 'data': None}

    data = req.to_dict()
    await enrich_usernames_with_nicknames(db, data)
    
    # 评论按照时间倒序排列
    if data.get('comments'):
        try:
            if isinstance(data['comments'], str):
                comments_list = json.loads(data['comments'])
            else:
                comments_list = data['comments']
            comments_list.sort(key=lambda x: x.get('create_time', ''), reverse=True)
            data['comments'] = json.dumps(comments_list, ensure_ascii=False)
        except Exception:
            pass
            
    return {'code': 200, 'msg': 'success', 'data': data}


@router.put("/update_sort", response_model=dict)
async def update_requirement_sort(
    sort_data: List[dict],
    db: AsyncSession = Depends(get_db)
):
    """
    更新需求排序
    Args:
        sort_data: 排序数据列表，格式 [{"req_id": 1, "sort_order": 1}, ...]
    """
    for item in sort_data:
        stmt = update(PMRequirement).where(
            PMRequirement.req_id == item['req_id']
        ).values(sort_order=item['sort_order'])
        await db.execute(stmt)
    await db.commit()
    return {'code': 200, 'msg': 'success', 'data': None}





# --- 详情获取接口 ---

@router.get("/detail/{item_id}", response_model=dict)
async def get_item_detail(
    item_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    根据ID获取详情（自动识别需求、子需求、任务）
    支持 "sub_123" 格式显式指定子需求
    """
    
    # 解析前缀
    is_explicit_sub = False
    real_id = item_id
    if str(item_id).startswith("sub_"):
        is_explicit_sub = True
        real_id = int(str(item_id).replace("sub_", ""))
    else:
        try:
            real_id = int(item_id)
        except:
            return {'code': 400, 'msg': 'Invalid ID format', 'data': None}

    # 如果显式指定是子需求，或者不是显式指定但尝试查找子需求
    if is_explicit_sub:
        stmt = select(PMSubRequirement).where(PMSubRequirement.sub_req_id == real_id)
        result = await db.execute(stmt)
        sub = result.scalar_one_or_none()
        if sub:
            data = sub.to_dict()
            data['type_category'] = 'sub_requirement'
            data['req_id'] = f"sub_{sub.sub_req_id}" 
            data['is_sub'] = True
            data['original_req_id'] = sub.sub_req_id
            await enrich_usernames_with_nicknames(db, data)
            # 查询子需求关联的发版计划（仅取主版本关联，is_primary=1）
            srr_stmt = (
                select(PMReleasePlan.release_name)
                .join(PMReleaseRequirement, PMReleaseRequirement.release_id == PMReleasePlan.release_id)
                .where(
                    PMReleaseRequirement.sub_req_id == real_id,
                    PMReleaseRequirement.sub_req_id.isnot(None),
                    PMReleaseRequirement.is_primary == 1,
                    PMReleasePlan.del_flag == 0
                )
            )
            srr_res = await db.execute(srr_stmt)
            release_names = [row[0] for row in srr_res.all()]
            data['release_names'] = '，'.join(release_names) if release_names else None
            
            # 评论按照时间倒序排列
            if data.get('comments'):
                try:
                    if isinstance(data['comments'], str):
                        comments_list = json.loads(data['comments'])
                    else:
                        comments_list = data['comments']
                    comments_list.sort(key=lambda x: x.get('create_time', ''), reverse=True)
                    data['comments'] = json.dumps(comments_list, ensure_ascii=False)
                except Exception:
                    pass

            # 查询动态角色分配
            _role_svc = WorkflowRoleService()
            data['dynamic_role_assignments'] = await _role_svc.get_entity_role_assignments(
                db, 'sub_requirement', sub.sub_req_id
            )
            return {'code': 200, 'msg': 'success', 'data': data}
        else:
             return {'code': 404, 'msg': '子需求不存在', 'data': None}

    # 1. Try Requirement (Parent)
    stmt = select(PMRequirement).where(PMRequirement.req_id == real_id)
    result = await db.execute(stmt)
    req = result.scalar_one_or_none()
    if req:
        data = req.to_dict()
        data['type_category'] = 'requirement'
        await enrich_usernames_with_nicknames(db, data)
        # 查询父需求关联的发版计划（仅取主版本关联，is_primary=1）
        rr_stmt = (
            select(PMReleasePlan.release_name)
            .join(PMReleaseRequirement, PMReleaseRequirement.release_id == PMReleasePlan.release_id)
            .where(
                PMReleaseRequirement.req_id == real_id,
                PMReleaseRequirement.req_id.isnot(None),
                PMReleaseRequirement.is_primary == 1,
                PMReleasePlan.del_flag == 0
            )
        )
        rr_res = await db.execute(rr_stmt)
        release_names = [row[0] for row in rr_res.all()]
        data['release_names'] = '，'.join(release_names) if release_names else None
        
        # 评论按照时间倒序排列
        if data.get('comments'):
            try:
                if isinstance(data['comments'], str):
                    comments_list = json.loads(data['comments'])
                else:
                    comments_list = data['comments']
                comments_list.sort(key=lambda x: x.get('create_time', ''), reverse=True)
                data['comments'] = json.dumps(comments_list, ensure_ascii=False)
            except Exception:
                pass

        # 查询动态角色分配
        _role_svc = WorkflowRoleService()
        data['dynamic_role_assignments'] = await _role_svc.get_entity_role_assignments(
            db, 'requirement', req.req_id
        )
        return {'code': 200, 'msg': 'success', 'data': data}

    # 2. Try SubRequirement (if no prefix provided, try fallback check)
    stmt = select(PMSubRequirement).where(PMSubRequirement.sub_req_id == real_id)
    result = await db.execute(stmt)
    sub = result.scalar_one_or_none()
    if sub:
        data = sub.to_dict()
        data['type_category'] = 'sub_requirement'
        data['req_id'] = f"sub_{sub.sub_req_id}" 
        data['is_sub'] = True
        data['original_req_id'] = sub.sub_req_id
        await enrich_usernames_with_nicknames(db, data)
        # 查询子需求关联的发版计划（仅取主版本关联，is_primary=1）
        srr_stmt = (
            select(PMReleasePlan.release_name)
            .join(PMReleaseRequirement, PMReleaseRequirement.release_id == PMReleasePlan.release_id)
            .where(
                PMReleaseRequirement.sub_req_id == real_id,
                PMReleaseRequirement.sub_req_id.isnot(None),
                PMReleaseRequirement.is_primary == 1,
                PMReleasePlan.del_flag == 0
            )
        )
        srr_res = await db.execute(srr_stmt)
        release_names = [row[0] for row in srr_res.all()]
        data['release_names'] = '，'.join(release_names) if release_names else None
        # 查询动态角色分配
        _role_svc = WorkflowRoleService()
        data['dynamic_role_assignments'] = await _role_svc.get_entity_role_assignments(
            db, 'sub_requirement', sub.sub_req_id
        )
        return {'code': 200, 'msg': 'success', 'data': data}

    # 3. Try Task
    stmt = select(PMTask).where(PMTask.task_id == real_id)
    result = await db.execute(stmt)
    task = result.scalar_one_or_none()
    if task:
        data = task.to_dict()
        data['type_category'] = 'task'
        
        # 统一映射用户昵称
        await enrich_usernames_with_nicknames(db, data)
                
        return {'code': 200, 'msg': 'success', 'data': data}

    return {'code': 404, 'msg': '未找到相关记录', 'data': None}


# --- 子需求管理接口 ---

@router.get("/sub_requirements/list", response_model=dict)
async def get_sub_requirements(
    requirement_id: Optional[int] = None,
    parent_sub_id: Optional[int] = None,
    is_followed: Optional[bool] = False,
    type: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assignee_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search_term: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取子需求列表
    """
    stmt = select(PMSubRequirement).where(PMSubRequirement.del_flag == 0)
    
    if is_followed:
        stmt = stmt.join(
            SysUserFollow,
            (SysUserFollow.target_id == PMSubRequirement.sub_req_id) & (SysUserFollow.target_type == 'sub_requirement')
        ).where(SysUserFollow.user_id == current_user.user_id)
    
    if requirement_id:
        stmt = stmt.where(PMSubRequirement.requirement_id == requirement_id)
    
    if parent_sub_id:
        stmt = stmt.where(PMSubRequirement.parent_sub_id == parent_sub_id)

    if search_term:
        stmt = stmt.where(or_(
            PMSubRequirement.title.like(f"%{search_term}%"),
            PMSubRequirement.sub_req_code.like(f"%{search_term}%")
        ))

    if type:
        if type == 'unclassified':
             stmt = stmt.where(or_(
                 PMSubRequirement.type.not_in(['product', 'tech', 'bug']),
                 PMSubRequirement.type == None
             ))
        else:
            stmt = stmt.where(PMSubRequirement.type == type)
            
    if status:
        stmt = stmt.where(PMSubRequirement.status == status)
        
    if priority:
        stmt = stmt.where(PMSubRequirement.priority == priority)
        
    if assignee_id:
        stmt = stmt.where(PMSubRequirement.assignee_id == assignee_id)
        
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            # 筛选开始时间晚于等于查询开始时间的需求
            stmt = stmt.where(PMSubRequirement.start_date >= start_dt)
        except ValueError:
            pass
            
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            # 筛选结束时间早于等于查询结束时间的需求
            stmt = stmt.where(PMSubRequirement.start_date <= end_dt)
        except ValueError:
            pass
        
    stmt = stmt.order_by(PMSubRequirement.sort_order)
    
    result = await db.execute(stmt)
    sub_reqs = result.scalars().all()
    
    # Check follow status for current page items
    followed_ids = set()
    req_ids = [r.sub_req_id for r in sub_reqs]
    if req_ids:
        follow_stmt = select(SysUserFollow.target_id).where(
            SysUserFollow.user_id == current_user.user_id,
            SysUserFollow.target_id.in_(req_ids),
            SysUserFollow.target_type == 'sub_requirement'
        )
        follow_res = await db.execute(follow_stmt)
        followed_ids = set(follow_res.scalars().all())

    items = []
    for r in sub_reqs:
        item = r.to_dict()
        item['is_followed'] = r.sub_req_id in followed_ids
        items.append(item)
    
    # 统一映射用户昵称
    await enrich_usernames_with_nicknames(db, items)

    # --- 批量补充 release_names 和 project_id（兼容历史无 project_id 数据）---
    sub_req_ids = [r.sub_req_id for r in sub_reqs]
    if sub_req_ids:
        # 查询各子需求关联的发版计划名称（仅取主版本关联，is_primary=1）
        release_stmt = (
            select(PMReleaseRequirement.sub_req_id, PMReleasePlan.release_name)
            .join(PMReleasePlan, PMReleasePlan.release_id == PMReleaseRequirement.release_id)
            .where(
                PMReleaseRequirement.sub_req_id.in_(sub_req_ids),
                PMReleaseRequirement.sub_req_id.isnot(None),
                PMReleaseRequirement.is_primary == 1,
                PMReleasePlan.del_flag == 0
            )
        )
        release_res = await db.execute(release_stmt)
        # 按 sub_req_id 聚合发版计划名称列表
        release_map: dict = {}
        for row in release_res.all():
            release_map.setdefault(row[0], []).append(row[1])

        # 查询各子需求通过父需求获取 project_id（兼容 project_id 为 NULL 的历史记录）
        project_stmt = (
            select(PMSubRequirement.sub_req_id, PMRequirement.project_id)
            .join(PMRequirement, PMRequirement.req_id == PMSubRequirement.requirement_id)
            .where(
                PMSubRequirement.sub_req_id.in_(sub_req_ids),
                PMSubRequirement.requirement_id.isnot(None)
            )
        )
        project_res = await db.execute(project_stmt)
        project_map = {row[0]: row[1] for row in project_res.all()}

        for item in items:
            sid = item.get('sub_req_id')
            names = release_map.get(sid, [])
            item['release_names'] = '，'.join(names) if names else None
            # 优先使用已落库的 project_id，若为 NULL 则从父需求联查补全
            if not item.get('project_id'):
                item['project_id'] = project_map.get(sid)
    
    return {'code': 200, 'msg': 'success', 'data': {'items': items}}

@router.post("/sub_requirements/create", response_model=dict)
async def create_sub_requirement(
    sub_req_in: SubRequirementCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建子需求
    自动继承逻辑：
      1. 若 requirement_id 有值，则从父需求（pm_requirement）读取 project_id 赋给子需求
      2. 若 parent_sub_id 有值（二级子需求），则沿链路向上找到根父需求的 project_id
      3. 创建完成后，将父需求在 pm_release_requirement 中的所有关联发版计划复制一份，
         以 sub_req_id 写入，保证子需求可在列表和弹窗中展示正确的发版计划
    """
    # --- 第一步：继承 project_id ---
    inherited_project_id = None

    if sub_req_in.requirement_id:
        # 直属子需求：直接从父需求获取 project_id
        parent_req_res = await db.execute(
            select(PMRequirement.project_id).where(PMRequirement.req_id == sub_req_in.requirement_id)
        )
        inherited_project_id = parent_req_res.scalar_one_or_none()

    elif sub_req_in.parent_sub_id:
        # 二级子需求：向上追溯到顶层父需求的 project_id
        parent_sub_res = await db.execute(
            select(PMSubRequirement).where(PMSubRequirement.sub_req_id == sub_req_in.parent_sub_id)
        )
        parent_sub = parent_sub_res.scalar_one_or_none()
        if parent_sub:
            if parent_sub.project_id:
                inherited_project_id = parent_sub.project_id
            elif parent_sub.requirement_id:
                root_req_res = await db.execute(
                    select(PMRequirement.project_id).where(PMRequirement.req_id == parent_sub.requirement_id)
                )
                inherited_project_id = root_req_res.scalar_one_or_none()

    new_sub_req = PMSubRequirement(
        title=sub_req_in.title,
        type=sub_req_in.type,
        priority=sub_req_in.priority,
        status=sub_req_in.status,
        requirement_id=sub_req_in.requirement_id,
        project_id=inherited_project_id,
        parent_sub_id=sub_req_in.parent_sub_id,
        assignee_id=sub_req_in.assignee_id,
        start_date=sub_req_in.start_date,
        end_date=sub_req_in.end_date,
        risk_level=sub_req_in.risk_level,
        sort_order=sub_req_in.sort_order,
        attachments=sub_req_in.attachments,
        comments=sub_req_in.comments,
        create_by=current_user.username
    )
    db.add(new_sub_req)
    await db.commit()
    await db.refresh(new_sub_req)
    
    # 生成 sub_req_code
    stmt = select(PMSubRequirement.sub_req_code).order_by(desc(PMSubRequirement.sub_req_code)).limit(1)
    result = await db.execute(stmt)
    last_sub_req_code = result.scalar_one_or_none()
    
    if last_sub_req_code and last_sub_req_code.isdigit():
        new_sub_req.sub_req_code = str(int(last_sub_req_code) + 1)
    else:
        new_sub_req.sub_req_code = "100000001"
        
    db.add(new_sub_req)
    await db.commit()
    await db.refresh(new_sub_req)

    # --- 第二步：继承父需求的发版计划关联 ---
    # 查出父需求（pm_requirement）在 pm_release_requirement 中仅主版本关联记录（is_primary=1）
    # 为新子需求创建对应的 pm_release_requirement 行（sub_req_id 关联，is_primary 与父行保持一致）
    if sub_req_in.requirement_id:
        parent_releases_res = await db.execute(
            select(PMReleaseRequirement).where(
                PMReleaseRequirement.req_id == sub_req_in.requirement_id,
                PMReleaseRequirement.is_primary == 1,
            )
        )
        parent_release_rows = parent_releases_res.scalars().all()
        for pr_row in parent_release_rows:
            new_sub_release = PMReleaseRequirement(
                release_id=pr_row.release_id,
                req_id=None,
                sub_req_id=new_sub_req.sub_req_id,
                sort_order=pr_row.sort_order,
                is_primary=1,
                create_by=current_user.username
            )
            db.add(new_sub_release)
        if parent_release_rows:
            await db.commit()

    # 触发自动化助手 - 子需求更新事件
    await AutomationService.trigger_event(
        'requirement:update', 
        {'sub_req_id': new_sub_req.sub_req_id, 'trigger': 'sub_requirement_create'},
        db, 
        current_user.nickname or current_user.username
    )
    
    return {'code': 200, 'msg': 'success', 'data': new_sub_req.to_dict()}

@router.put("/sub_requirements/update", response_model=dict)
async def update_sub_requirement(
    sub_req_in: SubRequirementUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新子需求
    """
    stmt = select(PMSubRequirement).where(PMSubRequirement.sub_req_id == sub_req_in.sub_req_id)
    result = await db.execute(stmt)
    sub_req = result.scalar_one_or_none()
    
    if not sub_req:
        return {'code': 404, 'msg': '子需求不存在', 'data': None}
        
    update_data = sub_req_in.dict(exclude_unset=True)
    if 'sub_req_id' in update_data:
        del update_data['sub_req_id']
        
    # 如果状态变更为 completed 或 online，更新 completed_at
    if update_data.get('status') in ['completed', 'online']:
        update_data['completed_at'] = datetime.now()
    elif update_data.get('status') and update_data.get('status') not in ['completed', 'online']:
        # 如果状态变为非完成态，清除实际完成时间
        update_data['completed_at'] = None
    elif update_data.get('status') and update_data.get('status') != 'completed':
        # 如果状态变为非完成态，清除实际完成时间
        update_data['completed_at'] = None

    # 实际开始时间：首次从「未开始」扭转到其它状态时自动落值，回退到「未开始」时清除
    if update_data.get('status'):
        old_status = sub_req.status
        new_status = update_data['status']
        if old_status == 'not_started' and new_status != 'not_started' and not sub_req.started_at:
            update_data['started_at'] = datetime.now()
        elif new_status == 'not_started':
            update_data['started_at'] = None
        
    update_data['update_by'] = current_user.username

    # 多选人员字段处理：_ids → JSON 序列化，同步首个值到 _id
    _MULTI_PERSON_FIELDS_SUB = {
        'assignee_ids': 'assignee_id',
        'developer_ids': 'developer_id',
        'tester_ids': 'tester_id',
        'accepter_ids': 'accepter_id',
    }
    for ids_field, id_field in _MULTI_PERSON_FIELDS_SUB.items():
        if ids_field in update_data:
            update_data[ids_field] = serialize_ids_field(update_data[ids_field])
            update_data[id_field] = sync_ids_to_single(update_data.get(ids_field))
    
    # 检测成员字段变更（转单场景）
    member_fields = {'assignee_id': '负责人', 'developer_id': '开发人员', 'tester_id': '测试人员'}
    changed_members = {}
    for field, label in member_fields.items():
        if field in update_data and update_data[field] != getattr(sub_req, field):
            changed_members[field] = {
                'label': label,
                'old': getattr(sub_req, field),
                'new': update_data[field],
            }
    transfer_remark = update_data.pop('transfer_remark', None)
    
    stmt = update(PMSubRequirement).where(PMSubRequirement.sub_req_id == sub_req_in.sub_req_id).values(**update_data)
    await db.execute(stmt)
    await db.commit()
    await db.refresh(sub_req)
    
    # 记录成员变更日志并触发通知
    if changed_members:
        from backend_fastapi.models.pm_models import PMMemberChangeLog
        from backend_fastapi.models.sys_models import SysUser as SysUserModel
        for field, info in changed_members.items():
            old_name = ''
            if info['old']:
                old_user = (await db.execute(
                    select(SysUserModel.nickname).where(SysUserModel.user_id == info['old'])
                )).scalar_one_or_none()
                old_name = old_user or str(info['old'])
            new_user = (await db.execute(
                select(SysUserModel.nickname).where(SysUserModel.user_id == info['new'])
            )).scalar_one_or_none()
            new_name = new_user or str(info['new'])
            log_entry = PMMemberChangeLog(
                entity_type='sub_requirement',
                entity_id=sub_req.sub_req_id,
                field_name=field,
                field_label=info['label'],
                old_user_id=info['old'],
                old_user_name=old_name,
                new_user_id=info['new'],
                new_user_name=new_name,
                operator_id=current_user.user_id,
                operator_name=current_user.nickname or current_user.username,
                remark=transfer_remark,
            )
            db.add(log_entry)
        await db.commit()
        await AutomationService.trigger_event(
            'requirement:assign',
            {
                'sub_req_id': sub_req.sub_req_id,
                'changed_members': changed_members,
                'transfer_remark': transfer_remark or '',
            },
            db,
            current_user.nickname or current_user.username
        )
    elif 'comments' in update_data:
        # 如果是评论更新，触发评论事件
        await AutomationService.trigger_event(
            'requirement:comment',
            {'sub_req_id': sub_req.sub_req_id, 'trigger': 'sub_requirement_comment'},
            db,
            current_user.nickname or current_user.username
        )
    else:
        await AutomationService.trigger_event(
            'requirement:update', 
            {'sub_req_id': sub_req.sub_req_id, 'trigger': 'sub_requirement_update'},
            db, 
            current_user.nickname or current_user.username
        )
    
    # 子需求状态变更后，检查父需求的 all_children_status 触发条件
    if 'status' in sub_req_in.dict(exclude_unset=True) and sub_req.requirement_id:
        try:
            from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService
            _wf_transition = WorkflowTransitionService()

            # 若子需求关联了分支节点，先检查该分支下子项是否全部完成
            if sub_req.workflow_branch_id:
                await _wf_transition.check_branch_tasks_completion(
                    db, 'requirement', sub_req.requirement_id, sub_req.workflow_branch_id
                )

            await _wf_transition.check_children_status_trigger(
                db, 'requirement', sub_req.requirement_id
            )
        except Exception as e:
            logger.warning(f"[工作流触发] 子需求状态变更后检查触发条件异常: {e}")

    return {'code': 200, 'msg': 'success', 'data': sub_req.to_dict()}

@router.delete("/sub_requirements/{sub_req_id}", response_model=dict)
async def delete_sub_requirement(
    sub_req_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    删除子需求
    """
    # 先查询子需求，获取 parent_id 用于触发事件
    stmt_check = select(PMSubRequirement).where(PMSubRequirement.sub_req_id == sub_req_id)
    res_check = await db.execute(stmt_check)
    sub_req = res_check.scalar_one_or_none()
    
    if not sub_req:
        return {'code': 404, 'msg': '子需求不存在', 'data': None}
        
    # 软删子需求本体
    await db.execute(
        update(PMSubRequirement).where(PMSubRequirement.sub_req_id == sub_req_id).values(del_flag=1)
    )

    # 查询该子需求下所有有效子任务
    sub_task_stmt = select(PMTask).where(
        PMTask.sub_requirement_id == sub_req_id,
        PMTask.del_flag == 0
    )
    sub_tasks = (await db.execute(sub_task_stmt)).scalars().all()

    # 级联软删子任务
    await db.execute(
        update(PMTask)
        .where(PMTask.sub_requirement_id == sub_req_id, PMTask.del_flag == 0)
        .values(del_flag=1)
    )

    # 级联软删子任务关联的工作流分支执行状态
    sub_branch_ids = [t.workflow_branch_id for t in sub_tasks if t.workflow_branch_id]
    if sub_branch_ids:
        await db.execute(
            update(WfBranchExecutionState)
            .where(
                WfBranchExecutionState.branch_node_id.in_(sub_branch_ids),
                WfBranchExecutionState.del_flag == 0,
            )
            .values(del_flag=1)
        )

    await db.commit()
    
    # 触发自动化助手 - 子需求更新事件 (删除也是更新的一种)
    # if sub_req.requirement_id:
    #     await AutomationService.trigger_event(
    #         'requirement:child:update', 
    #         {'requirement_id': sub_req.requirement_id, 'sub_req_id': sub_req.sub_req_id, 'trigger': 'sub_requirement_delete'},
    #         db, 
    #         current_user.nickname or current_user.username
    #     )
    
    return {'code': 200, 'msg': 'success', 'data': None}

@router.put("/sub_requirements/update_sort", response_model=dict)
async def update_sub_requirement_sort(
    sort_data: List[dict], # [{"sub_req_id": 1, "sort_order": 1}, ...]
    db: AsyncSession = Depends(get_db)
):
    """
    更新子需求排序
    """
    for item in sort_data:
        stmt = update(PMSubRequirement).where(PMSubRequirement.sub_req_id == item['sub_req_id']).values(sort_order=item['sort_order'])
        await db.execute(stmt)
    
    await db.commit()
    return {'code': 200, 'msg': 'success', 'data': None}


# --- 子任务管理接口 ---

@router.get("/tasks/list", response_model=dict)
async def get_tasks(
    requirement_id: Optional[int] = None,
    sub_requirement_id: Optional[int] = None,
    search_term: Optional[str] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    获取任务列表
    """
    stmt = select(PMTask).where(PMTask.del_flag == 0)
    
    if requirement_id:
        stmt = stmt.where(PMTask.requirement_id == requirement_id)
        
    if sub_requirement_id:
        stmt = stmt.where(PMTask.sub_requirement_id == sub_requirement_id)
    
    if search_term:
        # 尝试转换为ID或直接匹配标题/task_code
        try:
            search_id = int(search_term)
            stmt = stmt.where(or_(
                PMTask.title.like(f"%{search_term}%"),
                PMTask.task_code.like(f"%{search_term}%"),
                PMTask.task_id == search_id
            ))
        except ValueError:
            stmt = stmt.where(or_(
                PMTask.title.like(f"%{search_term}%"),
                PMTask.task_code.like(f"%{search_term}%")
            ))
            
    stmt = stmt.order_by(PMTask.sort_order)
    
    result = await db.execute(stmt)
    tasks = result.scalars().all()
    
    items = [t.to_dict() for t in tasks]
    
    # 统一映射用户昵称
    await enrich_usernames_with_nicknames(db, items)
    
    return {'code': 200, 'msg': 'success', 'data': items}

@router.post("/tasks/create", response_model=dict)
async def create_task(
    task_in: TaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建任务
    """
    new_task = PMTask(
        title=task_in.title,
        estimate_time=task_in.estimate_time,
        assignee_id=task_in.assignee_id,
        status=task_in.status,
        priority=task_in.priority,
        start_date=task_in.start_date,
        end_date=task_in.end_date,
        sort_order=task_in.sort_order,
        requirement_id=task_in.requirement_id,
        sub_requirement_id=task_in.sub_requirement_id,
        create_by=current_user.username
    )
    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)

    # 自动生成 task_code: 1000000 + task_id
    stmt = select(PMTask.task_code).order_by(desc(PMTask.task_code)).limit(1)
    result = await db.execute(stmt)
    last_task_code = result.scalar_one_or_none()
    if last_task_code and last_task_code.isdigit():
        new_task.task_code = str(int(last_task_code) + 1)
    else:
        new_task.task_code = "10000001"
    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)
    
    # 触发自动化助手 - 任务更新事件 (创建也是更新的一种)
    # target_req_id = new_task.requirement_id
    # if not target_req_id and new_task.sub_requirement_id:
    #     sub_stmt = select(PMSubRequirement).where(PMSubRequirement.sub_req_id == new_task.sub_requirement_id)
    #     sub_res = await db.execute(sub_stmt)
    #     sub_req = sub_res.scalar_one_or_none()
    #     if sub_req:
    #         target_req_id = sub_req.requirement_id
            
    # if target_req_id:
    #     await AutomationService.trigger_event(
    #         'requirement:child:update', 
    #         {'requirement_id': target_req_id, 'task_id': new_task.task_id, 'trigger': 'task_create'},
    #         db, 
    #         current_user.nickname or current_user.username
    #     )
        
    # 同时触发 task:assign
    if new_task.assignee_id:
        await AutomationService.trigger_event(
            'task:assign',
            {'task_id': new_task.task_id, 'assignee_id': new_task.assignee_id, 'task_title': new_task.title, 'trigger': 'task_create'},
            db,
            current_user.nickname or current_user.username
        )
    else:
        await AutomationService.trigger_event(
            'task:update',
            {'task_id': new_task.task_id, 'trigger': 'task_create'},
            db,
            current_user.nickname or current_user.username
        )
    
    return {'code': 200, 'msg': 'success', 'data': new_task.to_dict()}

@router.put("/tasks/update", response_model=dict)
async def update_task(
    task_in: TaskUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新任务
    """
    stmt = select(PMTask).where(PMTask.task_id == task_in.task_id)
    result = await db.execute(stmt)
    task = result.scalar_one_or_none()
    
    if not task:
        return {'code': 404, 'msg': '任务不存在', 'data': None}
        
    update_data = task_in.dict(exclude_unset=True)
    if 'task_id' in update_data:
        del update_data['task_id']
        
    # 修复评论时间为北京时间
    if 'comments' in update_data:
        update_data['comments'] = fix_last_comment_time(update_data['comments'])
        
    # 如果状态变更为 completed，更新 completed_at
    if update_data.get('status') == 'completed':
        update_data['completed_at'] = datetime.now()

    # 实际开始时间：首次从「未开始」扭转到其它状态时自动落值，回退到「未开始」时清除
    if update_data.get('status'):
        old_status = task.status
        new_status = update_data['status']
        if old_status == 'not_started' and new_status != 'not_started' and not task.started_at:
            update_data['started_at'] = datetime.now()
        elif new_status == 'not_started':
            update_data['started_at'] = None
        
    update_data['update_by'] = current_user.username

    # 多选人员字段处理：_ids → JSON 序列化，同步首个值到 _id
    _MULTI_PERSON_FIELDS_TASK = {
        'assignee_ids': 'assignee_id',
        'developer_ids': 'developer_id',
        'tester_ids': 'tester_id',
    }
    for ids_field, id_field in _MULTI_PERSON_FIELDS_TASK.items():
        if ids_field in update_data:
            update_data[ids_field] = serialize_ids_field(update_data[ids_field])
            update_data[id_field] = sync_ids_to_single(update_data.get(ids_field))
    
    # 检测成员字段变更（转单场景）
    member_fields = {'assignee_id': '负责人', 'developer_id': '开发人员', 'tester_id': '测试人员'}
    changed_members = {}
    for field, label in member_fields.items():
        if field in update_data and update_data[field] != getattr(task, field, None):
            changed_members[field] = {
                'label': label,
                'old': getattr(task, field, None),
                'new': update_data[field],
            }
    transfer_remark = update_data.pop('transfer_remark', None)
    
    stmt = update(PMTask).where(PMTask.task_id == task_in.task_id).values(**update_data)
    await db.execute(stmt)
    await db.commit()
    await db.refresh(task)
    
    # 记录成员变更日志并触发通知
    if changed_members:
        from backend_fastapi.models.pm_models import PMMemberChangeLog
        from backend_fastapi.models.sys_models import SysUser as SysUserModel
        for field, info in changed_members.items():
            old_name = ''
            if info['old']:
                old_user = (await db.execute(
                    select(SysUserModel.nickname).where(SysUserModel.user_id == info['old'])
                )).scalar_one_or_none()
                old_name = old_user or str(info['old'])
            new_user = (await db.execute(
                select(SysUserModel.nickname).where(SysUserModel.user_id == info['new'])
            )).scalar_one_or_none()
            new_name = new_user or str(info['new'])
            log_entry = PMMemberChangeLog(
                entity_type='task',
                entity_id=task.task_id,
                field_name=field,
                field_label=info['label'],
                old_user_id=info['old'],
                old_user_name=old_name,
                new_user_id=info['new'],
                new_user_name=new_name,
                operator_id=current_user.user_id,
                operator_name=current_user.nickname or current_user.username,
                remark=transfer_remark,
            )
            db.add(log_entry)
        await db.commit()
        await AutomationService.trigger_event(
            'task:assign',
            {
                'task_id': task.task_id,
                'changed_members': changed_members,
                'transfer_remark': transfer_remark or '',
            },
            db,
            current_user.nickname or current_user.username
        )
    else:
        await AutomationService.trigger_event(
            'task:update',
            {'task_id': task.task_id},
            db,
            current_user.nickname or current_user.username
        )
    
    # 任务状态变更后，检查关联需求的 all_children_status 触发条件
    if 'status' in task_in.dict(exclude_unset=True) and task.requirement_id:
        try:
            from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService
            _wf_transition = WorkflowTransitionService()

            # 若任务关联了分支节点，先检查该分支下子任务是否全部完成
            if task.workflow_branch_id:
                await _wf_transition.check_branch_tasks_completion(
                    db, 'requirement', task.requirement_id, task.workflow_branch_id
                )

            # 检测测试任务首次启动：任务进入非"未开始"状态时，若父需求仍在"待测试"阶段，自动推进到"测试中"
            # old_status 在提交前已捕获（见上方 started_at 逻辑），此处直接引用
            _new_task_status = update_data.get('status')
            _old_task_status = old_status if update_data.get('status') else None
            if (
                _new_task_status
                and _new_task_status not in ('not_started',)
                and _old_task_status == 'not_started'
            ):
                await _wf_transition.try_advance_to_testing(
                    db, 'requirement', task.requirement_id,
                    operator_id=getattr(current_user, 'user_id', None),
                    operator_name=current_user.nickname or current_user.username,
                )

            await _wf_transition.check_children_status_trigger(
                db, 'requirement', task.requirement_id
            )
        except Exception as e:
            logger.warning(f"[工作流触发] 任务状态变更后检查触发条件异常: {e}")

    return {'code': 200, 'msg': 'success', 'data': task.to_dict()}

@router.delete("/tasks/{task_id}", response_model=dict)
async def delete_task(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    删除任务
    """
    # 先查询任务，获取 parent_id 用于触发事件
    stmt_check = select(PMTask).where(PMTask.task_id == task_id)
    res_check = await db.execute(stmt_check)
    task = res_check.scalar_one_or_none()
    
    if not task:
        return {'code': 404, 'msg': '任务不存在', 'data': None}
        
    stmt = update(PMTask).where(PMTask.task_id == task_id).values(del_flag=1)
    await db.execute(stmt)

    # 若子任务关联了工作流分支，同步软删对应的分支执行状态，避免重新流转时触发唯一键冲突
    if task.workflow_branch_id:
        await db.execute(
            update(WfBranchExecutionState)
            .where(
                WfBranchExecutionState.entity_type == 'requirement',
                WfBranchExecutionState.entity_id == task.requirement_id,
                WfBranchExecutionState.branch_node_id == task.workflow_branch_id,
                WfBranchExecutionState.del_flag == 0,
            )
            .values(del_flag=1)
        )

    await db.commit()
    
    # 触发自动化助手 - 任务更新事件
    # target_req_id = task.requirement_id
    # if not target_req_id and task.sub_requirement_id:
    #     sub_stmt = select(PMSubRequirement).where(PMSubRequirement.sub_req_id == task.sub_requirement_id)
    #     sub_res = await db.execute(sub_stmt)
    #     sub_req = sub_res.scalar_one_or_none()
    #     if sub_req:
    #         target_req_id = sub_req.requirement_id
            
    # if target_req_id:
    #     await AutomationService.trigger_event(
    #         'requirement:child:update', 
    #         {'requirement_id': target_req_id, 'task_id': task.task_id, 'trigger': 'task_delete'},
    #         db, 
    #         current_user.nickname or current_user.username
    #     )
    
    return {'code': 200, 'msg': 'success', 'data': None}

@router.put("/tasks/update_sort", response_model=dict)
async def update_task_sort(
    sort_data: List[dict], # [{"task_id": 1, "sort_order": 1}, ...]
    db: AsyncSession = Depends(get_db)
):
    """
    更新任务排序
    """
    for item in sort_data:
        stmt = update(PMTask).where(PMTask.task_id == item['task_id']).values(sort_order=item['sort_order'])
        await db.execute(stmt)
    
    await db.commit()
    return {'code': 200, 'msg': 'success', 'data': None}
