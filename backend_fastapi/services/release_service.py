import json
from datetime import datetime
from typing import Optional
import secrets
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, update
from fastapi import HTTPException
from backend_fastapi.models.pm_models import PMProject, PMMemberChangeLog
from backend_fastapi.models.release_models import (
    PMReleasePlan,
    PMReleaseRequirement,
    PMReleaseRollback,
    PMReleaseStatusLog,
)
from backend_fastapi.models.pm_models import PMRequirement, PMSubRequirement, PMDefect
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.core.utils import serialize_ids_field, sync_ids_to_single
from backend_fastapi.services.automation_service import AutomationService


# 版本状态合法流转矩阵
# 键为当前状态，值为允许流转到的状态集合
STATUS_TRANSITION_MATRIX = {
    'draft':                 {'scheduled', 'cancelled'},
    'scheduled':             {'in_progress', 'draft', 'cancelled'},
    'in_progress':           {'released', 'scheduled'},
    'released':              {'rolled_back', 'partially_rolled_back', 'archived'},
    'rolled_back':           {'re_planning', 'archived'},
    'partially_rolled_back': {'re_planning', 'archived'},
    're_planning':           {'archived'},
    'cancelled':             set(),
    'archived':              set(),
}

# 版本状态英文到中文的映射
STATUS_LABEL_MAP = {
    'draft':                 '草稿',
    'scheduled':             '已排期',
    'in_progress':           '发版中',
    'released':              '已上线',
    'rolled_back':           '已回滚',
    'partially_rolled_back': '部分回滚',
    're_planning':           '重新规划中',
    'cancelled':             '已取消',
    'archived':              '已归档',
}


