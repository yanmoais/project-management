from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, update, delete, func, or_, and_
from sqlalchemy.orm import joinedload
from typing import List, Optional, Union
from datetime import datetime
from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.models.test_mgt_models import TestCase, PMTestCaseModule, TestCaseLog, TestPlan
from backend_fastapi.models.pm_models import PMRequirement, PMProject, PMSubRequirement
from backend_fastapi.models.release_models import PMReleaseRequirement, PMReleasePlan
from backend_fastapi.routes.TestMgt.schemas import TestCaseCreate, TestCaseUpdate, TestCaseResponse, TestCaseBatchClone
from backend_fastapi.services.automation_service import AutomationService
from backend_fastapi.core.utils import fix_last_comment_time
from backend_fastapi.utils.space_permission_utils import calc_accessible_project_ids
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["测试用例管理"])

@router.get("/list")
async def get_test_case_list(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
    case_name: Optional[str] = None,
    plan_id: Optional[int] = None,
    project_id: Optional[int] = None,
    create_by: Optional[str] = None,
    case_level: Optional[str] = None,
    req_id: Optional[int] = None,
    sub_req_id: Optional[int] = None,
    case_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    case_status: Optional[int] = None,
    case_type: Optional[int] = None
):
    """
    获取测试用例列表（含项目空间权限过滤）

    权限规则：
      - 超级管理员：全量可见（不受空间限制）
      - 普通用户：仅可见其通过项目空间有权访问的项目下的测试用例

    Args:
        db: 数据库会话
        current_user: 当前登录用户
        case_name: 用例名称关键词（可选）
        plan_id: 所属测试计划ID（可选）
        project_id: 项目ID（可选）
        create_by: 创建人（可选，传 "me" 表示当前用户）
        case_level: 用例等级（可选）
        req_id: 关联需求ID（可选）
        case_id: 用例ID（可选）
        start_date: 开始日期（YYYY-MM-DD，可选）
        end_date: 结束日期（YYYY-MM-DD，可选）
        case_status: 用例状态（可选）
        case_type: 用例类型（可选）

    Returns:
        测试用例列表
    """
    # ----------------------------------------------------------------
    # 第一步：计算可访问项目范围（权限链路：项目空间 → 项目）
    # ----------------------------------------------------------------
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # 无任何可访问项目，立即返回空结果
    if accessible_project_ids is not None and not accessible_project_ids:
        return {"code": 200, "msg": "success", "data": []}

    # ----------------------------------------------------------------
    # 第二步：构建基础查询（含空间权限范围限制）
    # ----------------------------------------------------------------
    stmt = select(TestCase).where(TestCase.del_flag == 0).order_by(desc(TestCase.create_time))
        
    if plan_id:
        stmt = stmt.where(TestCase.plan_id == plan_id)
        
    if project_id:
        # 指定了项目：校验该项目是否在可访问范围内
        if accessible_project_ids is not None and project_id not in accessible_project_ids:
            return {"code": 200, "msg": "success", "data": []}
        stmt = stmt.where(TestCase.project_id == project_id)
    else:
        # 未指定项目：按可访问项目范围全局过滤
        # 同时包含 project_id 为 NULL 的未关联用例（如从 XMind/Excel 导入但尚未绑定项目的用例）
        # 所有 CRUD 权限由菜单权限控制，不做创建人可见的数据权限限制
        if accessible_project_ids is not None:
            stmt = stmt.where(
                or_(
                    TestCase.project_id.in_(accessible_project_ids),
                    TestCase.project_id.is_(None),
                )
            )

    if case_level:
        stmt = stmt.where(TestCase.case_level == case_level)

    if case_status is not None:
        stmt = stmt.where(TestCase.case_status == case_status)

    if case_type is not None:
        stmt = stmt.where(TestCase.case_type == case_type)
    
    if req_id:
        stmt = stmt.where(TestCase.req_id == req_id)

    if sub_req_id:
        stmt = stmt.where(TestCase.sub_req_id == sub_req_id)

    if case_id:
        stmt = stmt.where(TestCase.case_id == case_id)
        
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            stmt = stmt.where(TestCase.create_time >= start_dt)
        except ValueError:
            pass
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            stmt = stmt.where(TestCase.create_time <= end_dt)
        except ValueError:
            pass

    if create_by:
        # Check against nickname or username as create_by stores display name
        # If create_by is passed as "me", we check current user
        if create_by == "me":
             stmt = stmt.where(
                 (TestCase.create_by == current_user.nickname) | 
                 (TestCase.create_by == current_user.username)
             )
        else:
             stmt = stmt.where(TestCase.create_by == create_by)
        
    stmt = stmt.options(
        joinedload(TestCase.plan), 
        joinedload(TestCase.project),
        joinedload(TestCase.module),
        joinedload(TestCase.requirement),
        joinedload(TestCase.sub_requirement)
    )
    result = await db.execute(stmt)
    cases = result.scalars().unique().all()

    # ----------------------------------------------------------------
    # 批量查询发版计划名称（避免 JOIN 与 joinedload 的干扰问题）
    # 优先级：sub_req_id > req_id；若 sub_req_id 对应的发版计划不存在，再回退到 req_id
    # ----------------------------------------------------------------
    req_ids = list({c.req_id for c in cases if c.req_id})
    sub_req_ids = list({c.sub_req_id for c in cases if c.sub_req_id})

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
        for _req_id, _rname in (await db.execute(rr_stmt)).all():
            req_release_map.setdefault(_req_id, []).append(_rname)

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
        for _sub_id, _rname in (await db.execute(srr_stmt)).all():
            sub_release_map.setdefault(_sub_id, []).append(_rname)

    data = []
    for case_obj in cases:
        c_dict = case_obj.to_dict()
        # 有子需求关联时优先用子需求的发版计划，否则用父需求的发版计划
        if case_obj.sub_req_id and sub_release_map.get(case_obj.sub_req_id):
            names = sub_release_map.get(case_obj.sub_req_id, [])
        elif case_obj.req_id:
            names = req_release_map.get(case_obj.req_id, [])
        else:
            names = []
        c_dict['release_name'] = '，'.join(names) if names else None
        data.append(c_dict)

    return {"code": 200, "msg": "success", "data": data}

