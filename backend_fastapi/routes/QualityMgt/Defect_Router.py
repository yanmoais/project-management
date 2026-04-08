from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update, desc, func, or_, and_
from typing import List, Optional
from datetime import datetime
import io
import csv
import logging
from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.models.pm_models import PMDefect, PMProject, PMModule, PMRequirement, PMMemberChangeLog
from backend_fastapi.models.test_mgt_models import TestCase
from backend_fastapi.models.release_models import PMReleasePlan, PMReleaseRequirement
from backend_fastapi.routes.QualityMgt.schemas import DefectCreate, DefectUpdate, DefectResponse
from backend_fastapi.services.automation_service import AutomationService
from backend_fastapi.core.utils import fix_last_comment_time, serialize_ids_field, sync_ids_to_single
from datetime import datetime, timedelta
from backend_fastapi.core.constants import DEFECT_STATUS_PROGRESS_MAP
from backend_fastapi.utils.LogManeger import *
from backend_fastapi.utils.space_permission_utils import calc_accessible_project_ids

router = APIRouter(tags=["缺陷管理"])

@router.get("/list", response_model=None)
async def get_defect_list(
    project_id: Optional[int] = None,
    defect_type: Optional[str] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    assignee_id: Optional[int] = None,
    reporter_id: Optional[str] = None,  # 支持逗号分隔的多个负责人ID
    case_id: Optional[int] = None,
    plan_id: Optional[int] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    search_term: Optional[str] = None,
    export: Optional[bool] = False,
    severity: Optional[str] = None,
    is_my: Optional[bool] = False,
    page: int = 1,
    page_size: int = 20,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取缺陷列表（含项目空间权限过滤）

    权限规则：
      - 超级管理员：全量可见（不受空间限制）
      - 普通用户：仅可见其通过项目空间（个人成员/部门授权/空间创建者）有权访问的项目下的缺陷

    Args:
        project_id: 项目ID（可选，未传则按权限全局过滤）
        defect_type: 缺陷类型
        status: 状态
        priority: 优先级
        assignee_id: 处理人ID
        reporter_id: 报告人ID
        case_id: 关联用例ID
        plan_id: 关联计划ID
        start_date: 开始日期（YYYY-MM-DD）
        end_date: 结束日期（YYYY-MM-DD）
        search_term: 关键词搜索（标题/缺陷编号）
        export: 是否导出CSV
        severity: 严重程度
        page: 页码
        page_size: 每页条数
        db: 数据库会话
        current_user: 当前登录用户

    Returns:
        分页缺陷列表或CSV流
    """
    # ----------------------------------------------------------------
    # 第一步：计算可访问项目范围（权限链路：项目空间 → 项目）
    # ----------------------------------------------------------------
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # ----------------------------------------------------------------
    # 第二步：构建基础查询（含空间权限范围限制）
    # ----------------------------------------------------------------
    stmt = select(
        PMDefect, 
        TestCase.case_name, 
        PMRequirement.title.label("req_title"),
        PMReleasePlan.release_name.label("release_name")
    ).outerjoin(
        TestCase, PMDefect.case_id == TestCase.case_id
    ).outerjoin(
        PMRequirement, PMDefect.linked_req_id == PMRequirement.req_id
    ).outerjoin(
        PMReleaseRequirement, or_(
            and_(TestCase.req_id == PMReleaseRequirement.req_id, PMReleaseRequirement.req_type == 'requirement', PMReleaseRequirement.is_primary == 1),
            and_(TestCase.sub_req_id == PMReleaseRequirement.sub_req_id, PMReleaseRequirement.req_type == 'sub_requirement', PMReleaseRequirement.is_primary == 1),
            and_(PMDefect.linked_req_id == PMReleaseRequirement.req_id, PMReleaseRequirement.req_type == 'requirement', PMReleaseRequirement.is_primary == 1)
        )
    ).outerjoin(
        PMReleasePlan, PMReleaseRequirement.release_id == PMReleasePlan.release_id
    ).where(PMDefect.del_flag == 0)

    # 项目范围过滤
    if project_id:
        # 指定了项目：校验该项目是否在可访问范围内
        if accessible_project_ids is not None and project_id not in accessible_project_ids:
            if export:
                output = io.StringIO()
                writer = csv.writer(output)
                writer.writerow(['ID', '标题', '类型', '状态', '优先级', '严重程度', '创建人', '创建时间'])
                output.seek(0)
                return StreamingResponse(
                    iter([output.getvalue()]),
                    media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=defects.csv"}
                )
            return {'code': 200, 'msg': 'success', 'data': {'items': [], 'total': 0, 'page': page, 'page_size': page_size}}
        stmt = stmt.where(PMDefect.project_id == project_id)
    else:
        # 未指定项目：按可访问项目范围全局过滤
        # 同时包含 project_id 为 NULL 的未关联缺陷（如导入场景），仅展示当前用户自己创建的
        if accessible_project_ids is not None:
            stmt = stmt.where(
                or_(
                    PMDefect.project_id.in_(accessible_project_ids),
                    and_(
                        PMDefect.project_id.is_(None),
                        or_(
                            PMDefect.create_by == current_user.nickname,
                            PMDefect.create_by == current_user.username,
                        )
                    )
                )
            )
    if defect_type:
        # 支持逗号分隔的多值筛选，如 defect_type="功能缺陷,UI缺陷"
        dt_list = [d.strip() for d in defect_type.split(',') if d.strip()]
        if len(dt_list) > 1:
            stmt = stmt.where(PMDefect.defect_type.in_(dt_list))
        else:
            stmt = stmt.where(PMDefect.defect_type == dt_list[0])
    if status:
        # 支持逗号分隔的多值筛选
        status_list = [s.strip() for s in status.split(',') if s.strip()]
        if len(status_list) > 1:
            stmt = stmt.where(PMDefect.status.in_(status_list))
        else:
            stmt = stmt.where(PMDefect.status == status_list[0])
    if priority:
        # 支持逗号分隔的多值筛选
        priority_list = [p.strip() for p in priority.split(',') if p.strip()]
        if len(priority_list) > 1:
            stmt = stmt.where(PMDefect.priority.in_(priority_list))
        else:
            stmt = stmt.where(PMDefect.priority == priority_list[0])
    if assignee_id:
        stmt = stmt.where(PMDefect.assignee_id == assignee_id)
    if reporter_id:
        # 支持逗号分隔的多值筛选
        reporter_list = [int(r.strip()) for r in str(reporter_id).split(',') if r.strip().isdigit()]
        if len(reporter_list) > 1:
            stmt = stmt.where(PMDefect.reporter_id.in_(reporter_list))
        elif len(reporter_list) == 1:
            stmt = stmt.where(PMDefect.reporter_id == reporter_list[0])
    if severity:
        # 支持逗号分隔的多值筛选
        severity_list = [sv.strip() for sv in severity.split(',') if sv.strip()]
        if len(severity_list) > 1:
            stmt = stmt.where(PMDefect.severity.in_(severity_list))
        else:
            stmt = stmt.where(PMDefect.severity == severity_list[0])
    if start_date:
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d')
            stmt = stmt.where(PMDefect.create_time >= start_dt)
        except ValueError:
            pass
    if end_date:
        try:
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').replace(hour=23, minute=59, second=59)
            stmt = stmt.where(PMDefect.create_time <= end_dt)
        except ValueError:
            pass

    if search_term:
        stmt = stmt.where(or_(
            PMDefect.title.like(f"%{search_term}%"),
            PMDefect.defect_code.like(f"%{search_term}%")
        ))
        
    if is_my:
        stmt = stmt.where(or_(
            PMDefect.reporter_id == current_user.user_id,
            PMDefect.assignee_id == current_user.user_id
        ))
    
    # Export logic
    if export:
        stmt = stmt.order_by(desc(PMDefect.create_time))
        result = await db.execute(stmt)
        defects = result.scalars().all()
        
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['ID', '标题', '类型', '状态', '优先级', '严重程度', '创建人', '创建时间'])
        for d in defects:
            writer.writerow([
                d.defect_code, 
                d.title, 
                d.defect_type, 
                d.status, 
                d.priority, 
                d.severity,
                d.create_by, 
                d.create_time.strftime('%Y-%m-%d %H:%M:%S') if d.create_time else ''
            ])
        
        output.seek(0)
        return StreamingResponse(
            iter([output.getvalue()]), 
            media_type="text/csv", 
            headers={"Content-Disposition": "attachment; filename=defects.csv"}
        )

    # 计算总数（先对 distinct defect_id 子查询再 count，防止多重 JOIN 产生重复行导致总数虚高）
    stmt_subq = stmt.subquery()
    count_stmt = select(func.count()).select_from(
        select(stmt_subq.c.defect_id).distinct()
    )
    count_result = await db.execute(count_stmt)
    total = count_result.scalar()
    
    # 排序和分页
    stmt = stmt.order_by(desc(PMDefect.create_time))
    stmt = stmt.offset((page - 1) * page_size).limit(page_size)
    
    result = await db.execute(stmt)
    defects_with_data = result.all()
    
    # 按 defect_id 去重（多重 OR OUTER JOIN 可能导致同一条缺陷匹配多行发版需求，产生重复）
    seen_ids = set()
    items = []
    for defect, case_name, req_title, release_name in defects_with_data:
        if defect.defect_id in seen_ids:
            continue
        seen_ids.add(defect.defect_id)
        d_dict = defect.to_dict()
        d_dict['case_name'] = case_name
        d_dict['req_title'] = req_title
        d_dict['release_name'] = release_name
        items.append(d_dict)

    return {
        'code': 200, 
        'msg': 'success', 
        'data': {
            'items': items,
            'total': total,
            'page': page,
            'page_size': page_size
        }
    }

@router.post("/create", response_model=dict)
async def create_defect(
    defect_in: DefectCreate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建缺陷
    """
    import traceback
    try:
        return await _create_defect_impl(defect_in, db, current_user)
    except Exception as e:
        log_info(f"[create_defect] 创建缺陷异常: {e}\n{traceback.format_exc()}")
        raise

async def _create_defect_impl(defect_in, db, current_user):
    """
    创建缺陷内部实现（带完整异常日志）
    """
    # 处理模块即时创建
    final_module_id = None
    if defect_in.module_id is not None:
        if isinstance(defect_in.module_id, int):
            final_module_id = defect_in.module_id
        elif isinstance(defect_in.module_id, str):
            if defect_in.module_id.isdigit():
                final_module_id = int(defect_in.module_id)
            else:
                # 尝试查找是否存在同名模块
                stmt = select(PMModule).where(
                    PMModule.module_name == defect_in.module_id,
                    PMModule.project_id == defect_in.project_id
                )
                result = await db.execute(stmt)
                existing_module = result.scalar_one_or_none()
                
                if existing_module:
                    final_module_id = existing_module.module_id
                else:
                    # 创建新模块
                    new_module = PMModule(
                        module_name=defect_in.module_id,
                        project_id=defect_in.project_id,
                        description=f"Auto created for defect",
                        create_by=current_user.username
                    )
                    db.add(new_module)
                    await db.flush() # 获取 ID 但不提交事务
                    final_module_id = new_module.module_id

    # 处理多选人员字段：assignee_ids/reporter_ids → JSON序列化，同步首个值到 assignee_id/reporter_id
    actual_assignee_id = defect_in.assignee_id
    actual_assignee_ids = None
    if defect_in.assignee_ids:
        actual_assignee_ids = serialize_ids_field(defect_in.assignee_ids)
        actual_assignee_id = sync_ids_to_single(actual_assignee_ids) or defect_in.assignee_id

    actual_reporter_id = defect_in.reporter_id or current_user.user_id
    actual_reporter_ids = None
    if defect_in.reporter_ids:
        actual_reporter_ids = serialize_ids_field(defect_in.reporter_ids)
        actual_reporter_id = sync_ids_to_single(actual_reporter_ids) or actual_reporter_id

    new_defect = PMDefect(
        title=defect_in.title,
        description=defect_in.description,
        project_id=defect_in.project_id,
        module_id=final_module_id,
        defect_type=defect_in.defect_type,
        severity=defect_in.severity,
        priority=defect_in.priority,
        status=defect_in.status,
        reporter_id=actual_reporter_id,
        reporter_ids=actual_reporter_ids,
        assignee_id=actual_assignee_id,
        assignee_ids=actual_assignee_ids,
        linked_req_id=defect_in.linked_req_id,
        linked_task_id=defect_in.linked_task_id,
        case_id=defect_in.case_id,
        environment=defect_in.environment,
        version=defect_in.version,
        due_date=defect_in.due_date,
        progress=defect_in.progress if defect_in.progress is not None else DEFECT_STATUS_PROGRESS_MAP.get(defect_in.status, 0),
        completed_at=defect_in.completed_at,
        create_by=current_user.nickname or current_user.username
    )
    db.add(new_defect)
    await db.commit()
    await db.refresh(new_defect)
    
    # 生成 defect_code (e.g. BUG-10001)
    new_defect.defect_code = f"BUG-{10000 + new_defect.defect_id}"
    db.add(new_defect)
    await db.commit()
    await db.refresh(new_defect)
    
    # 触发自动化助手 - 缺陷分配事件/创建事件
    try:
        if new_defect.assignee_id:
            await AutomationService.trigger_event(
                'defect:assign',
                {'defect_id': new_defect.defect_id, 'assignee_id': new_defect.assignee_id, 'trigger': 'defect_create'},
                db,
                current_user.nickname or current_user.username
            )
        else:
             await AutomationService.trigger_event(
                'defect:create',
                {'defect_id': new_defect.defect_id, 'trigger': 'defect_create'},
                db,
                current_user.nickname or current_user.username
            )
    except Exception as e:
        log_error(f"Failed to trigger automation event for defect {new_defect.defect_id}: {e}")
    
    return {'code': 200, 'msg': 'success', 'data': new_defect.to_dict()}

@router.put("/update", response_model=dict)
async def update_defect(
    defect_in: DefectUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新缺陷
    """
    stmt = select(PMDefect).where(PMDefect.defect_id == defect_in.defect_id, PMDefect.del_flag == 0)
    result = await db.execute(stmt)
    defect = result.scalar_one_or_none()
    
    if not defect:
        return {'code': 404, 'msg': '缺陷不存在', 'data': None}
        
    update_data = defect_in.dict(exclude_unset=True)
    if 'defect_id' in update_data:
        del update_data['defect_id']
        
    # 处理模块即时创建/查找逻辑
    if 'module_id' in update_data:
        module_val = update_data['module_id']
        if module_val is not None:
            if isinstance(module_val, int):
                pass # 已经是 ID，无需处理
            elif isinstance(module_val, str):
                if module_val.isdigit():
                    update_data['module_id'] = int(module_val)
                else:
                    # 尝试查找是否存在同名模块
                    # 注意：更新时可能没有传 project_id，如果没传，使用 defect 原有的 project_id
                    current_project_id = update_data.get('project_id', defect.project_id)
                    
                    stmt_mod = select(PMModule).where(
                        PMModule.module_name == module_val,
                        PMModule.project_id == current_project_id
                    )
                    result_mod = await db.execute(stmt_mod)
                    existing_module = result_mod.scalar_one_or_none()
                    
                    if existing_module:
                        update_data['module_id'] = existing_module.module_id
                    else:
                        # 创建新模块
                        new_module = PMModule(
                            module_name=module_val,
                            project_id=current_project_id,
                            description=f"Auto created for defect update",
                            create_by=current_user.username
                        )
                        db.add(new_module)
                        await db.flush()
                        update_data['module_id'] = new_module.module_id
    
    # 提取转单说明（不写入数据库）
    transfer_remark = update_data.pop('transfer_remark', None) or ''

    # 捕获原始值用于变更检测
    old_assignee_id = defect.assignee_id
    old_reporter_id = defect.reporter_id
    old_status = defect.status

    update_data['update_by'] = current_user.nickname or current_user.username

    # "已解决"自动扭转为"待验证"：开发人员标记已解决后直接进入待验证状态
    if 'status' in update_data and update_data['status'] == 'Resolved':
        update_data['status'] = 'Verified'

    # 状态变更时自动更新进度（若进度未显式传入）
    if 'status' in update_data and 'progress' not in update_data:
        new_status = update_data['status']
        if new_status in DEFECT_STATUS_PROGRESS_MAP:
            update_data['progress'] = DEFECT_STATUS_PROGRESS_MAP[new_status]

    # 状态变更时独立处理实际完成时间（与 progress 是否显式传入无关）
    if 'status' in update_data:
        new_status = update_data['status']
        if new_status in ('Closed', 'Rejected'):
            # 变更至终态时记录实际完成时间（已有实际完成时间则不覆盖）
            if not defect.completed_at:
                update_data['completed_at'] = datetime.now()
        elif new_status in ('New', 'In_Progress', 'Reopened'):
            # 重新打开缺陷时清除实际完成时间
            update_data['completed_at'] = None

    # 多选人员字段处理：_ids → JSON 序列化，同步首个值到 _id
    _MULTI_PERSON_FIELDS_DEFECT = {
        'assignee_ids': 'assignee_id',
        'reporter_ids': 'reporter_id',
    }
    for ids_field, id_field in _MULTI_PERSON_FIELDS_DEFECT.items():
        if ids_field in update_data:
            update_data[ids_field] = serialize_ids_field(update_data[ids_field])
            update_data[id_field] = sync_ids_to_single(update_data.get(ids_field))

    for key, value in update_data.items():
        setattr(defect, key, value)

    await db.commit()
    await db.refresh(defect)
    
    # === 成员字段变更检测与日志记录 ===
    member_fields = {
        'assignee_id': '指派给',
        'reporter_id': '报告人',
    }
    changed_members = {}
    for field, label in member_fields.items():
        if field in update_data:
            old_val = getattr(defect, field, None)
            new_val = update_data[field]
            if old_val != new_val:
                # 查询新旧用户姓名
                old_name, new_name = '', ''
                if old_val:
                    old_user = await db.execute(select(SysUser).where(SysUser.user_id == old_val))
                    old_user = old_user.scalar_one_or_none()
                    old_name = old_user.nickname if old_user else str(old_val)
                if new_val:
                    new_user = await db.execute(select(SysUser).where(SysUser.user_id == new_val))
                    new_user = new_user.scalar_one_or_none()
                    new_name = new_user.nickname if new_user else str(new_val)
                changed_members[field] = {
                    'label': label,
                    'old_id': old_val, 'old_name': old_name,
                    'new_id': new_val, 'new_name': new_name,
                }
                # 写入成员变更日志
                db.add(PMMemberChangeLog(
                    entity_type='defect',
                    entity_id=defect.defect_id,
                    field_name=field,
                    field_label=label,
                    old_user_id=old_val,
                    old_user_name=old_name,
                    new_user_id=new_val,
                    new_user_name=new_name,
                    operator_id=current_user.user_id,
                    operator_name=current_user.nickname or current_user.username,
                    remark=transfer_remark,
                ))

    # 触发自动化助手 - 缺陷更新事件
    triggered_assign = False

    # 优先判断评论更新
    if 'comments' in update_data:
        await AutomationService.trigger_event(
            'defect:comment',
            {'defect_id': defect.defect_id, 'trigger': 'defect_comment'},
            db,
            current_user.nickname or current_user.username
        )
        return {'code': 200, 'msg': 'success', 'data': defect.to_dict()}

    # 成员变更时触发 defect:assign 事件（携带详细转单上下文）
    if changed_members:
        await AutomationService.trigger_event(
            'defect:assign',
            {
                'defect_id': defect.defect_id,
                'assignee_id': defect.assignee_id,
                'trigger': 'defect_update',
                'changed_members': changed_members,
                'transfer_remark': transfer_remark,
            },
            db,
            current_user.nickname or current_user.username
        )
        triggered_assign = True

    # 状态变更或无分配事件时触发通用更新事件
    if ('status' in update_data and update_data['status'] != old_status) or (not triggered_assign):
        await AutomationService.trigger_event(
            'defect:update',
            {'defect_id': defect.defect_id, 'trigger': 'defect_update'},
            db,
            current_user.nickname or current_user.username
        )

    return {'code': 200, 'msg': 'success', 'data': defect.to_dict()}

@router.delete("/{defect_id}", response_model=dict)
async def delete_defect(
    defect_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    删除缺陷
    """
    stmt = update(PMDefect).where(PMDefect.defect_id == defect_id).values(
        del_flag=1,
        update_by=current_user.nickname or current_user.username
    )
    await db.execute(stmt)
    await db.commit()
    
    return {'code': 200, 'msg': 'success', 'data': None}

@router.get("/statistics", response_model=dict)
async def get_defect_statistics(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取缺陷统计信息（含项目空间权限过滤，用于左侧菜单）

    权限规则：
      - 超级管理员：全量统计
      - 普通用户：仅统计其可访问项目空间范围内的缺陷

    Args:
        db: 数据库会话
        current_user: 当前登录用户

    Returns:
        按类型、按项目的缺陷数量统计字典
    """
    # 计算可访问项目范围
    accessible_project_ids = await calc_accessible_project_ids(db, current_user)

    # 1. 按类型统计（含权限过滤）
    stmt_type = select(PMDefect.defect_type, func.count(PMDefect.defect_id)).where(PMDefect.del_flag == 0)
    if accessible_project_ids is not None:
        stmt_type = stmt_type.where(
            or_(
                PMDefect.project_id.in_(accessible_project_ids),
                and_(
                    PMDefect.project_id.is_(None),
                    or_(
                        PMDefect.create_by == current_user.nickname,
                        PMDefect.create_by == current_user.username,
                    )
                )
            )
        )
    stmt_type = stmt_type.group_by(PMDefect.defect_type)
    result_type = await db.execute(stmt_type)
    type_stats = result_type.all()
    type_data = {t[0]: t[1] for t in type_stats}
    
    # 2. 按项目统计（含权限过滤）
    stmt_project = select(
        PMProject.project_id,
        PMProject.project_name,
        func.count(PMDefect.defect_id)
    ).join(
        PMDefect, 
        PMProject.project_id == PMDefect.project_id
    ).where(
        PMDefect.del_flag == 0
    )
    if accessible_project_ids is not None:
        stmt_project = stmt_project.where(PMProject.project_id.in_(accessible_project_ids))
    stmt_project = stmt_project.group_by(
        PMProject.project_id, 
        PMProject.project_name
    )
    
    result_project = await db.execute(stmt_project)
    project_stats = result_project.all()
    
    # 3. 按“我的”统计
    stmt_my = select(func.count(PMDefect.defect_id)).where(
        PMDefect.del_flag == 0,
        or_(
            PMDefect.reporter_id == current_user.user_id,
            PMDefect.assignee_id == current_user.user_id
        )
    )
    if accessible_project_ids is not None:
        stmt_my = stmt_my.where(
            or_(
                PMDefect.project_id.in_(accessible_project_ids),
                and_(
                    PMDefect.project_id.is_(None),
                    or_(
                        PMDefect.create_by == current_user.nickname,
                        PMDefect.create_by == current_user.username,
                    )
                )
            )
        )
    result_my = await db.execute(stmt_my)
    my_count = result_my.scalar() or 0
    
    projects_data = [
        {
            "project_id": p[0],
            "project_name": p[1],
            "count": p[2]
        } 
        for p in project_stats
    ]
    
    total_count = sum(type_data.values())
    
    data = {
        "all": total_count,
        "my": my_count,
        "unclassified": 0,
        "functional": type_data.get('Functional', 0),
        "ui": type_data.get('UI', 0),
        "performance": type_data.get('Performance', 0),
        "security": type_data.get('Security', 0),
        "compatibility": type_data.get('Compatibility', 0),
        "projects": projects_data
    }
    
    return {'code': 200, 'msg': 'success', 'data': data}

@router.get("/{defect_id}", response_model=dict)
async def get_defect_detail(
    defect_id: int,
    db: AsyncSession = Depends(get_db)
):
    """
    获取缺陷详情
    """
    stmt = select(PMDefect, TestCase.case_name, PMRequirement.title.label("req_title")).outerjoin(TestCase, PMDefect.case_id == TestCase.case_id).outerjoin(PMRequirement, PMDefect.linked_req_id == PMRequirement.req_id).where(
        PMDefect.defect_id == defect_id,
        PMDefect.del_flag == 0
    )
    result = await db.execute(stmt)
    row = result.first()
    
    if not row:
        return {'code': 404, 'msg': '缺陷不存在', 'data': None}
    
    defect, case_name, req_title = row
    data = defect.to_dict()
    data['case_name'] = case_name
    data['req_title'] = req_title
        
    return {'code': 200, 'msg': 'success', 'data': data}