class ReleaseService:
    """
    发版计划业务服务层
    负责版本的完整生命周期管理逻辑，包括创建、状态流转、需求关联、回滚等操作
    """

    async def get_release_list(
        self,
        db: AsyncSession,
        project_ids: list,
        filters: dict,
        page: int,
        page_size: int,
    ) -> dict:
        """
        获取发版计划列表（分页+多条件筛选）
        参数：
            db          (AsyncSession) : 异步数据库会话
            project_ids (list)         : 当前用户可访问的项目ID列表（权限过滤）
            filters     (dict)         : 筛选条件，支持 project_id/status/release_type/date_start/date_end/search_term
            page        (int)          : 页码（从1开始）
            page_size   (int)          : 每页条数
        返回：
            dict: { total, list } 分页结果字典
        """
        conditions = [PMReleasePlan.del_flag == 0]

        # 项目权限过滤
        if project_ids is not None:
            conditions.append(PMReleasePlan.project_id.in_(project_ids))

        # 筛选条件叠加
        if filters.get('project_id'):
            conditions.append(PMReleasePlan.project_id == filters['project_id'])
        if filters.get('status'):
            conditions.append(PMReleasePlan.status == filters['status'])
        if filters.get('release_type'):
            conditions.append(PMReleasePlan.release_type == filters['release_type'])
        if filters.get('is_hotfix') is not None:
            conditions.append(PMReleasePlan.is_hotfix == filters['is_hotfix'])
        if filters.get('owner_id'):
            conditions.append(PMReleasePlan.owner_id == filters['owner_id'])
        # 日期范围：路由传入 planned_date_start / planned_date_end
        date_start = filters.get('planned_date_start') or filters.get('date_start')
        date_end   = filters.get('planned_date_end')   or filters.get('date_end')
        if date_start:
            conditions.append(PMReleasePlan.planned_date >= date_start)
        if date_end:
            conditions.append(PMReleasePlan.planned_date <= date_end)
        # 关键字搜索：路由传入 keyword
        kw_val = filters.get('keyword') or filters.get('search_term')
        if kw_val:
            kw = f"%{kw_val}%"
            conditions.append(
                or_(
                    PMReleasePlan.release_no.like(kw),
                    PMReleasePlan.release_name.like(kw),
                )
            )

        # 查询总数
        count_stmt = select(func.count()).select_from(PMReleasePlan).where(and_(*conditions))
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()

        # 分页查询
        offset = (page - 1) * page_size
        stmt = (
            select(PMReleasePlan)
            .where(and_(*conditions))
            .order_by(PMReleasePlan.create_time.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await db.execute(stmt)
        records = result.scalars().all()

        return {
            'total': total,
            'list': [r.to_dict() for r in records],
        }

    async def get_release_status_counts(
        self, db: AsyncSession, project_ids: list, project_id: Optional[int] = None
    ) -> dict:
        """
        一次性查询各状态下的版本计数（GROUP BY 单语句）
        参数：
            db          (AsyncSession)  : 异步数据库会话
            project_ids (list)          : 当前用户可访问的项目ID列表
            project_id  (int, optional) : 额外的项目筛选条件
        返回：
            dict: { all, draft, scheduled, in_progress, released, rolled_back, cancelled, archived }
        """
        conditions = [PMReleasePlan.del_flag == 0]
        if project_ids is not None:
            conditions.append(PMReleasePlan.project_id.in_(project_ids))
        if project_id:
            conditions.append(PMReleasePlan.project_id == project_id)

        # GROUP BY status 一次聚合
        stmt = (
            select(PMReleasePlan.status, func.count().label('cnt'))
            .where(and_(*conditions))
            .group_by(PMReleasePlan.status)
        )
        result = await db.execute(stmt)
        rows = result.all()

        counts = {
            'all': 0,
            'draft': 0,
            'scheduled': 0,
            'in_progress': 0,
            'released': 0,
            'rolled_back': 0,
            'partially_rolled_back': 0,
            'cancelled': 0,
            'archived': 0,
        }
        for status_val, cnt in rows:
            counts['all'] += cnt
            if status_val in counts:
                counts[status_val] = cnt

        return counts

    async def get_release_detail(
        self,
        db: AsyncSession,
        release_id: int,
        accessible_project_ids: Optional[list] = None,
    ) -> PMReleasePlan:
        """
        获取发版计划详情（含项目空间权限过滤）
        参数：
            db                     (AsyncSession)  : 异步数据库会话
            release_id             (int)           : 发版计划ID
            accessible_project_ids (list | None)   : 当前用户可访问的项目ID列表；
                                                     None 表示超级管理员不做限制，
                                                     [] 或具体列表则追加 project_id 过滤条件
        返回：
            PMReleasePlan: 发版计划实例
        """
        conditions = [
            PMReleasePlan.release_id == release_id,
            PMReleasePlan.del_flag == 0,
        ]
        # 非超管用户：追加项目空间权限过滤，防止越权访问
        if accessible_project_ids is not None:
            conditions.append(PMReleasePlan.project_id.in_(accessible_project_ids))

        result = await db.execute(select(PMReleasePlan).where(and_(*conditions)))
        release = result.scalar_one_or_none()
        if not release:
            raise HTTPException(status_code=404, detail='发版计划不存在')
        return release

    async def create_release(self, db: AsyncSession, data: dict, current_user) -> PMReleasePlan:
        """
        创建发版计划
        逻辑：
            1. 校验 release_no 在同项目下是否唯一（del_flag=0的记录）
            2. 创建 PMReleasePlan 记录
            3. 写入初始状态日志（None → draft）
        参数：
            db           (AsyncSession) : 数据库会话
            data         (dict)         : 创建数据字典
            current_user               : 当前操作用户对象
        返回：
            PMReleasePlan: 创建后的发版计划实例
        """
        # 校验版本号同项目唯一性
        exist_check = await db.execute(
            select(PMReleasePlan).where(
                PMReleasePlan.project_id == data['project_id'],
                PMReleasePlan.release_no == data['release_no'],
                PMReleasePlan.del_flag == 0,
            )
        )
        if exist_check.scalar_one_or_none():
            raise HTTPException(status_code=400, detail=f"版本号 {data['release_no']} 在该项目下已存在")

        # 获取项目的 space_id
        project_result = await db.execute(
            select(PMProject).where(PMProject.project_id == data['project_id'])
        )
        project = project_result.scalar_one_or_none()
        space_id = project.space_id if project else data.get('space_id')

        # 处理多选负责人字段：序列化 owner_ids 并同步 owner_id
        raw_owner_ids = data.get('owner_ids')
        owner_ids_str = serialize_ids_field(raw_owner_ids) if raw_owner_ids else None
        owner_id = sync_ids_to_single(owner_ids_str) if owner_ids_str else data.get('owner_id')

        release = PMReleasePlan(
            release_no=data['release_no'],
            release_name=data['release_name'],
            project_id=data['project_id'],
            space_id=space_id,
            release_type=data.get('release_type', 'minor'),
            status='draft',
            planned_date=data.get('planned_date'),
            environment=data.get('environment'),
            owner_id=owner_id,
            owner_ids=owner_ids_str,
            release_note=data.get('release_note'),
            risk_assessment=data.get('risk_assessment'),
            rollback_plan=data.get('rollback_plan'),
            is_hotfix=data.get('is_hotfix', 0),
            create_by=current_user.username,
            update_by=current_user.username,
        )
        db.add(release)
        await db.flush()  # 获取 release_id

        # 写入初始状态日志
        log = PMReleaseStatusLog(
            release_id=release.release_id,
            from_status=None,
            to_status='draft',
            operator_id=current_user.user_id,
            operator_name=getattr(current_user, 'nickname', current_user.username),
            remark='创建发版计划',
        )
        db.add(log)
        await db.commit()
        await db.refresh(release)
        return release

    async def update_release(
        self,
        db: AsyncSession,
        release_id: int,
        data: dict,
        current_user,
        accessible_project_ids: Optional[list] = None,
    ) -> PMReleasePlan:
        """
        更新发版计划基本信息（不含状态流转）
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 目标版本ID
            data                   (dict)         : 待更新字段字典
            current_user                          : 当前操作用户
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            PMReleasePlan: 更新后的发版计划实例
        """
        release = await self.get_release_detail(db, release_id, accessible_project_ids)

        # 若更新了 release_no，校验同项目下唯一性（排除自身）
        if 'release_no' in data and data['release_no'] is not None:
            target_project_id = data.get('project_id') or release.project_id
            exist_check = await db.execute(
                select(PMReleasePlan).where(
                    PMReleasePlan.project_id == target_project_id,
                    PMReleasePlan.release_no == data['release_no'],
                    PMReleasePlan.release_id != release_id,
                    PMReleasePlan.del_flag == 0,
                )
            )
            if exist_check.scalar_one_or_none():
                raise HTTPException(
                    status_code=400,
                    detail=f"版本号 {data['release_no']} 在该项目下已存在"
                )

        # 若更新了 project_id，同步获取新项目的 space_id
        if 'project_id' in data and data['project_id'] is not None:
            from backend_fastapi.models.pm_models import PMProject
            new_project_result = await db.execute(
                select(PMProject).where(PMProject.project_id == data['project_id'])
            )
            new_project = new_project_result.scalar_one_or_none()
            if new_project:
                release.project_id = data['project_id']
                release.space_id = new_project.space_id

        # 多选人员字段处理：_ids → JSON 序列化，同步首个值到 _id
        if 'owner_ids' in data:
            data['owner_ids'] = serialize_ids_field(data['owner_ids'])
            data['owner_id'] = sync_ids_to_single(data.get('owner_ids'))

        # 提取转单说明（不写入数据库）
        transfer_remark = data.pop('transfer_remark', None) or ''

        # === 负责人变更检测与日志记录 ===
        changed_members = {}
        if 'owner_id' in data and data['owner_id'] is not None:
            old_owner_id = release.owner_id
            new_owner_id = data['owner_id']
            if old_owner_id != new_owner_id:
                old_name, new_name = '', ''
                if old_owner_id:
                    old_user_result = await db.execute(select(SysUser).where(SysUser.user_id == old_owner_id))
                    old_user = old_user_result.scalar_one_or_none()
                    old_name = old_user.nickname if old_user else str(old_owner_id)
                if new_owner_id:
                    new_user_result = await db.execute(select(SysUser).where(SysUser.user_id == new_owner_id))
                    new_user = new_user_result.scalar_one_or_none()
                    new_name = new_user.nickname if new_user else str(new_owner_id)
                changed_members['owner_id'] = {
                    'label': '版本负责人',
                    'old_id': old_owner_id, 'old_name': old_name,
                    'new_id': new_owner_id, 'new_name': new_name,
                }
                db.add(PMMemberChangeLog(
                    entity_type='release',
                    entity_id=release.release_id,
                    field_name='owner_id',
                    field_label='版本负责人',
                    old_user_id=old_owner_id,
                    old_user_name=old_name,
                    new_user_id=new_owner_id,
                    new_user_name=new_name,
                    operator_id=current_user.user_id,
                    operator_name=getattr(current_user, 'nickname', current_user.username),
                    remark=transfer_remark,
                ))

        # 可更新字段白名单
        updatable_fields = [
            'release_no', 'release_name', 'release_type', 'planned_date', 'environment',
            'owner_id', 'owner_ids', 'release_note', 'risk_assessment', 'rollback_plan', 'is_hotfix',
        ]
        for field in updatable_fields:
            if field in data and data[field] is not None:
                setattr(release, field, data[field])

        # 若 project_id 未变更，但 space_id 尚未赋值，则补填
        if 'project_id' not in data or data.get('project_id') is None:
            if not release.space_id and release.project_id:
                from backend_fastapi.models.pm_models import PMProject
                project_result = await db.execute(
                    select(PMProject).where(PMProject.project_id == release.project_id)
                )
                project = project_result.scalar_one_or_none()
                if project and project.space_id:
                    release.space_id = project.space_id

        release.update_by = current_user.username
        release.update_time = datetime.now()
        await db.commit()
        await db.refresh(release)

        # 负责人变更时触发自动化事件
        if changed_members:
            try:
                await AutomationService.trigger_event(
                    'release:assign',
                    {
                        'release_id': release.release_id,
                        'trigger': 'release_update',
                        'changed_members': changed_members,
                        'transfer_remark': transfer_remark,
                    },
                    db,
                    getattr(current_user, 'nickname', current_user.username)
                )
            except Exception:
                pass  # 事件触发失败不影响主流程

        return release

    async def delete_release(
        self,
        db: AsyncSession,
        release_id: int,
        current_user,
        accessible_project_ids: Optional[list] = None,
    ) -> None:
        """
        逻辑删除发版计划（仅 draft/cancelled 状态可删除）
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 目标版本ID
            current_user                          : 当前操作用户
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            None
        """
        release = await self.get_release_detail(db, release_id, accessible_project_ids)
        if release.status not in ('draft', 'cancelled'):
            raise HTTPException(status_code=400, detail='仅草稿或已取消状态的版本可以删除')
        # 软删除时，在 release_no 末尾追加随机后缀，规避唯一索引 (project_id, release_no, del_flag) 的冲突
        # 场景：同版本号曾被删除过，再次创建后又删除时会触发重复键错误
        suffix = secrets.token_hex(4)
        release.release_no = f"{release.release_no}__del_{suffix}"
        release.del_flag = 1
        release.update_by = current_user.username
        await db.commit()

    async def change_status(
        self,
        db: AsyncSession,
        release_id: int,
        to_status: str,
        remark: str,
        current_user,
        extra_data: Optional[dict] = None,
        accessible_project_ids: Optional[list] = None,
    ) -> PMReleasePlan:
        """
        版本状态流转（核心状态机）
        逻辑：
            1. 查询当前版本，获取 from_status
            2. 校验 (from_status → to_status) 是否为合法状态迁移
            3. 若 to_status='released'，记录 actual_date = now()
            4. 更新版本状态
            5. 写入 pm_release_status_log 变更日志
        状态迁移矩阵（合法流转）：
            draft       → scheduled, cancelled
            scheduled   → in_progress, draft, cancelled
            in_progress → released, scheduled
            released    → rolled_back, archived
            rolled_back → re_planning, archived
            re_planning → archived
        参数：
            release_id             (int)          : 目标版本ID
            to_status              (str)          : 目标状态
            remark                 (str)          : 操作原因
            current_user                          : 当前操作用户
            extra_data             (dict)         : 扩展数据，如回滚记录ID（可选）
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            PMReleasePlan: 更新后的版本实例
        """
        release = await self.get_release_detail(db, release_id, accessible_project_ids)
        from_status = release.status

        # 校验状态流转合法性
        allowed_targets = STATUS_TRANSITION_MATRIX.get(from_status, set())
        if to_status not in allowed_targets:
            from_label = STATUS_LABEL_MAP.get(from_status, from_status)
            to_label = STATUS_LABEL_MAP.get(to_status, to_status)
            if allowed_targets:
                allowed_labels = '、'.join(STATUS_LABEL_MAP.get(s, s) for s in sorted(allowed_targets))
                detail_msg = f'当前版本处于「{from_label}」状态，不能直接流转至「{to_label}」。可执行的操作：{allowed_labels}'
            else:
                detail_msg = f'当前版本处于「{from_label}」状态，该状态为终态，无法再进行任何状态变更'
            raise HTTPException(
                status_code=400,
                detail=detail_msg,
            )

        # 核心逻辑：记录实际上线/回滚时间
        now = datetime.now()
        if to_status == 'released':
            release.actual_date = now
            release.actual_release_date = now
        elif to_status in ('rolled_back', 'partially_rolled_back'):
            release.rollback_date = now

        release.status = to_status
        release.update_by = current_user.username
        release.update_time = datetime.now()

        # 状态流转时同步更新关联需求状态
        if to_status == 'in_progress':
            # 发版计划进入发版中，将关联父需求和子需求状态同步为"准备上线"
            await self._sync_requirements_status_for_release(
                db, release_id, parent_req_status='ready_for_release', sub_req_status='ready_for_release'
            )
        elif to_status == 'released':
            # 发版计划已上线，将关联父需求同步为"已完成"，子需求同步为"已上线"
            await self._sync_requirements_status_for_release(
                db, release_id, parent_req_status='completed', sub_req_status='online'
            )

        # 写入状态变更日志
        log = PMReleaseStatusLog(
            release_id=release_id,
            from_status=from_status,
            to_status=to_status,
            operator_id=current_user.user_id,
            operator_name=getattr(current_user, 'nickname', current_user.username),
            remark=remark,
            extra_data=json.dumps(extra_data, ensure_ascii=False) if extra_data else None,
        )
        db.add(log)
        await db.commit()
        await db.refresh(release)
        return release

    async def get_release_requirements(
        self,
        db: AsyncSession,
        release_id: int,
        accessible_project_ids: Optional[list] = None,
    ) -> list:
        """
        获取版本关联的需求列表（含需求标题、编码、状态、优先级等展示字段）
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 发版计划ID
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            list: 版本需求关联信息字典列表（已关联需求详细信息）
        """
        # 前置权限校验：确认当前用户有权访问该发版计划所属项目空间
        release_plan = await self.get_release_detail(db, release_id, accessible_project_ids)
        current_release_name = release_plan.release_name

        result = await db.execute(
            select(PMReleaseRequirement).where(
                PMReleaseRequirement.release_id == release_id
            )
        )
        records = result.scalars().all()
        if not records:
            return []

        # 批量查询父需求详情
        req_ids = [r.req_id for r in records if r.req_id]
        sub_req_ids = [r.sub_req_id for r in records if r.sub_req_id]

        req_map: dict = {}
        sub_req_map: dict = {}

        if req_ids:
            req_result = await db.execute(
                select(PMRequirement).where(PMRequirement.req_id.in_(req_ids))
            )
            for req in req_result.scalars().all():
                req_map[req.req_id] = req

        if sub_req_ids:
            sub_req_result = await db.execute(
                select(PMSubRequirement).where(PMSubRequirement.sub_req_id.in_(sub_req_ids))
            )
            for sub_req in sub_req_result.scalars().all():
                sub_req_map[sub_req.sub_req_id] = sub_req

        # 合并关联需求详细信息（补全 RequirementListTable 所需所有字段）
        enriched = []
        for r in records:
            item = r.to_dict()
            if r.req_id and r.req_id in req_map:
                req = req_map[r.req_id]
                item['title'] = req.title
                item['req_code'] = req.req_code
                item['status'] = req.status
                item['priority'] = req.priority
                item['type'] = req.type
                item['assignee_id'] = req.assignee_id
                item['progress'] = req.progress
                item['start_date'] = req.start_date.strftime('%Y-%m-%d') if req.start_date else None
                item['end_date'] = req.end_date.strftime('%Y-%m-%d') if req.end_date else None
                item['completed_at'] = req.completed_at.strftime('%Y-%m-%d %H:%M:%S') if req.completed_at else None
                item['is_sub'] = False
            elif r.sub_req_id and r.sub_req_id in sub_req_map:
                sub_req = sub_req_map[r.sub_req_id]
                item['title'] = sub_req.title
                item['sub_req_code'] = sub_req.sub_req_code
                item['status'] = sub_req.status
                item['priority'] = sub_req.priority
                item['type'] = sub_req.type
                item['assignee_id'] = sub_req.assignee_id
                item['progress'] = None  # 子需求无进度字段
                item['start_date'] = sub_req.start_date.strftime('%Y-%m-%d') if sub_req.start_date else None
                item['end_date'] = sub_req.end_date.strftime('%Y-%m-%d') if sub_req.end_date else None
                item['completed_at'] = sub_req.completed_at.strftime('%Y-%m-%d %H:%M:%S') if sub_req.completed_at else None
                item['is_sub'] = True
                item['parent_id'] = sub_req.requirement_id
                item['requirement_id'] = sub_req.requirement_id
            # 附加当前版本名称到每条记录
            item['release_names'] = current_release_name
            enriched.append(item)

        return enriched

    async def add_requirements_to_release(
        self,
        db: AsyncSession,
        release_id: int,
        requirements: list,
        current_user,
        accessible_project_ids: Optional[list] = None,
    ) -> list:
        """
        批量向版本中添加需求（跳过已存在的关联）
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 发版计划ID
            requirements           (list)         : 需求信息列表，每条含 req_id/sub_req_id/req_type/priority_in_release
            current_user                          : 当前操作用户
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            list: 新增的版本需求关联信息字典列表
        """
        release = await self.get_release_detail(db, release_id, accessible_project_ids)

        # 补全可能缺失的 space_id
        if not release.space_id and release.project_id:
            from backend_fastapi.models.pm_models import PMProject
            project_result = await db.execute(
                select(PMProject).where(PMProject.project_id == release.project_id)
            )
            project = project_result.scalar_one_or_none()
            if project and project.space_id:
                release.space_id = project.space_id

        created_records = []
        for req_data in requirements:
            req_id = req_data.get('req_id')
            sub_req_id = req_data.get('sub_req_id')

            if not req_id and not sub_req_id:
                continue

            # 去重检查
            exist_conditions = [PMReleaseRequirement.release_id == release_id]
            if req_id:
                exist_conditions.append(PMReleaseRequirement.req_id == req_id)
            if sub_req_id:
                exist_conditions.append(PMReleaseRequirement.sub_req_id == sub_req_id)

            exist = await db.execute(
                select(PMReleaseRequirement).where(and_(*exist_conditions))
            )
            if exist.scalar_one_or_none():
                continue

            record = PMReleaseRequirement(
                release_id=release_id,
                req_id=req_id,
                sub_req_id=sub_req_id,
                req_type=req_data.get('req_type', 'requirement'),
                inclusion_status=req_data.get('inclusion_status', 'included'),
                priority_in_release=req_data.get('priority_in_release', 'normal'),
                remark=req_data.get('remark'),
                create_by=current_user.username,
                update_by=current_user.username,
            )
            db.add(record)
            created_records.append(record)

        await db.commit()

        # 更新冗余字段
        await self._refresh_req_count(db, release_id)

        return [r.to_dict() for r in created_records]

    async def update_release_requirement(
        self,
        db: AsyncSession,
        release_id: int,
        record_id: int,
        data: dict,
        current_user,
        accessible_project_ids: Optional[list] = None,
    ) -> PMReleaseRequirement:
        """
        更新版本内需求的状态（纳入/剔除/回滚标记/优先级）
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 发版计划ID
            record_id              (int)          : 关联记录ID
            data                   (dict)         : 待更新字段
            current_user                          : 当前操作用户
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            PMReleaseRequirement: 更新后的关联记录实例
        """
        # 前置权限校验：确认当前用户有权访问该发版计划所属项目空间
        await self.get_release_detail(db, release_id, accessible_project_ids)
        result = await db.execute(
            select(PMReleaseRequirement).where(
                PMReleaseRequirement.id == record_id,
                PMReleaseRequirement.release_id == release_id,
            )
        )
        record = result.scalar_one_or_none()
        if not record:
            raise HTTPException(status_code=404, detail='版本需求关联记录不存在')

        updatable_fields = [
            'inclusion_status', 'is_rollback_needed', 'rollback_reason',
            'priority_in_release', 'remark',
        ]
        for field in updatable_fields:
            if field in data:
                setattr(record, field, data[field])

        record.update_by = current_user.username
        record.update_time = datetime.now()
        await db.commit()
        await db.refresh(record)
        return record

    async def remove_release_requirement(
        self,
        db: AsyncSession,
        release_id: int,
        record_id: int,
        current_user,
        accessible_project_ids: Optional[list] = None,
    ) -> None:
        """
        从版本中移除某个需求关联记录
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 发版计划ID
            record_id              (int)          : 关联记录ID
            current_user                          : 当前操作用户
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            None
        """
        # 前置权限校验：确认当前用户有权访问该发版计划所属项目空间
        await self.get_release_detail(db, release_id, accessible_project_ids)
        result = await db.execute(
            select(PMReleaseRequirement).where(
                PMReleaseRequirement.id == record_id,
                PMReleaseRequirement.release_id == release_id,
            )
        )
        record = result.scalar_one_or_none()
        if not record:
            raise HTTPException(status_code=404, detail='版本需求关联记录不存在')

        await db.delete(record)
        await db.commit()

        # 更新冗余字段
        await self._refresh_req_count(db, release_id)

    async def execute_rollback(
        self,
        db: AsyncSession,
        release_id: int,
        rollback_data: dict,
        current_user,
        accessible_project_ids: Optional[list] = None,
    ) -> dict:
        """
        执行回滚操作（创建回滚记录、自动生成回滚版本计划并关联需求、触发状态流转）
        逻辑：
            1. 校验版本必须处于 released 状态
            2. 创建 PMReleaseRollback 回滚记录
            3. 标记关联需求的 is_rollback_needed 字段
            4. 全量回滚 → 状态流转到 rolled_back；部分回滚 → partially_rolled_back
            5. 自动创建新的回滚版本计划（release_name 拼接 '- 回滚版本'，release_no/planned_date 留空）
            6. 将选中需求自动关联到新版本
            7. 更新回滚记录中 new_release_id 字段
        参数：
            release_id             (int)  : 被回滚的版本ID
            rollback_data          (dict) : 回滚请求数据
            current_user                  : 执行回滚的用户
            accessible_project_ids (list) : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            dict: { rollback: 回滚记录, new_release: 新建回滚版本计划 }
        """
        release = await self.get_release_detail(db, release_id, accessible_project_ids)
        if release.status != 'released':
            raise HTTPException(status_code=400, detail='仅已上线状态的版本可以发起回滚')

        rollback_type = rollback_data.get('rollback_type', 'full_rollback')
        rollback_scope_raw = rollback_data.get('rollback_scope') or []
        rollback_scope_json = json.dumps(rollback_scope_raw, ensure_ascii=False) if rollback_scope_raw else None

        # 全量回滚 → rolled_back；部分回滚 → partially_rolled_back
        to_status = 'rolled_back' if rollback_type == 'full_rollback' else 'partially_rolled_back'

        # 创建回滚记录
        rollback = PMReleaseRollback(
            release_id=release_id,
            rollback_type=rollback_type,
            rollback_to_release_id=rollback_data.get('rollback_to_release_id'),
            rollback_reason=rollback_data['rollback_reason'],
            rollback_scope=rollback_scope_json,
            impact_assessment=rollback_data.get('impact_assessment'),
            rollback_operator_id=current_user.user_id,
            rollback_time=datetime.now(),
            status='completed',
            remark=rollback_data.get('remark'),
        )
        db.add(rollback)
        await db.flush()  # 获取 rollback_id

        # 标记需要回滚的需求
        if rollback_type == 'full_rollback':
            await db.execute(
                update(PMReleaseRequirement)
                .where(PMReleaseRequirement.release_id == release_id)
                .values(is_rollback_needed=1)
            )
        elif rollback_scope_raw:
            for item in rollback_scope_raw:
                if item.get('type') == 'requirement':
                    await db.execute(
                        update(PMReleaseRequirement)
                        .where(
                            PMReleaseRequirement.release_id == release_id,
                            PMReleaseRequirement.req_id == item['id'],
                        )
                        .values(is_rollback_needed=1)
                    )
                elif item.get('type') == 'sub_requirement':
                    await db.execute(
                        update(PMReleaseRequirement)
                        .where(
                            PMReleaseRequirement.release_id == release_id,
                            PMReleaseRequirement.sub_req_id == item['id'],
                        )
                        .values(is_rollback_needed=1)
                    )

        # 同步将选中需求的状态更新为"已回滚"
        await self._sync_requirements_status_on_rollback(
            db, release_id, rollback_type, rollback_scope_raw
        )

        # 自动创建回滚版本计划（release_no 与 planned_date 留空，由用户自行编辑）
        new_release = PMReleasePlan(
            release_no='',
            release_name=f'{release.release_name} - 回滚版本',
            project_id=release.project_id,
            space_id=release.space_id,
            release_type=release.release_type,
            status='draft',
            planned_date=None,
            environment=release.environment,
            owner_id=release.owner_id,
            release_note=f'由版本【{release.release_no}】回滚自动创建',
            is_hotfix=0,
            create_by=current_user.username,
            update_by=current_user.username,
        )
        db.add(new_release)
        await db.flush()  # 获取 new_release.release_id

        # 写入新版本初始状态日志
        db.add(PMReleaseStatusLog(
            release_id=new_release.release_id,
            from_status=None,
            to_status='draft',
            operator_id=current_user.user_id,
            operator_name=getattr(current_user, 'nickname', current_user.username),
            remark=f'由版本【{release.release_no}】回滚自动创建',
        ))

        # 向新版本批量关联选中需求，并将原版本对应关联降为历史记录（is_primary=0）
        if rollback_type == 'full_rollback':
            rel_result = await db.execute(
                select(PMReleaseRequirement).where(PMReleaseRequirement.release_id == release_id)
            )
            rels = rel_result.scalars().all()
            # 原版本所有关联降级为历史记录
            await db.execute(
                update(PMReleaseRequirement)
                .where(PMReleaseRequirement.release_id == release_id)
                .values(is_primary=0)
            )
            for rel in rels:
                db.add(PMReleaseRequirement(
                    release_id=new_release.release_id,
                    req_id=rel.req_id,
                    sub_req_id=rel.sub_req_id,
                    req_type=rel.req_type,
                    inclusion_status='included',
                    is_primary=1,
                    priority_in_release=rel.priority_in_release,
                    create_by=current_user.username,
                    update_by=current_user.username,
                ))
        elif rollback_scope_raw:
            # 部分回滚：仅将选中需求的原版本关联降级为历史记录
            for item in rollback_scope_raw:
                req_type = item.get('type', 'requirement')
                if req_type == 'requirement':
                    await db.execute(
                        update(PMReleaseRequirement)
                        .where(
                            PMReleaseRequirement.release_id == release_id,
                            PMReleaseRequirement.req_id == item['id'],
                        )
                        .values(is_primary=0)
                    )
                elif req_type == 'sub_requirement':
                    await db.execute(
                        update(PMReleaseRequirement)
                        .where(
                            PMReleaseRequirement.release_id == release_id,
                            PMReleaseRequirement.sub_req_id == item['id'],
                        )
                        .values(is_primary=0)
                    )
                db.add(PMReleaseRequirement(
                    release_id=new_release.release_id,
                    req_id=item['id'] if req_type == 'requirement' else None,
                    sub_req_id=item['id'] if req_type == 'sub_requirement' else None,
                    req_type=req_type,
                    inclusion_status='included',
                    is_primary=1,
                    create_by=current_user.username,
                    update_by=current_user.username,
                ))

        # 回滚记录冗余关联新版本 ID
        rollback.new_release_id = new_release.release_id
        await db.commit()

        # 触发状态流转（released → rolled_back / partially_rolled_back）
        await self.change_status(
            db=db,
            release_id=release_id,
            to_status=to_status,
            remark=f'发起回滚：{rollback_data["rollback_reason"][:50]}',
            current_user=current_user,
            extra_data={'rollback_id': rollback.rollback_id},
        )

        # 更新新版本需求冗余计数
        await self._refresh_req_count(db, new_release.release_id)

        await db.refresh(rollback)
        await db.refresh(new_release)
        return {
            'rollback': rollback.to_dict(),
            'new_release': new_release.to_dict(),
        }

    async def get_rollback_history(
        self,
        db: AsyncSession,
        release_id: int,
        accessible_project_ids: Optional[list] = None,
    ) -> list:
        """
        获取版本的回滚历史记录
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 发版计划ID
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            list: 回滚记录字典列表
        """
        await self.get_release_detail(db, release_id, accessible_project_ids)
        result = await db.execute(
            select(PMReleaseRollback)
            .where(PMReleaseRollback.release_id == release_id)
            .order_by(PMReleaseRollback.rollback_time.desc())
        )
        records = result.scalars().all()
        return [r.to_dict() for r in records]

    async def get_release_timeline(
        self,
        db: AsyncSession,
        release_id: int,
        accessible_project_ids: Optional[list] = None,
    ) -> list:
        """
        获取版本生命周期时间线（状态变更日志）
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 发版计划ID
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            list: 状态变更日志字典列表（按时间正序）
        """
        await self.get_release_detail(db, release_id, accessible_project_ids)
        result = await db.execute(
            select(PMReleaseStatusLog)
            .where(PMReleaseStatusLog.release_id == release_id)
            .order_by(PMReleaseStatusLog.operate_time.asc())
        )
        records = result.scalars().all()
        return [r.to_dict() for r in records]

    async def get_release_statistics(
        self,
        db: AsyncSession,
        release_id: int,
        accessible_project_ids: Optional[list] = None,
    ) -> dict:
        """
        计算单版本统计数据
        参数：
            db                     (AsyncSession) : 数据库会话
            release_id             (int)          : 发版计划ID
            accessible_project_ids (list | None)  : 当前用户可访问的项目ID列表，用于权限校验
        返回：
            dict: 含需求完成率、缺陷密度、是否延期等统计数据
        """
        release = await self.get_release_detail(db, release_id, accessible_project_ids)

        # 查询关联需求数量
        req_result = await db.execute(
            select(func.count())
            .select_from(PMReleaseRequirement)
            .where(PMReleaseRequirement.release_id == release_id)
        )
        req_total = req_result.scalar() or 0

        # 查询需求总数与已完成数
        completed_req_count = release.completed_req_count
        req_completion_rate = round(
            (completed_req_count / req_total * 100) if req_total > 0 else 0, 2
        )

        # 计算是否延期
        is_delayed = False
        delay_days = 0
        if release.planned_date:
            actual = release.actual_date.date() if release.actual_date else datetime.now().date()
            delay_days = (actual - release.planned_date).days
            is_delayed = delay_days > 0

        # 查询历史回滚次数
        rollback_result = await db.execute(
            select(func.count())
            .select_from(PMReleaseRollback)
            .where(PMReleaseRollback.release_id == release_id)
        )
        rollback_count = rollback_result.scalar() or 0

        # 缺陷密度：缺陷数 / 需求数
        defect_density = round(
            release.defect_count / req_total if req_total > 0 else 0, 3
        )

        return {
            'req_total': req_total,
            'req_completed': completed_req_count,
            'req_completion_rate': req_completion_rate,
            'defect_count': release.defect_count,
            'defect_density': defect_density,
            'is_delayed': is_delayed,
            'delay_days': delay_days,
            'total_work_hours': float(release.total_work_hours) if release.total_work_hours else 0.0,
            'rollback_count': rollback_count,
        }

    async def get_project_version_comparison(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> list:
        """
        获取项目下各版本的横向对比数据
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            date_start (str)          : 筛选开始日期（可选）
            date_end   (str)          : 筛选截止日期（可选）
        返回：
            list: 各版本对比数据字典列表
        """
        conditions = [
            PMReleasePlan.project_id == project_id,
            PMReleasePlan.del_flag == 0,
        ]
        if date_start:
            conditions.append(PMReleasePlan.planned_date >= date_start)
        if date_end:
            conditions.append(PMReleasePlan.planned_date <= date_end)

        result = await db.execute(
            select(PMReleasePlan)
            .where(and_(*conditions))
            .order_by(PMReleasePlan.planned_date.asc())
        )
        releases = result.scalars().all()

        comparison_list = []
        for release in releases:
            req_total = release.req_count or 0
            req_completion_rate = round(
                (release.completed_req_count / req_total * 100) if req_total > 0 else 0, 2
            )
            defect_density = round(
                release.defect_count / req_total if req_total > 0 else 0, 3
            )
            delay_days = 0
            if release.planned_date:
                actual = release.actual_date.date() if release.actual_date else datetime.now().date()
                delay_days = (actual - release.planned_date).days

            comparison_list.append({
                'release_id': release.release_id,
                'release_no': release.release_no,
                'release_name': release.release_name,
                'status': release.status,
                'planned_date': release.planned_date.strftime('%Y-%m-%d') if release.planned_date else None,
                'actual_date': release.actual_date.strftime('%Y-%m-%d %H:%M:%S') if release.actual_date else None,
                'req_total': req_total,
                'req_completed': release.completed_req_count,
                'req_completion_rate': req_completion_rate,
                'defect_count': release.defect_count,
                'defect_density': defect_density,
                'delay_days': delay_days,
                'total_work_hours': float(release.total_work_hours) if release.total_work_hours else 0.0,
            })

        return comparison_list

    async def get_available_requirements(
        self, db: AsyncSession, project_id: int, req_type: str
    ) -> list:
        """
        获取项目下可被纳入版本的需求列表（父需求或子需求），补全 RequirementListTable 所需全部字段。
        排序规则：状态为已完成(completed/closed)/已上线(online)的排在最后，其余按 req_code/sub_req_code 升序。
        同时通过 pm_release_requirement 关联查询每条需求已纳入的发版计划名称。
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            req_type   (str)          : 类型：requirement / sub_requirement，None 则仅返回父需求
        返回：
            list: 可纳入版本的需求信息字典列表
        """
        # 已完成/已上线状态集合，用于排序时将其置后
        DONE_STATUSES = {'completed', 'closed', 'online'}

        if req_type == 'sub_requirement':
            result = await db.execute(
                select(PMSubRequirement)
                .join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)
                .where(
                    PMRequirement.project_id == project_id,
                    PMSubRequirement.del_flag == 0,
                )
            )
            records = result.scalars().all()
            items = [
                {
                    'id': r.sub_req_id,
                    'req_id': f"sub_{r.sub_req_id}",
                    'sub_req_id': r.sub_req_id,
                    'sub_req_code': r.sub_req_code,
                    'title': r.title,
                    'status': r.status,
                    'type': r.type,
                    'priority': r.priority,
                    'assignee_id': r.assignee_id,
                    'progress': None,
                    'start_date': r.start_date.strftime('%Y-%m-%d') if r.start_date else None,
                    'end_date': r.end_date.strftime('%Y-%m-%d') if r.end_date else None,
                    'completed_at': r.completed_at.strftime('%Y-%m-%d %H:%M:%S') if r.completed_at else None,
                    'is_sub': True,
                    'requirement_id': r.requirement_id,
                    'parent_id': r.requirement_id,
                }
                for r in records
            ]
            # 批量查询子需求已关联的发版计划名称
            sub_ids = [r.sub_req_id for r in records]
            sub_req_release_names = await self._batch_get_release_names_for_sub_reqs(db, sub_ids)
            for item in items:
                item['release_names'] = sub_req_release_names.get(item['sub_req_id'], '')
            # 已完成/已上线排最后，其余按 sub_req_code 升序
            items.sort(key=lambda x: (
                1 if (x['status'] or '').lower() in DONE_STATUSES else 0,
                x['sub_req_code'] or ''
            ))
            return items
        else:
            result = await db.execute(
                select(PMRequirement).where(
                    PMRequirement.project_id == project_id,
                    PMRequirement.del_flag == 0,
                )
            )
            records = result.scalars().all()
            items = [
                {
                    'id': r.req_id,
                    'req_id': r.req_id,
                    'req_code': r.req_code,
                    'title': r.title,
                    'status': r.status,
                    'type': r.type,
                    'priority': r.priority,
                    'assignee_id': r.assignee_id,
                    'progress': r.progress,
                    'start_date': r.start_date.strftime('%Y-%m-%d') if r.start_date else None,
                    'end_date': r.end_date.strftime('%Y-%m-%d') if r.end_date else None,
                    'completed_at': r.completed_at.strftime('%Y-%m-%d %H:%M:%S') if r.completed_at else None,
                    'is_sub': False,
                    'children': []
                }
                for r in records
            ]
            # 批量查询父需求已关联的发版计划名称
            req_ids = [r.req_id for r in records]
            req_release_names = await self._batch_get_release_names_for_reqs(db, req_ids)
            for item in items:
                item['release_names'] = req_release_names.get(item['id'], '')

            # 查询并挂载子需求
            if req_ids:
                sub_result = await db.execute(
                    select(PMSubRequirement).where(
                        PMSubRequirement.requirement_id.in_(req_ids),
                        PMSubRequirement.del_flag == 0
                    )
                )
                sub_records = sub_result.scalars().all()
                sub_ids = [s.sub_req_id for s in sub_records]
                sub_req_release_names = await self._batch_get_release_names_for_sub_reqs(db, sub_ids)
                
                # 构建映射表以加速插入
                item_map = {item['id']: item for item in items}
                
                for s in sub_records:
                    if s.requirement_id in item_map:
                        sub_item = {
                            'id': s.sub_req_id,
                            'req_id': f"sub_{s.sub_req_id}",
                            'sub_req_id': s.sub_req_id,
                            'sub_req_code': s.sub_req_code,
                            'title': s.title,
                            'status': s.status,
                            'type': s.type,
                            'priority': s.priority,
                            'assignee_id': s.assignee_id,
                            'progress': None,
                            'start_date': s.start_date.strftime('%Y-%m-%d') if s.start_date else None,
                            'end_date': s.end_date.strftime('%Y-%m-%d') if s.end_date else None,
                            'completed_at': s.completed_at.strftime('%Y-%m-%d %H:%M:%S') if s.completed_at else None,
                            'is_sub': True,
                            'requirement_id': s.requirement_id,
                            'parent_id': s.requirement_id,
                            'release_names': sub_req_release_names.get(s.sub_req_id, '')
                        }
                        item_map[s.requirement_id]['children'].append(sub_item)

            # 已完成/已上线排最后，其余按 req_code 升序
            items.sort(key=lambda x: (
                1 if (x['status'] or '').lower() in DONE_STATUSES else 0,
                x['req_code'] or ''
            ))
            return items

    async def _batch_get_release_names_for_reqs(
        self, db: AsyncSession, req_ids: list
    ) -> dict:
        """
        批量查询父需求已纳入的发版计划名称（通过 pm_release_requirement 关联 pm_release_plan）
        参数：
            db      (AsyncSession) : 数据库会话
            req_ids (list)         : 父需求 ID 列表
        返回：
            dict: { req_id: '版本名1,版本名2,...' }
        """
        if not req_ids:
            return {}
        rel_result = await db.execute(
            select(PMReleaseRequirement.req_id, PMReleaseRequirement.release_id)
            .where(PMReleaseRequirement.req_id.in_(req_ids))
        )
        rel_rows = rel_result.all()
        if not rel_rows:
            return {}
        release_ids = list({row.release_id for row in rel_rows})
        plan_result = await db.execute(
            select(PMReleasePlan.release_id, PMReleasePlan.release_name)
            .where(PMReleasePlan.release_id.in_(release_ids))
        )
        plan_map = {row.release_id: row.release_name for row in plan_result.all()}
        # 组装 { req_id: '版本名1,版本名2,...' }
        req_release_map: dict = {}
        for row in rel_rows:
            name = plan_map.get(row.release_id, '')
            if name:
                if row.req_id not in req_release_map:
                    req_release_map[row.req_id] = []
                req_release_map[row.req_id].append(name)
        return {k: ','.join(v) for k, v in req_release_map.items()}

    async def _batch_get_release_names_for_sub_reqs(
        self, db: AsyncSession, sub_req_ids: list
    ) -> dict:
        """
        批量查询子需求已纳入的发版计划名称（通过 pm_release_requirement 关联 pm_release_plan）
        参数：
            db          (AsyncSession) : 数据库会话
            sub_req_ids (list)         : 子需求 ID 列表
        返回：
            dict: { sub_req_id: '版本名1,版本名2,...' }
        """
        if not sub_req_ids:
            return {}
        rel_result = await db.execute(
            select(PMReleaseRequirement.sub_req_id, PMReleaseRequirement.release_id)
            .where(PMReleaseRequirement.sub_req_id.in_(sub_req_ids))
        )
        rel_rows = rel_result.all()
        if not rel_rows:
            return {}
        release_ids = list({row.release_id for row in rel_rows})
        plan_result = await db.execute(
            select(PMReleasePlan.release_id, PMReleasePlan.release_name)
            .where(PMReleasePlan.release_id.in_(release_ids))
        )
        plan_map = {row.release_id: row.release_name for row in plan_result.all()}
        sub_req_release_map: dict = {}
        for row in rel_rows:
            name = plan_map.get(row.release_id, '')
            if name:
                if row.sub_req_id not in sub_req_release_map:
                    sub_req_release_map[row.sub_req_id] = []
                sub_req_release_map[row.sub_req_id].append(name)
        return {k: ','.join(v) for k, v in sub_req_release_map.items()}

    async def _sync_requirements_status_for_release(
        self,
        db: AsyncSession,
        release_id: int,
        parent_req_status: Optional[str] = None,
        sub_req_status: Optional[str] = None,
    ) -> None:
        """
        发版计划状态流转时批量同步关联需求的状态
        逻辑：
            1. 查询 pm_release_requirement 获取本版本所有关联的父需求 ID 和子需求 ID
            2. 若指定 parent_req_status，则批量更新父需求状态；流转到 completed 时同步写入 completed_at
            3. 若指定 sub_req_status，则批量更新子需求状态
        参数：
            db                (AsyncSession) : 数据库会话
            release_id        (int)          : 发版计划ID
            parent_req_status (str | None)   : 目标父需求状态，None 则不同步父需求
            sub_req_status    (str | None)   : 目标子需求状态，None 则不同步子需求
        返回：
            None
        """
        result = await db.execute(
            select(PMReleaseRequirement).where(PMReleaseRequirement.release_id == release_id)
        )
        records = result.scalars().all()

        req_ids = [r.req_id for r in records if r.req_id]
        sub_req_ids = [r.sub_req_id for r in records if r.sub_req_id]
        now = datetime.now()

        if parent_req_status and req_ids:
            # 流转到"已完成"时同步写入完成时间
            update_values: dict = {'status': parent_req_status, 'update_time': now}
            if parent_req_status == 'completed':
                update_values['completed_at'] = now
            await db.execute(
                update(PMRequirement)
                .where(PMRequirement.req_id.in_(req_ids))
                .values(**update_values)
            )

        if sub_req_status and sub_req_ids:
            await db.execute(
                update(PMSubRequirement)
                .where(PMSubRequirement.sub_req_id.in_(sub_req_ids))
                .values(status=sub_req_status, update_time=now)
            )

    async def _sync_requirements_status_on_rollback(
        self,
        db: AsyncSession,
        release_id: int,
        rollback_type: str,
        rollback_scope_raw: list,
    ) -> None:
        """
        回滚操作时同步将选中需求的状态更新为"已回滚"
        逻辑：
            - 全量回滚（full_rollback）：将本版本所有关联需求（父需求+子需求）状态置为 rolled_back
            - 部分回滚：仅更新 rollback_scope_raw 中指定的需求条目
        参数：
            db                (AsyncSession) : 数据库会话
            release_id        (int)          : 发版计划ID
            rollback_type     (str)          : 回滚类型（full_rollback / partial_rollback）
            rollback_scope_raw (list)        : 部分回滚时的需求范围，每项含 type 和 id
        返回：
            None
        """
        now = datetime.now()

        if rollback_type == 'full_rollback':
            # 查询本版本所有关联需求 ID
            result = await db.execute(
                select(PMReleaseRequirement).where(PMReleaseRequirement.release_id == release_id)
            )
            records = result.scalars().all()
            req_ids = [r.req_id for r in records if r.req_id]
            sub_req_ids = [r.sub_req_id for r in records if r.sub_req_id]

            if req_ids:
                await db.execute(
                    update(PMRequirement)
                    .where(PMRequirement.req_id.in_(req_ids))
                    .values(status='rolled_back', update_time=now)
                )
            if sub_req_ids:
                await db.execute(
                    update(PMSubRequirement)
                    .where(PMSubRequirement.sub_req_id.in_(sub_req_ids))
                    .values(status='rolled_back', update_time=now)
                )
        elif rollback_scope_raw:
            # 收集部分回滚中指定的父需求 ID 和子需求 ID
            req_ids_rollback = [
                item['id'] for item in rollback_scope_raw if item.get('type') == 'requirement'
            ]
            sub_req_ids_rollback = [
                item['id'] for item in rollback_scope_raw if item.get('type') == 'sub_requirement'
            ]

            if req_ids_rollback:
                await db.execute(
                    update(PMRequirement)
                    .where(PMRequirement.req_id.in_(req_ids_rollback))
                    .values(status='rolled_back', update_time=now)
                )
            if sub_req_ids_rollback:
                await db.execute(
                    update(PMSubRequirement)
                    .where(PMSubRequirement.sub_req_id.in_(sub_req_ids_rollback))
                    .values(status='rolled_back', update_time=now)
                )

    async def _refresh_req_count(self, db: AsyncSession, release_id: int) -> None:
        """
        刷新版本的冗余需求数量字段（req_count）
        参数：
            db         (AsyncSession) : 数据库会话
            release_id (int)          : 发版计划ID
        返回：
            None
        """
        count_result = await db.execute(
            select(func.count())
            .select_from(PMReleaseRequirement)
            .where(PMReleaseRequirement.release_id == release_id)
        )
        count = count_result.scalar() or 0
        await db.execute(
            update(PMReleasePlan)
            .where(PMReleasePlan.release_id == release_id)
            .values(req_count=count)
        )
        await db.commit()
