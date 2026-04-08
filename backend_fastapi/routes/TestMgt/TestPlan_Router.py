from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, update, delete, func, case, distinct, or_, and_
from sqlalchemy.orm import joinedload
from typing import List, Optional
from datetime import datetime

from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.models.test_mgt_models import TestPlan, TestCase
from backend_fastapi.models.pm_models import PMDefect, PMProject, PMMemberChangeLog
from backend_fastapi.models.release_models import PMReleaseRequirement, PMReleasePlan
from backend_fastapi.routes.TestMgt.schemas import TestPlanCreate, TestPlanUpdate, TestPlanResponse
from backend_fastapi.services.automation_service import AutomationService
from backend_fastapi.core.utils import serialize_ids_field, sync_ids_to_single
from backend_fastapi.utils.space_permission_utils import calc_accessible_project_ids

router = APIRouter(tags=["测试计划管理"])

@router.get("/list", response_model=List[TestPlanResponse])
async def get_test_plan_list(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
    status: Optional[int] = None,
    plan_name: Optional[str] = None,
    project_id: Optional[int] = None,
    owner_id: Optional[int] = None,
    version: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None
):
    """
    获取测试计划列表（含项目空间权限过滤）

    权限规则：
      - 超级管理员：全量可见（不受空间限制）
      - 普通用户：仅可见其通过项目空间有权访问的项目下的测试计划

    Args:
        db: 数据库会话
        current_user: 当前登录用户
        status: 计划状态（可选）
        plan_name: 计划名称关键词（可选）
        project_id: 项目ID（可选）
        owner_id: 负责人ID（可选）
        version: 版本号（可选）
        start_date: 开始日期（YYYY-MM-DD，可选）
        end_date: 结束日期（YYYY-MM-DD，可选）

    Returns:
        测试计划列表（含用例统计和缺陷统计）
    """
    # ----------------------------------------------------------------
    # 第一步：计算可访问项目范围（权限链路：项目空间 → 项目）
    # ----------------------------------------------------------------
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # ----------------------------------------------------------------
    # 第二步：构建基础查询（含空间权限范围限制）
    # ----------------------------------------------------------------
    stmt = select(TestPlan).where(TestPlan.del_flag == 0).order_by(desc(TestPlan.create_time))
    
    if status is not None:
        stmt = stmt.where(TestPlan.status == status)
    
    if plan_name:
        stmt = stmt.where(TestPlan.plan_name.like(f"%{plan_name}%"))
        
    if project_id:
        # 指定了项目：校验该项目是否在可访问范围内
        if accessible_project_ids is not None and project_id not in accessible_project_ids:
            return []
        stmt = stmt.where(TestPlan.project_id == project_id)
    else:
        # 未指定项目：按可访问项目范围全局过滤
        # 同时包含 project_id 为 NULL 的未关联计划（如导入场景），仅展示当前用户自己创建的
        if accessible_project_ids is not None:
            stmt = stmt.where(
                or_(
                    TestPlan.project_id.in_(accessible_project_ids),
                    and_(
                        TestPlan.project_id.is_(None),
                        or_(
                            TestPlan.create_by == current_user.nickname,
                            TestPlan.create_by == current_user.username,
                        )
                    )
                )
            )
        
    if owner_id:
        stmt = stmt.where(TestPlan.owner_id == owner_id)

    if version:
        stmt = stmt.where(TestPlan.version == version)

    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            stmt = stmt.where(TestPlan.create_time >= start_dt)
        except ValueError:
            pass
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            stmt = stmt.where(TestPlan.create_time <= end_dt)
        except ValueError:
            pass
        
    stmt = stmt.options(joinedload(TestPlan.owner)).options(joinedload(TestPlan.project))
    result = await db.execute(stmt)
    plans = result.scalars().all()
    
    if not plans:
        return []

    plan_ids = [p.plan_id for p in plans]
    
    # 统计用例数据：总数 + 已执行数（status != 0 即为已执行）
    stmt_cases = select(
        TestCase.plan_id,
        func.count(TestCase.case_id).label('total'),
        func.sum(case((TestCase.case_status != 0, 1), else_=0)).label('executed')
    ).where(
        TestCase.plan_id.in_(plan_ids),
        TestCase.del_flag == 0
    ).group_by(TestCase.plan_id)
    
    result_cases = await db.execute(stmt_cases)
    case_stats = {row.plan_id: row for row in result_cases}
    
    # 统计缺陷数据
    stmt_defects = select(
        TestCase.plan_id,
        func.count(PMDefect.defect_id).label('total'),
        func.sum(case((PMDefect.status.in_(['Closed', 'Rejected']), 1), else_=0)).label('closed')
    ).join(TestCase, PMDefect.case_id == TestCase.case_id)\
     .where(
         TestCase.plan_id.in_(plan_ids),
         TestCase.del_flag == 0
     ).group_by(TestCase.plan_id)
     
    result_defects = await db.execute(stmt_defects)
    defect_stats = {row.plan_id: row for row in result_defects}
    
    # 统计发布计划关联（仅取主版本关联，is_primary=1）
    stmt_release = select(
        TestCase.plan_id,
        func.group_concat(distinct(PMReleasePlan.release_name)).label('release_names')
    ).join(
        PMReleaseRequirement, or_(
            and_(TestCase.req_id == PMReleaseRequirement.req_id, PMReleaseRequirement.req_type == 'requirement'),
            and_(TestCase.sub_req_id == PMReleaseRequirement.sub_req_id, PMReleaseRequirement.req_type == 'sub_requirement')
        )
    ).join(
        PMReleasePlan, PMReleaseRequirement.release_id == PMReleasePlan.release_id
    ).where(
        TestCase.plan_id.in_(plan_ids),
        TestCase.del_flag == 0,
        PMReleaseRequirement.is_primary == 1,
        PMReleasePlan.del_flag == 0
    ).group_by(TestCase.plan_id)
    
    result_release = await db.execute(stmt_release)
    release_stats = {row.plan_id: row.release_names for row in result_release}
    
    response = []
    for p in plans:
        p_dict = p.to_dict()
        c_stat = case_stats.get(p.plan_id, None)
        d_stat = defect_stats.get(p.plan_id, None)
        r_stat = release_stats.get(p.plan_id, None)
        
        total_cases = c_stat.total if c_stat else 0
        executed = c_stat.executed if c_stat else 0
        
        total_defects = d_stat.total if d_stat else 0
        
        # 测试进度 = 已执行用例数 / 总用例数 × 100%
        p_dict['progress'] = round((executed / total_cases * 100), 2) if total_cases > 0 else 0
        p_dict['release_name'] = r_stat if r_stat else None
        response.append(p_dict)
        
    return response