@router.get("/statistics", response_model=dict)
async def get_test_case_statistics(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取测试用例统计信息（含项目空间权限过滤）

    权限规则：
      - 超级管理员：全量统计
      - 普通用户：仅统计其可访问项目空间范围内的测试用例

    Args:
        db: 数据库会话
        current_user: 当前登录用户

    Returns:
        按类型、按项目的用例数量及"我的用例"数量统计
    """

    # 计算可访问项目范围
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # 无任何可访问项目，直接返回全零统计
    if accessible_project_ids is not None and not accessible_project_ids:
        return {"code": 200, "msg": "success", "data": {
            "all": 0, "type_1": 0, "type_2": 0, "type_3": 0,
            "type_4": 0, "my": 0, "projects": []
        }}

    # 1. 按类型统计（含权限过滤）
    stmt_type = select(TestCase.case_type, func.count(TestCase.case_id)).where(TestCase.del_flag == 0)
    if accessible_project_ids is not None:
        stmt_type = stmt_type.where(
            or_(
                TestCase.project_id.in_(accessible_project_ids),
                TestCase.project_id.is_(None),
            )
        )
    stmt_type = stmt_type.group_by(TestCase.case_type)
    result_type = await db.execute(stmt_type)
    type_stats = result_type.all()
    type_data = {t[0]: t[1] for t in type_stats}
    
    # 2. 按项目统计（含权限过滤）
    stmt_project = select(
        PMProject.project_id,
        PMProject.project_name,
        func.count(TestCase.case_id)
    ).join(
        TestCase, 
        PMProject.project_id == TestCase.project_id
    ).where(
        TestCase.del_flag == 0
    )
    if accessible_project_ids is not None:
        stmt_project = stmt_project.where(PMProject.project_id.in_(accessible_project_ids))
    stmt_project = stmt_project.group_by(PMProject.project_id, PMProject.project_name)
    result_project = await db.execute(stmt_project)
    project_stats = result_project.all()
    projects_data = [{"project_id": p[0], "project_name": p[1], "count": p[2]} for p in project_stats]
    
    # 3. 统计我的用例（含权限过滤）
    stmt_my = select(func.count(TestCase.case_id)).where(
        TestCase.del_flag == 0,
        or_(
            TestCase.create_by == current_user.nickname,
            TestCase.create_by == current_user.username
        )
    )
    if accessible_project_ids is not None:
        stmt_my = stmt_my.where(
            or_(
                TestCase.project_id.in_(accessible_project_ids),
                TestCase.project_id.is_(None),
            )
        )
    result_my = await db.execute(stmt_my)
    my_count = result_my.scalar() or 0
    
    # 4. 汇总
    total_count = sum(type_data.values())
    
    data = {
        "all": total_count,
        "type_1": type_data.get(1, 0), # 功能
        "type_2": type_data.get(2, 0), # 性能
        "type_3": type_data.get(3, 0), # 安全
        "type_4": type_data.get(4, 0), # 回归
        "my": my_count,
        "projects": projects_data
    }
    
    return {"code": 200, "msg": "success", "data": data}

@router.get("/directory/list")
async def get_test_case_directory_list(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """获取测试用例目录列表"""
    stmt = select(PMTestCaseModule).order_by(PMTestCaseModule.module_id)
    result = await db.execute(stmt)
    modules = result.scalars().all()
    
    data = [{"value": m.module_id, "label": m.module_name} for m in modules]
    
    return {"code": 200, "msg": "success", "data": data}

# Helper function to handle module creation
async def handle_module_creation(db: AsyncSession, module_val: Optional[Union[int, str]], project_id: Optional[int]) -> Optional[int]:
    if module_val is None:
        return None
    
    if isinstance(module_val, int):
        return module_val
        
    if isinstance(module_val, str):
        # Check if module exists
        stmt = select(PMTestCaseModule).where(PMTestCaseModule.module_name == module_val)
        if project_id:
            stmt = stmt.where(PMTestCaseModule.project_id == project_id)
            
        result = await db.execute(stmt)
        existing_module = result.scalar_one_or_none()
        
        if existing_module:
            return existing_module.module_id
            
        # Create new module
        new_module = PMTestCaseModule(
            module_name=module_val,
            project_id=project_id
        )
        db.add(new_module)
        await db.commit()
        await db.refresh(new_module)
        return new_module.module_id
        
    return None

@router.post("/create")
async def create_test_case(
    case_in: TestCaseCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    # Handle module_id (create if string)
    module_id = await handle_module_creation(db, case_in.module_id, case_in.project_id)

    # Logic to generate case_code
    stmt = select(TestCase.case_code).order_by(desc(TestCase.case_code)).limit(1)
    result = await db.execute(stmt)
    last_case_code = result.scalar_one_or_none()
    
    if last_case_code and last_case_code.isdigit():
        new_case_code = str(int(last_case_code) + 1)
    else:
        new_case_code = "100000001"
        
    new_case = TestCase(
        case_code=new_case_code,
        case_name=case_in.case_name,
        case_type=case_in.case_type,
        case_level=case_in.case_level,
        project_id=case_in.project_id,
        module_id=module_id,
        req_id=case_in.req_id,
        sub_req_id=case_in.sub_req_id,
        plan_id=case_in.plan_id,
        remark=case_in.remark,
        pre_condition=case_in.pre_condition,
        steps=case_in.steps,
        expected_result=case_in.expected_result,
        create_by=current_user.nickname or current_user.username
    )
    db.add(new_case)
    await db.commit()
    await db.refresh(new_case)
    
    stmt = select(TestCase).options(
        joinedload(TestCase.plan), 
        joinedload(TestCase.project),
        joinedload(TestCase.module),
        joinedload(TestCase.requirement),
        joinedload(TestCase.sub_requirement)
    ).where(TestCase.case_id == new_case.case_id)
    result = await db.execute(stmt)
    new_case = result.scalar_one()
    
    return {"code": 200, "msg": "创建成功", "data": new_case.to_dict()}

@router.put("/update")
async def update_test_case(
    case_in: TestCaseUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    stmt = select(TestCase).options(
        joinedload(TestCase.plan), 
        joinedload(TestCase.project),
        joinedload(TestCase.module),
        joinedload(TestCase.requirement),
        joinedload(TestCase.sub_requirement)
    ).where(TestCase.case_id == case_in.case_id)
    result = await db.execute(stmt)
    case = result.scalar_one_or_none()
    
    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在")
    
    # Handle module_id if present
    if case_in.module_id is not None:
        case_in.module_id = await handle_module_creation(db, case_in.module_id, case_in.project_id or case.project_id)
        
    update_data = case_in.dict(exclude_unset=True)
    if 'case_id' in update_data:
        del update_data['case_id']

    # 状态从"未执行"变为其他状态时，记录执行时间
    if 'case_status' in update_data:
        new_status = update_data['case_status']
        old_status = case.case_status
        if old_status == 0 and new_status != 0 and case.executed_at is None:
            update_data['executed_at'] = datetime.now()
        # 状态重置为"未执行"时，清空执行时间
        if new_status == 0:
            update_data['executed_at'] = None
        
    # 修复评论时间为北京时间
    if 'comments' in update_data:
        update_data['comments'] = fix_last_comment_time(update_data['comments'])
        
    # Log changes
    tracked_fields = {
        'case_name': '用例名称',
        'case_type': '用例类型',
        'case_status': '用例状态',
        'case_level': '用例等级',
        'req_id': '关联父需求',
        'sub_req_id': '关联子需求',
        'plan_id': '所属计划',
        'module_id': '所属模块',
        'pre_condition': '前置条件',
        'steps': '执行步骤',
        'expected_result': '预期结果',
        'remark': '备注'
    }
    
    # Enums Map
    CASE_TYPE_MAP = {1: '功能测试', 2: '性能测试', 3: '安全性测试', 4: '回归测试', 5: '其他'}
    CASE_STATUS_MAP = {0: '未执行', 1: '通过', 2: '阻塞', 3: '失败', 4: '遗留'}
    
    current_user_name = current_user.nickname or current_user.username
    
    for field, label in tracked_fields.items():
        if field in update_data:
            new_val = update_data[field]
            old_val = getattr(case, field)
            
            # Simple comparison (convert to str to handle int/str diffs)
            if str(new_val) != str(old_val) and not (new_val is None and old_val is None):
                 operation_type = f"修改{label}"
                 if field == 'case_status':
                     operation_type = '状态变更'
                 
                 old_display = str(old_val) if old_val is not None else ''
                 new_display = str(new_val) if new_val is not None else ''

                 # Handle Enums
                 if field == 'case_type':
                     old_display = CASE_TYPE_MAP.get(old_val, str(old_val))
                     new_display = CASE_TYPE_MAP.get(new_val, str(new_val))
                 elif field == 'case_status':
                     old_display = CASE_STATUS_MAP.get(old_val, str(old_val))
                     new_display = CASE_STATUS_MAP.get(new_val, str(new_val))
                 
                 # Handle Foreign Keys
                 elif field == 'plan_id':
                     old_display = case.plan.plan_name if case.plan else (str(old_val) if old_val else '')
                     if new_val:
                         res = await db.execute(select(TestPlan.plan_name).where(TestPlan.plan_id == new_val))
                         name = res.scalar_one_or_none()
                         new_display = name if name else str(new_val)
                     else:
                         new_display = ''
                 elif field == 'module_id':
                     old_display = case.module.module_name if case.module else (str(old_val) if old_val else '')
                     if new_val:
                         res = await db.execute(select(PMTestCaseModule.module_name).where(PMTestCaseModule.module_id == new_val))
                         name = res.scalar_one_or_none()
                         new_display = name if name else str(new_val)
                     else:
                         new_display = ''
                 elif field == 'req_id':
                     old_display = case.requirement.req_code if case.requirement else (str(old_val) if old_val else '')
                     if new_val:
                         res = await db.execute(select(PMRequirement.req_code).where(PMRequirement.req_id == new_val))
                         name = res.scalar_one_or_none()
                         new_display = name if name else str(new_val)
                     else:
                         new_display = ''
                 elif field == 'sub_req_id':
                     old_display = case.sub_requirement.sub_req_code if getattr(case, 'sub_requirement', None) else (str(old_val) if old_val else '')
                     if new_val:
                         res = await db.execute(select(PMSubRequirement.sub_req_code).where(PMSubRequirement.sub_req_id == new_val))
                         name = res.scalar_one_or_none()
                         new_display = name if name else str(new_val)
                     else:
                         new_display = ''
                 elif field == 'project_id':
                     old_display = case.project.project_name if case.project else (str(old_val) if old_val else '')
                     if new_val:
                         res = await db.execute(select(PMProject.project_name).where(PMProject.project_id == new_val))
                         name = res.scalar_one_or_none()
                         new_display = name if name else str(new_val)
                     else:
                         new_display = ''

                 log = TestCaseLog(
                     case_id=case.case_id,
                     operator=current_user_name,
                     operation_type=operation_type,
                     old_value=old_display,
                     new_value=new_display,
                     operate_time=datetime.now()
                 )
                 db.add(log)
        
    stmt = update(TestCase).where(TestCase.case_id == case_in.case_id).values(**update_data)
    await db.execute(stmt)
    await db.commit()
    
    # 触发自动化助手 - 测试用例更新事件
    if 'comments' in update_data:
        # 如果是评论更新，触发评论事件
        await AutomationService.trigger_event(
            'test_case:comment',
            {'case_id': case.case_id, 'trigger': 'test_case_comment'},
            db,
            current_user_name
        )

    stmt = select(TestCase).options(
        joinedload(TestCase.plan), 
        joinedload(TestCase.project),
        joinedload(TestCase.module),
        joinedload(TestCase.requirement)
    ).where(TestCase.case_id == case_in.case_id)
    result = await db.execute(stmt)
    updated_case = result.scalar_one()

    # 测试用例状态变更后，检查关联需求的 all_children_status 触发条件
    if 'case_status' in update_data and case.req_id:
        try:
            from backend_fastapi.services.workflow_transition_service import WorkflowTransitionService
            _wf_transition = WorkflowTransitionService()
            await _wf_transition.check_children_status_trigger(
                db, 'requirement', case.req_id
            )
        except Exception as e:
            logger.warning(f"[工作流触发] 测试用例状态变更后检查触发条件异常: {e}")
    
    return {"code": 200, "msg": "更新成功", "data": updated_case.to_dict()}

@router.get("/logs/{case_id}")
async def get_test_case_logs(
    case_id: int,
    page: int = 1,
    page_size: int = 10,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    # Get total count
    count_stmt = select(func.count(TestCaseLog.log_id)).where(TestCaseLog.case_id == case_id)
    count_res = await db.execute(count_stmt)
    total = count_res.scalar_one()

    # Get paginated data
    stmt = select(TestCaseLog).where(TestCaseLog.case_id == case_id)\
        .order_by(desc(TestCaseLog.operate_time))\
        .offset((page - 1) * page_size)\
        .limit(page_size)
    result = await db.execute(stmt)
    logs = result.scalars().all()
    
    return {
        "code": 200, 
        "msg": "success", 
        "data": {
            "items": [log.to_dict() for log in logs],
            "total": total,
            "page": page,
            "page_size": page_size
        }
    }

@router.delete("/delete/{case_id}")
async def delete_test_case(
    case_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    stmt = select(TestCase).where(TestCase.case_id == case_id)
    result = await db.execute(stmt)
    case = result.scalar_one_or_none()
    
    if not case:
        raise HTTPException(status_code=404, detail="测试用例不存在")
        
    case.del_flag = 1
    await db.commit()
    return {"code": 200, "msg": "删除成功"}

@router.post("/batch_clone")
async def batch_clone_test_case(
    clone_in: TestCaseBatchClone,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    stmt = select(TestCase).where(TestCase.case_id.in_(clone_in.case_ids))
    result = await db.execute(stmt)
    source_cases = result.scalars().all()
    
    if not source_cases:
        raise HTTPException(status_code=404, detail="未找到选中的测试用例")
        
    new_cases = []
    # Logic to generate case_code for batch
    # Find max case_code first
    stmt = select(TestCase.case_code).order_by(desc(TestCase.case_code)).limit(1)
    result = await db.execute(stmt)
    last_case_code = result.scalar_one_or_none()
    
    start_code_num = 100000001
    if last_case_code and last_case_code.isdigit():
        start_code_num = int(last_case_code) + 1
        
    for i, src_case in enumerate(source_cases):
        new_case_code = str(start_code_num + i)
        
        new_case = TestCase(
            case_code=new_case_code,
            case_name=src_case.case_name,
            case_type=4,  # 强制设置为回归测试
            case_level=src_case.case_level,
            case_status=0,  # 重置为未执行
            project_id=src_case.project_id,
            module_id=src_case.module_id,
            req_id=src_case.req_id,
            sub_req_id=src_case.sub_req_id,
            plan_id=clone_in.plan_id, # 关联到新计划
            remark=src_case.remark,
            pre_condition=src_case.pre_condition,
            steps=src_case.steps,
            expected_result=src_case.expected_result,
            create_by=current_user.nickname or current_user.username,
            create_time=datetime.now(),
            update_time=datetime.now()
        )
        db.add(new_case)
        new_cases.append(new_case)
    
    await db.commit()
    
    return {"code": 200, "msg": f"成功克隆 {len(new_cases)} 个用例", "data": [c.case_id for c in new_cases]}

@router.post("/associate")
async def associate_test_case(
    assoc_in: TestCaseBatchClone,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    关联测试用例到计划，智能判断是绑定还是克隆：
    1. 若用例属于其他计划 -> 克隆
    2. 若用例无计划且状态为未执行 -> 绑定
    3. 若用例无计划且状态不为未执行 -> 克隆
    """
    stmt = select(TestCase).where(TestCase.case_id.in_(assoc_in.case_ids))
    result = await db.execute(stmt)
    source_cases = result.scalars().all()
    
    if not source_cases:
        raise HTTPException(status_code=404, detail="未找到选中的测试用例")
        
    new_cases = []
    updated_count = 0
    
    # 预先获取最新的 case_code 用于克隆
    stmt = select(TestCase.case_code).order_by(desc(TestCase.case_code)).limit(1)
    result = await db.execute(stmt)
    last_case_code = result.scalar_one_or_none()
    
    start_code_num = 100000001
    if last_case_code and last_case_code.isdigit():
        start_code_num = int(last_case_code) + 1
        
    clone_index = 0
    
    for src_case in source_cases:
        # 属于当前计划，跳过
        if src_case.plan_id == assoc_in.plan_id:
            continue
            
        should_clone = False
        
        # 1. 归属于其他计划 -> 克隆
        if src_case.plan_id is not None:
            should_clone = True
        # 3. 不归属任何计划但状态不为未执行 -> 克隆
        elif src_case.case_status != 0:
            should_clone = True
        # 2. 不归属任何计划且状态为未执行 -> 绑定 (should_clone = False)
        
        if should_clone:
            new_case_code = str(start_code_num + clone_index)
            clone_index += 1
            
            new_case = TestCase(
                case_code=new_case_code,
                case_name=src_case.case_name,
                case_type=4,  # 回归测试
                case_level=src_case.case_level,
                case_status=0,  # 未执行
                project_id=src_case.project_id,
                module_id=src_case.module_id,
                req_id=src_case.req_id,
                sub_req_id=src_case.sub_req_id,
                plan_id=assoc_in.plan_id,
                remark=src_case.remark,
                pre_condition=src_case.pre_condition,
                steps=src_case.steps,
                expected_result=src_case.expected_result,
                create_by=current_user.nickname or current_user.username,
                create_time=datetime.now(),
                update_time=datetime.now()
            )
            db.add(new_case)
            new_cases.append(new_case)
        else:
            # 直接绑定
            src_case.plan_id = assoc_in.plan_id
            src_case.update_time = datetime.now()
            updated_count += 1
            
    await db.commit()
    
    total_processed = len(new_cases) + updated_count
    return {
        "code": 200, 
        "msg": f"关联成功: 新增 {len(new_cases)} 个副本, 绑定 {updated_count} 个现有用例", 
        "data": {
            "cloned_ids": [c.case_id for c in new_cases],
            "updated_count": updated_count
        }
    }