@router.get("/versions", response_model=dict)
async def get_test_plan_versions(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """获取所有测试计划的版本列表"""
    stmt = select(distinct(TestPlan.version)).where(TestPlan.version.is_not(None))
    result = await db.execute(stmt)
    versions = result.scalars().all()
    # Filter out empty strings if any
    version_list = [v for v in versions if v]
    return {"code": 200, "data": version_list, "msg": "success"}

@router.get("/statistics", response_model=dict)
async def get_test_plan_statistics(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取测试计划统计信息（含项目空间权限过滤）

    权限规则：
      - 超级管理员：全量统计
      - 普通用户：仅统计其可访问项目空间范围内的测试计划

    Args:
        db: 数据库会话
        current_user: 当前登录用户

    Returns:
        按状态、按项目的测试计划数量及"我的计划"数量统计
    """
    # 计算可访问项目范围
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # 无任何可访问项目，直接返回全零统计
    if accessible_project_ids is not None and not accessible_project_ids:
        return {"code": 200, "msg": "success", "data": {
            "all": 0, "running": 0, "closed": 0, "my": 0, "projects": []
        }}

    # 1. 按状态统计（含权限过滤）
    stmt_status = select(TestPlan.status, func.count(TestPlan.plan_id)).where(TestPlan.del_flag == 0)
    if accessible_project_ids is not None:
        stmt_status = stmt_status.where(TestPlan.project_id.in_(accessible_project_ids))
    stmt_status = stmt_status.group_by(TestPlan.status)
    result_status = await db.execute(stmt_status)
    status_stats = result_status.all()
    status_data = {s[0]: s[1] for s in status_stats}
    
    # 2. 按项目统计（含权限过滤）
    stmt_project = select(
        PMProject.project_id,
        PMProject.project_name,
        func.count(TestPlan.plan_id)
    ).join(
        TestPlan, 
        PMProject.project_id == TestPlan.project_id
    ).where(TestPlan.del_flag == 0)
    if accessible_project_ids is not None:
        stmt_project = stmt_project.where(PMProject.project_id.in_(accessible_project_ids))
    stmt_project = stmt_project.group_by(PMProject.project_id, PMProject.project_name)
    result_project = await db.execute(stmt_project)
    project_stats = result_project.all()
    projects_data = [{"project_id": p[0], "project_name": p[1], "count": p[2]} for p in project_stats]
    
    # 3. 统计我的计划（含权限过滤）
    stmt_my = select(func.count(TestPlan.plan_id)).where(
        TestPlan.del_flag == 0,
        TestPlan.owner_id == current_user.user_id
    )
    if accessible_project_ids is not None:
        stmt_my = stmt_my.where(TestPlan.project_id.in_(accessible_project_ids))
    result_my = await db.execute(stmt_my)
    my_count = result_my.scalar() or 0
    
    # 4. 汇总
    total_count = sum(status_data.values())
    
    data = {
        "all": total_count,
        "running": status_data.get(1, 0),
        "closed": status_data.get(0, 0),
        "my": my_count,
        "projects": projects_data
    }
    
    return {"code": 200, "msg": "success", "data": data}

@router.post("/create", response_model=TestPlanResponse)
async def create_test_plan(
    plan_in: TestPlanCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    # 处理多选负责人字段：owner_ids → JSON序列化，同步首个值到 owner_id
    actual_owner_id = plan_in.owner_id
    actual_owner_ids = None
    if plan_in.owner_ids:
        actual_owner_ids = serialize_ids_field(plan_in.owner_ids)
        actual_owner_id = sync_ids_to_single(actual_owner_ids) or plan_in.owner_id

    new_plan = TestPlan(
        plan_name=plan_in.plan_name,
        version=plan_in.version,
        status=plan_in.status,
        project_id=plan_in.project_id,
        owner_id=actual_owner_id,
        owner_ids=actual_owner_ids,
        start_time=plan_in.start_time,
        end_time=plan_in.end_time,
        remark=plan_in.remark,
        create_by=current_user.nickname or current_user.username,
        associated_case_ids=plan_in.associated_case_ids
    )
    db.add(new_plan)
    await db.commit()
    await db.refresh(new_plan)
    
    # Update TestCase.plan_id if associated_case_ids is provided
    if plan_in.associated_case_ids:
        stmt = update(TestCase).where(TestCase.case_id.in_(plan_in.associated_case_ids)).values(plan_id=new_plan.plan_id)
        await db.execute(stmt)
        await db.commit()
    
    stmt = select(TestPlan).options(joinedload(TestPlan.owner)).options(joinedload(TestPlan.project)).where(TestPlan.plan_id == new_plan.plan_id)
    result = await db.execute(stmt)
    new_plan = result.scalar_one()
    
    return new_plan.to_dict()

@router.put("/update", response_model=TestPlanResponse)
async def update_test_plan(
    plan_in: TestPlanUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新测试计划（含负责人转单检测）
    """
    stmt = select(TestPlan).where(TestPlan.plan_id == plan_in.plan_id)
    result = await db.execute(stmt)
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="测试计划不存在")
        
    update_data = plan_in.dict(exclude_unset=True)
    if 'plan_id' in update_data:
        del update_data['plan_id']

    # 提取转单说明（不写入数据库）
    transfer_remark = update_data.pop('transfer_remark', None) or ''

    # 多选人员字段处理：_ids → JSON 序列化，同步首个值到 _id
    if 'owner_ids' in update_data:
        update_data['owner_ids'] = serialize_ids_field(update_data['owner_ids'])
        update_data['owner_id'] = sync_ids_to_single(update_data.get('owner_ids'))

    # === 负责人变更检测与日志记录 ===
    changed_members = {}
    if 'owner_id' in update_data:
        old_owner_id = plan.owner_id
        new_owner_id = update_data['owner_id']
        if old_owner_id != new_owner_id:
            old_name, new_name = '', ''
            if old_owner_id:
                old_user = await db.execute(select(SysUser).where(SysUser.user_id == old_owner_id))
                old_user = old_user.scalar_one_or_none()
                old_name = old_user.nickname if old_user else str(old_owner_id)
            if new_owner_id:
                new_user = await db.execute(select(SysUser).where(SysUser.user_id == new_owner_id))
                new_user = new_user.scalar_one_or_none()
                new_name = new_user.nickname if new_user else str(new_owner_id)
            changed_members['owner_id'] = {
                'label': '测试负责人',
                'old_id': old_owner_id, 'old_name': old_name,
                'new_id': new_owner_id, 'new_name': new_name,
            }
            db.add(PMMemberChangeLog(
                entity_type='test_plan',
                entity_id=plan.plan_id,
                field_name='owner_id',
                field_label='测试负责人',
                old_user_id=old_owner_id,
                old_user_name=old_name,
                new_user_id=new_owner_id,
                new_user_name=new_name,
                operator_id=current_user.user_id,
                operator_name=current_user.nickname or current_user.username,
                remark=transfer_remark,
            ))

    update_data['update_by'] = current_user.nickname or current_user.username
    stmt = update(TestPlan).where(TestPlan.plan_id == plan_in.plan_id).values(**update_data)
    await db.execute(stmt)
    
    # 更新关联用例
    if 'associated_case_ids' in update_data:
        case_ids = update_data['associated_case_ids'] or []
        
        if case_ids:
            stmt = update(TestCase).where(TestCase.case_id.in_(case_ids)).values(plan_id=plan.plan_id)
            await db.execute(stmt)
        
        if case_ids:
             stmt = update(TestCase).where(TestCase.plan_id == plan.plan_id).where(TestCase.case_id.notin_(case_ids)).values(plan_id=None)
        else:
             stmt = update(TestCase).where(TestCase.plan_id == plan.plan_id).values(plan_id=None)
        await db.execute(stmt)
        
    await db.commit()

    # 负责人变更时触发自动化事件
    if changed_members:
        try:
            await AutomationService.trigger_event(
                'test_plan:assign',
                {
                    'plan_id': plan.plan_id,
                    'trigger': 'test_plan_update',
                    'changed_members': changed_members,
                    'transfer_remark': transfer_remark,
                },
                db,
                current_user.nickname or current_user.username
            )
        except Exception:
            pass  # 事件触发失败不影响主流程
    
    stmt = select(TestPlan).options(joinedload(TestPlan.owner)).options(joinedload(TestPlan.project)).where(TestPlan.plan_id == plan_in.plan_id)
    result = await db.execute(stmt)
    updated_plan = result.scalar_one()
    
    return updated_plan.to_dict()

@router.delete("/delete/{plan_id}")
async def delete_test_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    stmt = select(TestPlan).where(TestPlan.plan_id == plan_id)
    result = await db.execute(stmt)
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="测试计划不存在")
        
    plan.del_flag = 1
    await db.commit()
    return {"code": 200, "msg": "删除成功"}
