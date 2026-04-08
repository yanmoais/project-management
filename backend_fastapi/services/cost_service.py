import json
from datetime import date, timedelta, datetime
from decimal import Decimal
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_, func, update, case
from fastapi import HTTPException

from backend_fastapi.models.cost_models import PMWorklog, PMProjectMemberConfig, PMEffortSnapshot
from backend_fastapi.models.pm_models import (
    PMRequirement, PMSubRequirement, PMTask, PMDefect, PMProject,
)
from backend_fastapi.models.test_mgt_models import TestPlan, TestCase
from backend_fastapi.models.release_models import PMReleasePlan
from backend_fastapi.models.sys_models import SysUser


class EffortCalcUtils:
    """
    工时计算工具类
    提供工作日计算、各模块工时推算等静态工具方法
    """

    @staticmethod
    def calc_work_days(start: date, end: date) -> Decimal:
        """
        计算两个日期之间的工作日天数（排除周末）
        参数：
            start (date) : 开始日期（含）
            end   (date) : 结束日期（含）
        返回：
            Decimal: 工作日天数，最小值为 0.5
        """
        if not start or not end or end < start:
            return Decimal('0')
        work_days = 0
        current = start
        while current <= end:
            if current.weekday() < 5:  # 0=周一, 4=周五
                work_days += 1
            current += timedelta(days=1)
        # 同一天按 0.5 天处理，最小 0.5
        return Decimal(str(max(float(work_days), 0.5)))

    @staticmethod
    def days_to_hours(days: Decimal) -> Decimal:
        """
        工作日换算工时：1工作日 = 8小时
        参数：
            days (Decimal) : 工作日天数
        返回：
            Decimal: 工时（小时）
        """
        return days * Decimal('8')

    @staticmethod
    def estimate_from_requirement(req) -> list:
        """
        从父需求或子需求时间字段推算工时
        推算逻辑：
            工期 = completed_at（优先）或 end_date - start_date
            为 assignee_id、developer_id、tester_id 各自生成独立工时记录
            work_type 按角色区分：assignee→review，developer→development，tester→testing
        参数：
            req : PMRequirement 或 PMSubRequirement 实例
        返回：
            list: 工时记录参数字典列表（每个参与人一条）
        """
        # 确定时间范围
        start = req.start_date
        if not start:
            return []

        # 优先使用 completed_at，否则用 end_date
        end_raw = req.completed_at or req.end_date
        if not end_raw:
            return []

        end = end_raw.date() if isinstance(end_raw, datetime) else end_raw
        work_days = EffortCalcUtils.calc_work_days(start if isinstance(start, date) else start.date(), end)
        if work_days <= 0:
            return []
        work_hours = EffortCalcUtils.days_to_hours(work_days)

        records = []
        # 根据模型类型确定 source_type 和 project_id
        if hasattr(req, 'req_id'):
            source_type = 'auto_req'
            source_id = req.req_id
            req_id = req.req_id
            sub_req_id = None
            project_id = req.project_id
        else:
            source_type = 'auto_sub_req'
            source_id = req.sub_req_id
            req_id = req.requirement_id
            sub_req_id = req.sub_req_id
            project_id = None  # 子需求无直接 project_id，由调用方补充

        role_map = [
            (req.assignee_id, 'review'),
            (req.developer_id, 'development'),
            (req.tester_id, 'testing'),
        ]
        seen_users = set()
        for user_id, work_type in role_map:
            if user_id and user_id not in seen_users:
                seen_users.add(user_id)
                records.append({
                    'project_id': project_id,
                    'req_id': req_id,
                    'sub_req_id': sub_req_id,
                    'user_id': user_id,
                    'work_date': start if isinstance(start, date) else start.date(),
                    'work_hours': float(work_hours),
                    'work_days': float(work_days),
                    'source_type': source_type,
                    'source_id': source_id,
                    'work_type': work_type,
                    'work_content': f'系统推算：{req.title[:30] if hasattr(req, "title") else ""}',
                    'status': 'approved',
                    'is_auto': 1,
                })
        return records

    @staticmethod
    def estimate_from_task(task) -> list:
        """
        从子任务时间字段推算工时
        推算逻辑：
            工期 = completed_at（优先）或 end_date - start_date
            归属人 = assignee_id + developer_id（合并去重）
            work_type = development
        参数：
            task : PMTask 实例
        返回：
            list: 工时记录参数字典列表
        """
        start = task.start_date
        if not start:
            return []

        end_raw = task.completed_at or task.end_date
        if not end_raw:
            return []

        end = end_raw.date() if isinstance(end_raw, datetime) else end_raw
        start_d = start if isinstance(start, date) else start.date()
        work_days = EffortCalcUtils.calc_work_days(start_d, end)
        if work_days <= 0:
            return []
        work_hours = EffortCalcUtils.days_to_hours(work_days)

        records = []
        seen_users = set()
        for user_id in [task.assignee_id, task.developer_id]:
            if user_id and user_id not in seen_users:
                seen_users.add(user_id)
                records.append({
                    'task_id': task.task_id,
                    'req_id': task.requirement_id,
                    'sub_req_id': task.sub_requirement_id,
                    'user_id': user_id,
                    'work_date': start_d,
                    'work_hours': float(work_hours),
                    'work_days': float(work_days),
                    'source_type': 'auto_task',
                    'source_id': task.task_id,
                    'work_type': 'development',
                    'work_content': f'系统推算任务：{task.title[:30]}',
                    'status': 'approved',
                    'is_auto': 1,
                })
        return records

    @staticmethod
    def estimate_from_defect(defect) -> list:
        """
        从缺陷时间字段推算工时
        推算逻辑：
            工期 = completed_at（优先）或 due_date - create_time.date()
            归属人 = assignee_id
            work_type = bug_fix
        参数：
            defect : PMDefect 实例
        返回：
            list: 工时记录参数字典列表
        """
        if not defect.assignee_id:
            return []

        create_d = defect.create_time.date() if defect.create_time else None
        if not create_d:
            return []

        if defect.completed_at:
            end_d = defect.completed_at.date() if isinstance(defect.completed_at, datetime) else defect.completed_at
        elif defect.due_date:
            end_d = defect.due_date if isinstance(defect.due_date, date) else defect.due_date.date()
        else:
            return []

        work_days = EffortCalcUtils.calc_work_days(create_d, end_d)
        if work_days <= 0:
            return []
        work_hours = EffortCalcUtils.days_to_hours(work_days)

        return [{
            'defect_id': defect.defect_id,
            'project_id': defect.project_id,
            'user_id': defect.assignee_id,
            'work_date': create_d,
            'work_hours': float(work_hours),
            'work_days': float(work_days),
            'source_type': 'auto_defect',
            'source_id': defect.defect_id,
            'work_type': 'bug_fix',
            'work_content': f'系统推算缺陷修复：{defect.title[:30]}',
            'status': 'approved',
            'is_auto': 1,
        }]

    @staticmethod
    def estimate_from_test_plan(plan) -> list:
        """
        从测试计划时间字段推算工时
        推算逻辑：
            工期 = end_time - start_time（均为 Date 类型，计算工作日天数）
            归属人 = owner_id
            work_type = testing
        参数：
            plan : TestPlan 实例
        返回：
            list: 工时记录参数字典列表
        """
        if not plan.owner_id or not plan.start_time or not plan.end_time:
            return []

        start_d = plan.start_time if isinstance(plan.start_time, date) else plan.start_time.date()
        end_d = plan.end_time if isinstance(plan.end_time, date) else plan.end_time.date()

        work_days = EffortCalcUtils.calc_work_days(start_d, end_d)
        if work_days <= 0:
            return []
        work_hours = EffortCalcUtils.days_to_hours(work_days)

        return [{
            'test_plan_id': plan.plan_id,
            'project_id': plan.project_id,
            'user_id': plan.owner_id,
            'work_date': start_d,
            'work_hours': float(work_hours),
            'work_days': float(work_days),
            'source_type': 'auto_test_plan',
            'source_id': plan.plan_id,
            'work_type': 'testing',
            'work_content': f'系统推算测试计划：{plan.plan_name[:30]}',
            'status': 'approved',
            'is_auto': 1,
        }]


class CostService:
    """
    人力投入管理业务服务层
    负责工时统计、多维度人力分析、投入率计算等核心业务逻辑
    注意：本服务不涉及任何金额计算，所有指标均为人力投入维度
    """

    async def sync_auto_worklogs(
        self,
        db: AsyncSession,
        project_id: int,
        sync_scope: str,
        current_user,
    ) -> dict:
        """
        触发自动推算工时（系统拉取各模块时间数据并生成工时记录）
        参数：
            db          (AsyncSession) : 数据库会话
            project_id  (int)          : 项目ID
            sync_scope  (str)          : 推算范围，支持 all/requirement/defect/test_plan/release:ID
            current_user              : 操作用户对象
        返回：
            dict: { created, skipped, errors }
        """
        created, skipped, errors = 0, 0, 0

        # 构建推算任务列表
        tasks = []
        if sync_scope in ('all', 'requirement'):
            # 推算父needs求
            req_result = await db.execute(
                select(PMRequirement).where(
                    PMRequirement.project_id == project_id,
                    PMRequirement.del_flag == 0,
                    PMRequirement.start_date.isnot(None),
                )
            )
            for req in req_result.scalars().all():
                for params in EffortCalcUtils.estimate_from_requirement(req):
                    params['project_id'] = project_id
                    tasks.append(params)

            # 推算子需求
            sub_req_result = await db.execute(
                select(PMSubRequirement)
                .join(PMRequirement, PMSubRequirement.requirement_id == PMRequirement.req_id)
                .where(
                    PMRequirement.project_id == project_id,
                    PMSubRequirement.del_flag == 0,
                    PMSubRequirement.start_date.isnot(None),
                )
            )
            for sub_req in sub_req_result.scalars().all():
                for params in EffortCalcUtils.estimate_from_requirement(sub_req):
                    params['project_id'] = project_id
                    tasks.append(params)

            # 推算子任务
            task_result = await db.execute(
                select(PMTask)
                .join(PMRequirement, PMTask.requirement_id == PMRequirement.req_id, isouter=True)
                .where(
                    PMRequirement.project_id == project_id,
                    PMTask.del_flag == 0,
                    PMTask.start_date.isnot(None),
                )
            )
            for task in task_result.scalars().all():
                for params in EffortCalcUtils.estimate_from_task(task):
                    params['project_id'] = project_id
                    tasks.append(params)

        if sync_scope in ('all', 'defect'):
            defect_result = await db.execute(
                select(PMDefect).where(
                    PMDefect.project_id == project_id,
                    PMDefect.del_flag == 0,
                    PMDefect.assignee_id.isnot(None),
                )
            )
            for defect in defect_result.scalars().all():
                for params in EffortCalcUtils.estimate_from_defect(defect):
                    tasks.append(params)

        if sync_scope in ('all', 'test_plan'):
            plan_result = await db.execute(
                select(TestPlan).where(
                    TestPlan.project_id == project_id,
                    TestPlan.del_flag == 0,
                    TestPlan.start_time.isnot(None),
                )
            )
            for plan in plan_result.scalars().all():
                for params in EffortCalcUtils.estimate_from_test_plan(plan):
                    tasks.append(params)

        # 批量写入（去重检查）
        for params in tasks:
            source_type = params.get('source_type')
            source_id = params.get('source_id')
            user_id = params.get('user_id')

            if not source_type or not source_id or not user_id:
                skipped += 1
                continue

            try:
                exist_check = await db.execute(
                    select(PMWorklog).where(
                        PMWorklog.source_type == source_type,
                        PMWorklog.source_id == source_id,
                        PMWorklog.user_id == user_id,
                        PMWorklog.del_flag == 0,
                    )
                )
                if exist_check.scalar_one_or_none():
                    skipped += 1
                    continue

                worklog = PMWorklog(
                    project_id=params.get('project_id'),
                    release_id=params.get('release_id'),
                    req_id=params.get('req_id'),
                    sub_req_id=params.get('sub_req_id'),
                    task_id=params.get('task_id'),
                    defect_id=params.get('defect_id'),
                    test_plan_id=params.get('test_plan_id'),
                    user_id=user_id,
                    work_date=params.get('work_date'),
                    work_hours=Decimal(str(params.get('work_hours', 0))),
                    work_days=Decimal(str(params.get('work_days', 0))),
                    source_type=source_type,
                    source_id=source_id,
                    work_type=params.get('work_type', 'development'),
                    work_content=params.get('work_content'),
                    status='approved',
                    is_auto=1,
                    create_by=current_user.username,
                )
                db.add(worklog)
                created += 1
            except Exception:
                errors += 1

        await db.commit()
        return {'created': created, 'skipped': skipped, 'errors': errors}

    async def get_worklog_list(
        self,
        db: AsyncSession,
        filters: dict,
        page: int,
        page_size: int,
        current_user,
        is_admin: bool = False,
    ) -> dict:
        """
        获取工时记录列表（分页+多条件筛选）
        参数：
            db          (AsyncSession) : 数据库会话
            filters     (dict)         : 筛选条件
            page        (int)          : 页码
            page_size   (int)          : 每页条数
            current_user              : 当前用户
            is_admin    (bool)         : 是否管理员（管理员可查全部，普通用户仅查自己）
        返回：
            dict: { total, list }
        """
        conditions = [PMWorklog.del_flag == 0]

        # 非管理员只能查看自身工时
        if not is_admin:
            conditions.append(PMWorklog.user_id == current_user.user_id)

        if filters.get('project_id'):
            conditions.append(PMWorklog.project_id == filters['project_id'])
        if filters.get('release_id'):
            conditions.append(PMWorklog.release_id == filters['release_id'])
        if filters.get('work_type'):
            conditions.append(PMWorklog.work_type == filters['work_type'])
        if filters.get('source_type'):
            conditions.append(PMWorklog.source_type == filters['source_type'])
        if filters.get('status'):
            conditions.append(PMWorklog.status == filters['status'])
        if filters.get('date_start'):
            conditions.append(PMWorklog.work_date >= filters['date_start'])
        if filters.get('date_end'):
            conditions.append(PMWorklog.work_date <= filters['date_end'])
        if filters.get('user_id'):
            conditions.append(PMWorklog.user_id == filters['user_id'])
        if filters.get('is_auto') is not None:
            conditions.append(PMWorklog.is_auto == filters['is_auto'])

        count_stmt = select(func.count()).select_from(PMWorklog).where(and_(*conditions))
        total_result = await db.execute(count_stmt)
        total = total_result.scalar()

        offset = (page - 1) * page_size
        stmt = (
            select(PMWorklog)
            .where(and_(*conditions))
            .order_by(PMWorklog.work_date.desc(), PMWorklog.create_time.desc())
            .offset(offset)
            .limit(page_size)
        )
        result = await db.execute(stmt)
        records = result.scalars().all()

        return {'total': total, 'list': [r.to_dict() for r in records]}

    async def create_worklog(
        self, db: AsyncSession, data: dict, current_user
    ) -> PMWorklog:
        """
        手动新增工时填报
        参数：
            db           (AsyncSession) : 数据库会话
            data         (dict)         : 工时填报数据
            current_user               : 当前用户
        返回：
            PMWorklog: 新建的工时记录实例
        """
        worklog = PMWorklog(
            project_id=data['project_id'],
            space_id=data.get('space_id'),
            release_id=data.get('release_id'),
            req_id=data.get('req_id'),
            sub_req_id=data.get('sub_req_id'),
            task_id=data.get('task_id'),
            defect_id=data.get('defect_id'),
            test_plan_id=data.get('test_plan_id'),
            user_id=current_user.user_id,
            work_date=data['work_date'],
            work_hours=Decimal(str(data['work_hours'])),
            work_type=data.get('work_type', 'development'),
            work_content=data.get('work_content'),
            source_type='manual',
            status='submitted',
            is_auto=0,
            create_by=current_user.username,
            update_by=current_user.username,
        )
        db.add(worklog)
        await db.commit()
        await db.refresh(worklog)
        return worklog

    async def update_worklog(
        self, db: AsyncSession, worklog_id: int, data: dict, current_user
    ) -> PMWorklog:
        """
        修改手动工时填报（仅限手动填报且未确认的记录）
        参数：
            db          (AsyncSession) : 数据库会话
            worklog_id  (int)          : 工时记录ID
            data        (dict)         : 待更新字段
            current_user              : 当前用户（必须为填报人）
        返回：
            PMWorklog: 更新后的工时记录实例
        """
        result = await db.execute(
            select(PMWorklog).where(
                PMWorklog.worklog_id == worklog_id,
                PMWorklog.del_flag == 0,
            )
        )
        worklog = result.scalar_one_or_none()
        if not worklog:
            raise HTTPException(status_code=404, detail='工时记录不存在')
        if worklog.is_auto == 1:
            raise HTTPException(status_code=400, detail='系统推算的工时记录不可修改')
        if worklog.status == 'approved':
            raise HTTPException(status_code=400, detail='已确认的工时记录不可修改')
        if worklog.user_id != current_user.user_id:
            raise HTTPException(status_code=403, detail='只能修改本人的工时记录')

        updatable = ['work_date', 'work_hours', 'work_type', 'work_content', 'release_id', 'req_id']
        for field in updatable:
            if field in data:
                if field == 'work_hours':
                    setattr(worklog, field, Decimal(str(data[field])))
                else:
                    setattr(worklog, field, data[field])

        worklog.update_by = current_user.username
        worklog.update_time = datetime.now()
        await db.commit()
        await db.refresh(worklog)
        return worklog

    async def delete_worklog(
        self, db: AsyncSession, worklog_id: int, current_user
    ) -> None:
        """
        删除工时记录（手动且未确认的方可删除）
        参数：
            db          (AsyncSession) : 数据库会话
            worklog_id  (int)          : 工时记录ID
            current_user              : 当前用户
        返回：
            None
        """
        result = await db.execute(
            select(PMWorklog).where(
                PMWorklog.worklog_id == worklog_id,
                PMWorklog.del_flag == 0,
            )
        )
        worklog = result.scalar_one_or_none()
        if not worklog:
            raise HTTPException(status_code=404, detail='工时记录不存在')
        if worklog.is_auto == 1:
            raise HTTPException(status_code=400, detail='系统推算的工时记录不可删除')
        if worklog.status == 'approved':
            raise HTTPException(status_code=400, detail='已确认的工时记录不可删除')
        if worklog.user_id != current_user.user_id:
            raise HTTPException(status_code=403, detail='只能删除本人的工时记录')

        worklog.del_flag = 1
        await db.commit()

    async def review_worklog(
        self,
        db: AsyncSession,
        worklog_id: int,
        action: str,
        remark: str,
        current_user,
    ) -> PMWorklog:
        """
        确认或驳回工时记录（仅管理员）
        参数：
            db          (AsyncSession) : 数据库会话
            worklog_id  (int)          : 工时记录ID
            action      (str)          : approved（确认）/ rejected（驳回）
            remark      (str)          : 备注
            current_user              : 操作用户
        返回：
            PMWorklog: 更新后的工时记录实例
        """
        if action not in ('approved', 'rejected'):
            raise HTTPException(status_code=400, detail='action 仅支持 approved 或 rejected')

        result = await db.execute(
            select(PMWorklog).where(
                PMWorklog.worklog_id == worklog_id,
                PMWorklog.del_flag == 0,
            )
        )
        worklog = result.scalar_one_or_none()
        if not worklog:
            raise HTTPException(status_code=404, detail='工时记录不存在')

        worklog.status = action
        worklog.reviewer_id = current_user.user_id
        worklog.review_time = datetime.now()
        worklog.review_remark = remark
        worklog.update_by = current_user.username
        await db.commit()
        await db.refresh(worklog)
        return worklog

    async def get_effort_overview(
        self,
        db: AsyncSession,
        project_ids: list,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> dict:
        """
        获取人力投入总览（多项目聚合）
        返回维度：汇总卡片、项目人力占比、月度工时趋势、工时来源分布、工时类型分布
        参数：
            db          (AsyncSession) : 数据库会话
            project_ids (list)         : 有权访问的项目ID列表
            date_start  (str)          : 筛选开始日期
            date_end    (str)          : 筛选截止日期
        返回：
            dict: 多维度汇总数据
        """
        conditions = [PMWorklog.del_flag == 0]
        if project_ids is not None:
            conditions.append(PMWorklog.project_id.in_(project_ids))
        if date_start:
            conditions.append(PMWorklog.work_date >= date_start)
        if date_end:
            conditions.append(PMWorklog.work_date <= date_end)

        # 汇总卡片
        summary_result = await db.execute(
            select(
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('total_members'),
                func.sum(
                    case((PMWorklog.is_auto == 1, PMWorklog.work_hours), else_=0)
                ).label('auto_hours'),
                func.sum(
                    case((PMWorklog.is_auto == 0, PMWorklog.work_hours), else_=0)
                ).label('manual_hours'),
            ).where(and_(*conditions))
        )
        summary_row = summary_result.one()
        total_hours = float(summary_row.total_hours or 0)
        auto_hours = float(summary_row.auto_hours or 0)
        manual_hours = float(summary_row.manual_hours or 0)
        total_man_days = round(total_hours / 8, 2)

        # 统计项目数（有工时数据的）
        project_count_result = await db.execute(
            select(func.count(func.distinct(PMWorklog.project_id))).where(and_(*conditions))
        )
        total_projects = project_count_result.scalar() or 0

        avg_hours = round(total_hours / max(summary_row.total_members or 1, 1), 2)

        # 项目工时分布
        project_effort_result = await db.execute(
            select(
                PMWorklog.project_id,
                func.sum(PMWorklog.work_hours).label('project_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.project_id)
        )
        project_effort_rows = project_effort_result.all()
        project_effort_distribution = []
        for row in project_effort_rows:
            ph = float(row.project_hours or 0)
            percentage = round(ph / total_hours * 100, 2) if total_hours > 0 else 0
            project_effort_distribution.append({
                'project_id': row.project_id,
                'total_hours': ph,
                'total_man_days': round(ph / 8, 2),
                'member_count': row.member_count,
                'percentage': percentage,
            })

        # 月度工时趋势（按月份聚合）
        monthly_result = await db.execute(
            select(
                func.date_format(PMWorklog.work_date, '%Y-%m').label('month'),
                func.sum(PMWorklog.work_hours).label('total_hours'),
            )
            .where(and_(*conditions))
            .group_by(func.date_format(PMWorklog.work_date, '%Y-%m'))
            .order_by(func.date_format(PMWorklog.work_date, '%Y-%m'))
        )
        monthly_trend = [
            {
                'month': row.month,
                'total_hours': float(row.total_hours or 0),
                'man_days': round(float(row.total_hours or 0) / 8, 2),
            }
            for row in monthly_result.all()
        ]

        # 工时来源类型分布
        source_result = await db.execute(
            select(
                PMWorklog.source_type,
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.source_type)
        )
        source_distribution = [
            {
                'source_type': row.source_type,
                'hours': float(row.hours or 0),
                'percentage': round(float(row.hours or 0) / total_hours * 100, 2) if total_hours > 0 else 0,
            }
            for row in source_result.all()
        ]

        # 工时类型分布
        work_type_result = await db.execute(
            select(
                PMWorklog.work_type,
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.work_type)
        )
        work_type_distribution = [
            {
                'work_type': row.work_type,
                'hours': float(row.hours or 0),
                'percentage': round(float(row.hours or 0) / total_hours * 100, 2) if total_hours > 0 else 0,
            }
            for row in work_type_result.all()
        ]

        return {
            'summary_cards': {
                'total_projects': total_projects,
                'total_hours': round(total_hours, 2),
                'total_man_days': total_man_days,
                'total_members': summary_row.total_members or 0,
                'avg_hours_per_member': avg_hours,
                'auto_hours': round(auto_hours, 2),
                'manual_hours': round(manual_hours, 2),
            },
            'project_effort_distribution': project_effort_distribution,
            'monthly_trend': monthly_trend,
            'source_type_distribution': source_distribution,
            'work_type_distribution': work_type_distribution,
        }

    async def get_project_effort_summary(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> dict:
        """
        获取项目级人力投入详情（多维下钻）
        参数：
            db          (AsyncSession) : 数据库会话
            project_id  (int)          : 项目ID
            date_start  (str)          : 筛选开始日期（可选）
            date_end    (str)          : 筛选截止日期（可选）
        返回：
            dict: 含基础指标、版本工时、成员排行、模块分布等数据字典
        """
        conditions = [PMWorklog.project_id == project_id, PMWorklog.del_flag == 0]
        if date_start:
            conditions.append(PMWorklog.work_date >= date_start)
        if date_end:
            conditions.append(PMWorklog.work_date <= date_end)

        # 基础指标
        base_result = await db.execute(
            select(
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
                func.sum(
                    case((PMWorklog.is_auto == 1, PMWorklog.work_hours), else_=0)
                ).label('auto_hours'),
                func.sum(
                    case((PMWorklog.is_auto == 0, PMWorklog.work_hours), else_=0)
                ).label('manual_hours'),
            ).where(and_(*conditions))
        )
        base_row = base_result.one()
        total_hours = float(base_row.total_hours or 0)

        # 各版本工时分布
        release_result = await db.execute(
            select(
                PMWorklog.release_id,
                func.sum(PMWorklog.work_hours).label('hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('members'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.release_id)
        )
        release_distribution = [
            {
                'release_id': row.release_id,
                'hours': float(row.hours or 0),
                'members': row.members,
            }
            for row in release_result.all()
        ]

        # 成员工时 TOP 10
        member_result = await db.execute(
            select(
                PMWorklog.user_id,
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.user_id)
            .order_by(func.sum(PMWorklog.work_hours).desc())
            .limit(10)
        )
        member_distribution = [
            {
                'user_id': row.user_id,
                'hours': float(row.hours or 0),
                'man_days': round(float(row.hours or 0) / 8, 2),
            }
            for row in member_result.all()
        ]

        # 各模块来源分布
        source_result = await db.execute(
            select(
                PMWorklog.source_type,
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.source_type)
        )
        source_distribution = [
            {
                'source_type': row.source_type,
                'hours': float(row.hours or 0),
            }
            for row in source_result.all()
        ]

        return {
            'total_hours': round(total_hours, 2),
            'total_man_days': round(total_hours / 8, 2),
            'member_count': base_row.member_count or 0,
            'auto_hours': round(float(base_row.auto_hours or 0), 2),
            'manual_hours': round(float(base_row.manual_hours or 0), 2),
            'release_distribution': release_distribution,
            'member_distribution': member_distribution,
            'source_distribution': source_distribution,
        }

    async def get_release_effort_summary(
        self, db: AsyncSession, release_id: int
    ) -> dict:
        """
        获取版本级人力投入详情
        参数：
            db         (AsyncSession) : 数据库会话
            release_id (int)          : 发版计划ID
        返回：
            dict: 含总工时、成员分布、模块类型占比等数据字典
        """
        conditions = [PMWorklog.release_id == release_id, PMWorklog.del_flag == 0]

        base_result = await db.execute(
            select(
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
            ).where(and_(*conditions))
        )
        base_row = base_result.one()
        total_hours = float(base_row.total_hours or 0)

        # 成员分布
        member_result = await db.execute(
            select(
                PMWorklog.user_id,
                func.sum(PMWorklog.work_hours).label('hours'),
                PMWorklog.work_type,
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.user_id, PMWorklog.work_type)
        )
        member_map: dict = {}
        for row in member_result.all():
            uid = row.user_id
            if uid not in member_map:
                member_map[uid] = {'user_id': uid, 'total_hours': 0.0, 'work_type_breakdown': {}}
            member_map[uid]['total_hours'] += float(row.hours or 0)
            member_map[uid]['work_type_breakdown'][row.work_type] = (
                member_map[uid]['work_type_breakdown'].get(row.work_type, 0) + float(row.hours or 0)
            )
        member_distribution = list(member_map.values())

        # 模块类型占比（按来源分组）
        source_result = await db.execute(
            select(
                PMWorklog.source_type,
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.source_type)
        )
        source_distribution = [
            {
                'source_type': row.source_type,
                'hours': float(row.hours or 0),
                'percentage': round(float(row.hours or 0) / total_hours * 100, 2) if total_hours > 0 else 0,
            }
            for row in source_result.all()
        ]

        return {
            'total_hours': round(total_hours, 2),
            'total_man_days': round(total_hours / 8, 2),
            'member_count': base_row.member_count or 0,
            'member_distribution': member_distribution,
            'source_distribution': source_distribution,
        }

    async def get_requirement_effort_summary(
        self, db: AsyncSession, req_id: int
    ) -> dict:
        """
        获取需求级人力投入详情
        参数：
            db     (AsyncSession) : 数据库会话
            req_id (int)          : 父需求ID
        返回：
            dict: 含总工时、子需求分布、成员投入等数据字典
        """
        conditions = [PMWorklog.req_id == req_id, PMWorklog.del_flag == 0]

        base_result = await db.execute(
            select(
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
            ).where(and_(*conditions))
        )
        base_row = base_result.one()
        total_hours = float(base_row.total_hours or 0)

        # 成员分布
        member_result = await db.execute(
            select(
                PMWorklog.user_id,
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.user_id)
        )
        member_distribution = [
            {
                'user_id': row.user_id,
                'hours': float(row.hours or 0),
                'man_days': round(float(row.hours or 0) / 8, 2),
            }
            for row in member_result.all()
        ]

        return {
            'req_id': req_id,
            'total_hours': round(total_hours, 2),
            'total_man_days': round(total_hours / 8, 2),
            'member_count': base_row.member_count or 0,
            'member_distribution': member_distribution,
        }

    async def get_member_input_rate(
        self,
        db: AsyncSession,
        project_ids: list,
        date_start: Optional[str],
        date_end: Optional[str],
        release_id: Optional[int],
    ) -> list:
        """
        获取人员投入率分析（实际 vs 计划偏差分析）
        参数：
            db          (AsyncSession) : 数据库会话
            project_ids (list)         : 项目ID列表
            date_start  (str)          : 开始日期（可选）
            date_end    (str)          : 结束日期（可选）
            release_id  (int)          : 过滤版本（可选）
        返回：
            list: 每个成员的投入分析对象列表
        """
        conditions = [PMWorklog.del_flag == 0]
        if project_ids:
            conditions.append(PMWorklog.project_id.in_(project_ids))
        if date_start:
            conditions.append(PMWorklog.work_date >= date_start)
        if date_end:
            conditions.append(PMWorklog.work_date <= date_end)
        if release_id:
            conditions.append(PMWorklog.release_id == release_id)

        # 计算每个用户的总工时（跨项目）
        user_total_result = await db.execute(
            select(
                PMWorklog.user_id,
                func.sum(PMWorklog.work_hours).label('total_hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.user_id)
        )
        user_total_map = {row.user_id: float(row.total_hours or 0) for row in user_total_result.all()}

        if not user_total_map:
            return []

        # 计算每个用户在每个项目的工时
        user_project_result = await db.execute(
            select(
                PMWorklog.user_id,
                PMWorklog.project_id,
                func.sum(PMWorklog.work_hours).label('project_hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.user_id, PMWorklog.project_id)
        )
        user_project_map: dict = {}
        for row in user_project_result.all():
            uid = row.user_id
            if uid not in user_project_map:
                user_project_map[uid] = []
            user_project_map[uid].append({
                'project_id': row.project_id,
                'hours': float(row.project_hours or 0),
            })

        # 查询计划投入率配置
        plan_conditions = [PMProjectMemberConfig.del_flag == 0]
        if project_ids:
            plan_conditions.append(PMProjectMemberConfig.project_id.in_(project_ids))
        plan_result = await db.execute(
            select(PMProjectMemberConfig).where(and_(*plan_conditions))
        )
        plan_map: dict = {}
        for config in plan_result.scalars().all():
            plan_map[(config.user_id, config.project_id)] = {
                'plan_involvement': float(config.plan_involvement),
                'role_type': config.role_type,
            }

        # 组装结果
        members_result = []
        for user_id, total_hours in user_total_map.items():
            user_projects = user_project_map.get(user_id, [])

            # 计算整体实际投入率（取最主要项目的计划投入率做基准）
            primary_plan = 100.0
            for proj in user_projects:
                key = (user_id, proj['project_id'])
                if key in plan_map:
                    primary_plan = plan_map[key]['plan_involvement']
                    break

            actual_involvement = round(
                user_projects[0]['hours'] / total_hours * 100 if user_projects else 0, 2
            )
            involvement_gap = round(actual_involvement - primary_plan, 2)
            gap_status = 'overloaded' if involvement_gap > 20 else ('underloaded' if involvement_gap < -20 else 'normal')

            members_result.append({
                'user_id': user_id,
                'total_hours': round(total_hours, 2),
                'total_man_days': round(total_hours / 8, 2),
                'plan_involvement': primary_plan,
                'actual_involvement': actual_involvement,
                'involvement_gap': involvement_gap,
                'gap_status': gap_status,
                'project_allocation': user_projects,
            })

        return members_result

    async def get_effort_trend(
        self,
        db: AsyncSession,
        project_ids: list,
        granularity: str,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> list:
        """
        获取工时趋势数据（时间序列折线图）
        参数：
            db          (AsyncSession) : 数据库会话
            project_ids (list)         : 项目ID列表
            granularity (str)          : 粒度：day/week/month
            date_start  (str)          : 开始日期
            date_end    (str)          : 结束日期
        返回：
            list: 各时间点工时聚合数据列表
        """
        conditions = [PMWorklog.del_flag == 0]
        if project_ids:
            conditions.append(PMWorklog.project_id.in_(project_ids))
        if date_start:
            conditions.append(PMWorklog.work_date >= date_start)
        if date_end:
            conditions.append(PMWorklog.work_date <= date_end)

        # 按粒度确定分组表达式
        granularity_map = {
            'day': '%Y-%m-%d',
            'week': '%Y-%u',
            'month': '%Y-%m',
        }
        date_format = granularity_map.get(granularity, '%Y-%m')
        date_label = func.date_format(PMWorklog.work_date, date_format)

        result = await db.execute(
            select(
                date_label.label('date'),
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.sum(
                    case((PMWorklog.is_auto == 0, PMWorklog.work_hours), else_=0)
                ).label('manual_hours'),
                func.sum(
                    case((PMWorklog.is_auto == 1, PMWorklog.work_hours), else_=0)
                ).label('auto_hours'),
            )
            .where(and_(*conditions))
            .group_by(date_label)
            .order_by(date_label)
        )

        return [
            {
                'date': row.date,
                'total_hours': round(float(row.total_hours or 0), 2),
                'man_days': round(float(row.total_hours or 0) / 8, 2),
                'manual_hours': round(float(row.manual_hours or 0), 2),
                'auto_hours': round(float(row.auto_hours or 0), 2),
            }
            for row in result.all()
        ]

    async def get_duration_analysis(
        self,
        db: AsyncSession,
        project_id: int,
        release_id: Optional[int],
        obj_type: str,
    ) -> dict:
        """
        获取工期偏差分析（计划工期 vs 实际工期）
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            release_id (int)          : 版本ID（可选）
            obj_type   (str)          : 对象类型：requirement/sub_requirement/task/defect
        返回：
            dict: 含汇总统计和明细列表的字典
        """
        items = []

        if obj_type == 'requirement':
            conditions = [PMRequirement.project_id == project_id, PMRequirement.del_flag == 0]
            result = await db.execute(select(PMRequirement).where(and_(*conditions)))
            for req in result.scalars().all():
                if not req.start_date or not req.end_date:
                    continue
                plan_start = req.start_date if isinstance(req.start_date, date) else req.start_date.date()
                plan_end = req.end_date if isinstance(req.end_date, date) else req.end_date.date()
                plan_days = int(EffortCalcUtils.calc_work_days(plan_start, plan_end))
                actual_end_raw = req.completed_at or req.end_date
                actual_end = actual_end_raw.date() if isinstance(actual_end_raw, datetime) else actual_end_raw
                actual_days = int(EffortCalcUtils.calc_work_days(plan_start, actual_end))
                delay_days = actual_days - plan_days
                items.append({
                    'obj_type': 'requirement',
                    'obj_id': req.req_id,
                    'title': req.title,
                    'assignee_id': req.assignee_id,
                    'plan_start': plan_start.strftime('%Y-%m-%d'),
                    'plan_end': plan_end.strftime('%Y-%m-%d'),
                    'actual_end': actual_end.strftime('%Y-%m-%d'),
                    'plan_days': plan_days,
                    'actual_days': actual_days,
                    'delay_days': delay_days,
                    'status': 'delayed' if delay_days > 0 else ('ahead' if delay_days < 0 else 'on_time'),
                })

        elif obj_type == 'defect':
            conditions = [PMDefect.project_id == project_id, PMDefect.del_flag == 0]
            result = await db.execute(select(PMDefect).where(and_(*conditions)))
            for defect in result.scalars().all():
                if not defect.create_time:
                    continue
                plan_start = defect.create_time.date()
                plan_end_raw = defect.due_date
                if not plan_end_raw:
                    continue
                plan_end = plan_end_raw if isinstance(plan_end_raw, date) else plan_end_raw.date()
                plan_days = int(EffortCalcUtils.calc_work_days(plan_start, plan_end))
                actual_end_raw = defect.completed_at or defect.due_date
                actual_end = actual_end_raw.date() if isinstance(actual_end_raw, datetime) else actual_end_raw
                actual_days = int(EffortCalcUtils.calc_work_days(plan_start, actual_end))
                delay_days = actual_days - plan_days
                items.append({
                    'obj_type': 'defect',
                    'obj_id': defect.defect_id,
                    'title': defect.title,
                    'assignee_id': defect.assignee_id,
                    'plan_start': plan_start.strftime('%Y-%m-%d'),
                    'plan_end': plan_end.strftime('%Y-%m-%d'),
                    'actual_end': actual_end.strftime('%Y-%m-%d'),
                    'plan_days': plan_days,
                    'actual_days': actual_days,
                    'delay_days': delay_days,
                    'status': 'delayed' if delay_days > 0 else ('ahead' if delay_days < 0 else 'on_time'),
                })

        # 计算汇总统计
        total_items = len(items)
        on_time_count = sum(1 for i in items if i['status'] == 'on_time')
        delayed_count = sum(1 for i in items if i['status'] == 'delayed')
        ahead_count = sum(1 for i in items if i['status'] == 'ahead')
        on_time_rate = round(on_time_count / total_items * 100, 2) if total_items > 0 else 0
        avg_delay = round(
            sum(i['delay_days'] for i in items if i['delay_days'] > 0) / max(delayed_count, 1), 2
        ) if delayed_count > 0 else 0

        return {
            'summary': {
                'total_items': total_items,
                'on_time_count': on_time_count,
                'delayed_count': delayed_count,
                'ahead_count': ahead_count,
                'on_time_rate': on_time_rate,
                'avg_delay_days': avg_delay,
            },
            'items': items,
        }

    async def get_member_config_list(
        self, db: AsyncSession, project_id: int
    ) -> list:
        """
        获取项目成员人力配置列表
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
        返回：
            list: 成员配置信息字典列表
        """
        result = await db.execute(
            select(PMProjectMemberConfig).where(
                PMProjectMemberConfig.project_id == project_id,
                PMProjectMemberConfig.del_flag == 0,
            )
        )
        records = result.scalars().all()
        return [r.to_dict() for r in records]

    async def create_member_config(
        self, db: AsyncSession, data: dict, current_user
    ) -> PMProjectMemberConfig:
        """
        新增项目成员人力配置
        参数：
            db           (AsyncSession) : 数据库会话
            data         (dict)         : 配置数据
            current_user               : 操作用户
        返回：
            PMProjectMemberConfig: 新建的配置实例
        """
        # 唯一性检查（同项目同成员）
        exist = await db.execute(
            select(PMProjectMemberConfig).where(
                PMProjectMemberConfig.project_id == data['project_id'],
                PMProjectMemberConfig.user_id == data['user_id'],
                PMProjectMemberConfig.del_flag == 0,
            )
        )
        if exist.scalar_one_or_none():
            raise HTTPException(status_code=400, detail='该成员在此项目中已有配置，请勿重复添加')

        config = PMProjectMemberConfig(
            project_id=data['project_id'],
            user_id=data['user_id'],
            role_type=data.get('role_type', 'developer'),
            plan_involvement=Decimal(str(data.get('plan_involvement', 100))),
            join_date=data.get('join_date'),
            leave_date=data.get('leave_date'),
            remark=data.get('remark'),
            create_by=current_user.username,
            update_by=current_user.username,
        )
        db.add(config)
        await db.commit()
        await db.refresh(config)
        return config

    async def update_member_config(
        self, db: AsyncSession, config_id: int, data: dict, current_user
    ) -> PMProjectMemberConfig:
        """
        更新成员人力配置（角色/计划投入率/参与时段）
        参数：
            db        (AsyncSession) : 数据库会话
            config_id (int)          : 配置记录ID
            data      (dict)         : 待更新字段
            current_user            : 操作用户
        返回：
            PMProjectMemberConfig: 更新后的配置实例
        """
        result = await db.execute(
            select(PMProjectMemberConfig).where(
                PMProjectMemberConfig.config_id == config_id,
                PMProjectMemberConfig.del_flag == 0,
            )
        )
        config = result.scalar_one_or_none()
        if not config:
            raise HTTPException(status_code=404, detail='成员配置不存在')

        updatable = ['role_type', 'plan_involvement', 'join_date', 'leave_date', 'remark']
        for field in updatable:
            if field in data:
                if field == 'plan_involvement':
                    setattr(config, field, Decimal(str(data[field])))
                else:
                    setattr(config, field, data[field])

        config.update_by = current_user.username
        config.update_time = datetime.now()
        await db.commit()
        await db.refresh(config)
        return config

    async def delete_member_config(
        self, db: AsyncSession, config_id: int, current_user
    ) -> None:
        """
        逻辑删除成员人力配置
        参数：
            db        (AsyncSession) : 数据库会话
            config_id (int)          : 配置记录ID
            current_user            : 操作用户
        返回：
            None
        """
        result = await db.execute(
            select(PMProjectMemberConfig).where(
                PMProjectMemberConfig.config_id == config_id,
                PMProjectMemberConfig.del_flag == 0,
            )
        )
        config = result.scalar_one_or_none()
        if not config:
            raise HTTPException(status_code=404, detail='成员配置不存在')

        config.del_flag = 1
        config.update_by = current_user.username
        await db.commit()

    async def generate_effort_snapshot(
        self,
        db: AsyncSession,
        project_id: int,
        snapshot_date: date,
    ) -> None:
        """
        生成人力投入快照（供 Celery 定时任务每日调用）
        逻辑：
            1. 聚合截至 snapshot_date 的所有 pm_worklog 数据
            2. 计算 total_hours、total_man_days、member_count、auto_hours、manual_hours
            3. 生成 snapshot_detail JSON（成员/来源/工时类型/版本分布）
            4. UPSERT pm_effort_snapshot（相同 project_id + snapshot_date 则更新）
        参数：
            db            (AsyncSession) : 数据库会话
            project_id    (int)          : 项目ID
            snapshot_date (date)         : 快照日期
        返回：
            None
        """
        conditions = [
            PMWorklog.project_id == project_id,
            PMWorklog.del_flag == 0,
            PMWorklog.work_date <= snapshot_date,
        ]

        base_result = await db.execute(
            select(
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
                func.sum(
                    case((PMWorklog.is_auto == 1, PMWorklog.work_hours), else_=0)
                ).label('auto_hours'),
                func.sum(
                    case((PMWorklog.is_auto == 0, PMWorklog.work_hours), else_=0)
                ).label('manual_hours'),
            ).where(and_(*conditions))
        )
        base_row = base_result.one()
        total_hours = float(base_row.total_hours or 0)

        # 成员分布
        member_result = await db.execute(
            select(
                PMWorklog.user_id,
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .where(and_(*conditions))
            .group_by(PMWorklog.user_id)
        )
        member_dist = [
            {'user_id': row.user_id, 'hours': float(row.hours or 0), 'man_days': round(float(row.hours or 0) / 8, 2)}
            for row in member_result.all()
        ]

        snapshot_detail = json.dumps({
            'member_distribution': member_dist,
        }, ensure_ascii=False)

        # UPSERT 快照记录
        exist_result = await db.execute(
            select(PMEffortSnapshot).where(
                PMEffortSnapshot.snapshot_type == 'project',
                PMEffortSnapshot.project_id == project_id,
                PMEffortSnapshot.release_id.is_(None),
                PMEffortSnapshot.snapshot_date == snapshot_date,
            )
        )
        existing = exist_result.scalar_one_or_none()
        if existing:
            existing.total_hours = Decimal(str(total_hours))
            existing.total_man_days = Decimal(str(round(total_hours / 8, 2)))
            existing.member_count = base_row.member_count or 0
            existing.auto_hours = Decimal(str(float(base_row.auto_hours or 0)))
            existing.manual_hours = Decimal(str(float(base_row.manual_hours or 0)))
            existing.snapshot_detail = snapshot_detail
        else:
            snapshot = PMEffortSnapshot(
                snapshot_type='project',
                project_id=project_id,
                snapshot_date=snapshot_date,
                total_hours=Decimal(str(total_hours)),
                total_man_days=Decimal(str(round(total_hours / 8, 2))),
                member_count=base_row.member_count or 0,
                auto_hours=Decimal(str(float(base_row.auto_hours or 0))),
                manual_hours=Decimal(str(float(base_row.manual_hours or 0))),
                snapshot_detail=snapshot_detail,
            )
            db.add(snapshot)

        await db.commit()

    # ──────────────────────────────────────────────────────────────────────
    # 成本管理前端专用视图接口
    # 以下七个方法对应前端五大视图维度所需的精确数据格式
    # ──────────────────────────────────────────────────────────────────────

    # 工时类型中文标签和颜色映射
    _WORK_TYPE_META = {
        'development': ('需求/任务开发', '#409EFF'),
        'testing': ('测试', '#67C23A'),
        'bug_fix': ('缺陷修复', '#F56C6C'),
        'review': ('需求评审', '#E6A23C'),
        'devops': ('版本运维', '#909399'),
    }
    # 缺陷严重程度中文映射
    _SEVERITY_MAP = {
        'Critical': '严重', 'Blocker': '阻断', 'Major': '主要',
        'Minor': '次要', 'Trivial': '轻微',
    }
    # 发版状态中文映射
    _RELEASE_STATUS_MAP = {
        'draft': '草稿', 'scheduled': '已排期', 'in_progress': '发版中',
        'released': '已上线', 'rolled_back': '已回滚',
        're_planning': '重新规划中', 'cancelled': '已取消', 'archived': '已归档',
    }
    # 需求/任务状态中文映射
    _STATUS_MAP = {
        'Pending': '待处理', 'pending': '待处理',
        'InProgress': '进行中', 'in_progress': '进行中', 'In_Progress': '进行中',
        'Completed': '已完成', 'completed': '已完成', 'Done': '已完成',
        'Cancelled': '已取消', 'cancelled': '已取消',
        'OnHold': '搁置', 'Closed': '已关闭', 'closed': '已关闭',
        'New': '新建', 'Rejected': '已拒绝', 'not_started': '未开始',
    }
    # 成员角色中文映射
    _ROLE_MAP = {
        'pm': '项目经理', 'developer': '开发', 'tester': '测试',
        'designer': '设计', 'devops': '运维', 'other': '其他',
    }

    async def _fetch_user_nicknames(self, db: AsyncSession, user_ids: set) -> dict:
        """
        批量查询用户昵称
        参数：
            db       (AsyncSession) : 数据库会话
            user_ids (set)          : 用户ID集合
        返回：
            dict: {user_id: nickname} 字典
        """
        if not user_ids:
            return {}
        result = await db.execute(
            select(SysUser.user_id, SysUser.nickname).where(SysUser.user_id.in_(list(user_ids)))
        )
        return {row.user_id: (row.nickname or str(row.user_id)) for row in result.all()}

    async def _fetch_project_names(self, db: AsyncSession, project_ids: set) -> dict:
        """
        批量查询项目名称
        参数：
            db          (AsyncSession) : 数据库会话
            project_ids (set)          : 项目ID集合
        返回：
            dict: {project_id: project_name} 字典
        """
        if not project_ids:
            return {}
        result = await db.execute(
            select(PMProject.project_id, PMProject.project_name).where(
                PMProject.project_id.in_(list(project_ids)), PMProject.del_flag == 0
            )
        )
        return {row.project_id: row.project_name for row in result.all()}

    async def get_space_overview(
        self,
        db: AsyncSession,
        project_ids: Optional[List[int]],
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> dict:
        """
        获取工时总览（空间级）— 全局汇总卡片 + 各项目工时明细（含缺陷修复工时占比）
        参数：
            db          (AsyncSession)    : 数据库会话
            project_ids (list | None)     : 有权访问的项目ID列表，None 表示超管不限制
            date_start  (str)             : 过滤开始日期
            date_end    (str)             : 过滤截止日期
        返回：
            dict: { summary, projects }
        """
        conditions = [PMWorklog.del_flag == 0]
        if project_ids is not None:
            if not project_ids:
                return {
                    'summary': {'total_hours': 0, 'total_man_days': 0, 'participant_count': 0, 'defect_effort_ratio': 0},
                    'projects': [],
                }
            conditions.append(PMWorklog.project_id.in_(project_ids))
        if date_start:
            conditions.append(PMWorklog.work_date >= date_start)
        if date_end:
            conditions.append(PMWorklog.work_date <= date_end)

        # 全量汇总卡片
        total_result = await db.execute(
            select(
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.sum(case((PMWorklog.work_type == 'bug_fix', PMWorklog.work_hours), else_=0)).label('bug_fix_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
            ).where(and_(*conditions))
        )
        total_row = total_result.one()
        total_hours = float(total_row.total_hours or 0)
        bug_fix_hours = float(total_row.bug_fix_hours or 0)
        defect_ratio = round(bug_fix_hours / total_hours * 100, 2) if total_hours > 0 else 0

        # 项目粒度聚合
        project_result = await db.execute(
            select(
                PMWorklog.project_id,
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.sum(case((PMWorklog.work_type == 'bug_fix', PMWorklog.work_hours), else_=0)).label('bug_fix_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
            ).where(and_(*conditions)).group_by(PMWorklog.project_id)
        )
        project_rows = project_result.all()
        pid_set = {row.project_id for row in project_rows if row.project_id}
        project_name_map = await self._fetch_project_names(db, pid_set)

        projects = []
        for row in project_rows:
            if not row.project_id:
                continue
            ph = float(row.total_hours or 0)
            bfh = float(row.bug_fix_hours or 0)
            dr = round(bfh / ph * 100, 2) if ph > 0 else 0
            projects.append({
                'project_id': row.project_id,
                'project_name': project_name_map.get(row.project_id, f'项目{row.project_id}'),
                'total_hours': round(ph, 2),
                'man_days': round(ph / 8, 2),
                'participant_count': row.member_count or 0,
                'defect_effort_ratio': dr,
            })
        projects.sort(key=lambda x: x['total_hours'], reverse=True)

        return {
            'summary': {
                'total_hours': round(total_hours, 2),
                'total_man_days': round(total_hours / 8, 2),
                'participant_count': total_row.member_count or 0,
                'defect_effort_ratio': defect_ratio,
            },
            'projects': projects,
        }

    async def get_project_dashboard(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> dict:
        """
        获取项目级成本仪表盘（汇总卡片 + TOP5成员明细 + 工时类型分布）
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            date_start (str)          : 过滤开始日期
            date_end   (str)          : 过滤截止日期
        返回：
            dict: { summary, top5_members, work_type_distribution }
        """
        conditions = [PMWorklog.project_id == project_id, PMWorklog.del_flag == 0]
        if date_start:
            conditions.append(PMWorklog.work_date >= date_start)
        if date_end:
            conditions.append(PMWorklog.work_date <= date_end)

        # 汇总卡片
        base_result = await db.execute(
            select(
                func.sum(PMWorklog.work_hours).label('total_hours'),
                func.sum(case((PMWorklog.work_type == 'bug_fix', PMWorklog.work_hours), else_=0)).label('bug_fix_hours'),
                func.count(func.distinct(PMWorklog.user_id)).label('member_count'),
            ).where(and_(*conditions))
        )
        base_row = base_result.one()
        total_hours = float(base_row.total_hours or 0)
        bug_fix_hours = float(base_row.bug_fix_hours or 0)
        defect_ratio = round(bug_fix_hours / total_hours * 100, 2) if total_hours > 0 else 0

        # 各成员×工时类型聚合（确定主工时类型）
        member_result = await db.execute(
            select(
                PMWorklog.user_id, PMWorklog.work_type,
                func.sum(PMWorklog.work_hours).label('hours'),
            ).where(and_(*conditions)).group_by(PMWorklog.user_id, PMWorklog.work_type)
        )
        member_wt_map: dict = {}
        for row in member_result.all():
            uid = row.user_id
            if uid not in member_wt_map:
                member_wt_map[uid] = {'total': 0.0, 'wt': {}}
            member_wt_map[uid]['total'] += float(row.hours or 0)
            member_wt_map[uid]['wt'][row.work_type] = (
                member_wt_map[uid]['wt'].get(row.work_type, 0.0) + float(row.hours or 0)
            )

        # 批量查询昵称和角色配置
        user_ids = set(member_wt_map.keys())
        nickname_map = await self._fetch_user_nicknames(db, user_ids)
        role_result = await db.execute(
            select(PMProjectMemberConfig.user_id, PMProjectMemberConfig.role_type).where(
                PMProjectMemberConfig.project_id == project_id, PMProjectMemberConfig.del_flag == 0,
            )
        )
        role_map = {row.user_id: self._ROLE_MAP.get(row.role_type, '开发') for row in role_result.all()}

        # TOP5成员
        member_list = []
        for uid, data in member_wt_map.items():
            main_wt_key = max(data['wt'], key=data['wt'].__getitem__) if data['wt'] else 'development'
            main_wt_label = self._WORK_TYPE_META.get(main_wt_key, (main_wt_key, '#909399'))[0]
            ratio = round(data['total'] / total_hours * 100, 2) if total_hours > 0 else 0
            member_list.append({
                'user_id': uid,
                'nickname': nickname_map.get(uid, f'用户{uid}'),
                'role': role_map.get(uid, '开发'),
                'total_hours': round(data['total'], 2),
                'man_days': round(data['total'] / 8, 2),
                'main_work_type': main_wt_label,
                'ratio': ratio,
            })
        member_list.sort(key=lambda x: x['total_hours'], reverse=True)
        top5_members = member_list[:5]

        # 工时类型分布
        wt_result = await db.execute(
            select(PMWorklog.work_type, func.sum(PMWorklog.work_hours).label('hours'))
            .where(and_(*conditions)).group_by(PMWorklog.work_type)
        )
        work_type_distribution = []
        for row in wt_result.all():
            label, color = self._WORK_TYPE_META.get(row.work_type, (row.work_type, '#909399'))
            hrs = float(row.hours or 0)
            work_type_distribution.append({
                'work_type': row.work_type,
                'label': label,
                'color': color,
                'hours': round(hrs, 2),
                'percentage': round(hrs / total_hours * 100, 2) if total_hours > 0 else 0,
            })

        return {
            'summary': {
                'total_hours': round(total_hours, 2),
                'total_man_days': round(total_hours / 8, 2),
                'participant_count': base_row.member_count or 0,
                'defect_effort_ratio': defect_ratio,
            },
            'top5_members': top5_members,
            'work_type_distribution': work_type_distribution,
        }

    async def get_requirement_tree_effort(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> list:
        """
        获取需求层级工时树（父需求→子需求→子任务，含工期偏差和各层级工时数据）
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            date_start (str)          : 过滤开始日期（可选）
            date_end   (str)          : 过滤截止日期（可选）
        返回：
            list: 树形结构的需求列表
        """
        wl_conds = [PMWorklog.project_id == project_id, PMWorklog.del_flag == 0]
        if date_start:
            wl_conds.append(PMWorklog.work_date >= date_start)
        if date_end:
            wl_conds.append(PMWorklog.work_date <= date_end)

        # 批量聚合各维度工时（避免 N+1 查询）
        req_hours_result = await db.execute(
            select(PMWorklog.req_id, func.sum(PMWorklog.work_hours).label('hours'))
            .where(and_(*wl_conds, PMWorklog.req_id.isnot(None))).group_by(PMWorklog.req_id)
        )
        req_hours_map = {row.req_id: float(row.hours or 0) for row in req_hours_result.all()}

        sub_req_hours_result = await db.execute(
            select(PMWorklog.sub_req_id, func.sum(PMWorklog.work_hours).label('hours'))
            .where(and_(*wl_conds, PMWorklog.sub_req_id.isnot(None))).group_by(PMWorklog.sub_req_id)
        )
        sub_req_hours_map = {row.sub_req_id: float(row.hours or 0) for row in sub_req_hours_result.all()}

        task_hours_result = await db.execute(
            select(PMWorklog.task_id, func.sum(PMWorklog.work_hours).label('hours'))
            .where(and_(*wl_conds, PMWorklog.task_id.isnot(None))).group_by(PMWorklog.task_id)
        )
        task_hours_map = {row.task_id: float(row.hours or 0) for row in task_hours_result.all()}

        # 批量查询需求/子需求/任务数据
        req_result = await db.execute(
            select(PMRequirement).where(PMRequirement.project_id == project_id, PMRequirement.del_flag == 0)
        )
        requirements = req_result.scalars().all()

        sub_req_result = await db.execute(
            select(PMSubRequirement).where(
                PMSubRequirement.project_id == project_id, PMSubRequirement.del_flag == 0
            )
        )
        sub_requirements = sub_req_result.scalars().all()

        req_ids = [r.req_id for r in requirements]
        tasks = []
        if req_ids:
            task_result = await db.execute(
                select(PMTask).where(PMTask.requirement_id.in_(req_ids), PMTask.del_flag == 0)
            )
            tasks = task_result.scalars().all()

        # 批量查询昵称
        all_user_ids: set = set()
        for r in requirements:
            all_user_ids.update(filter(None, [r.developer_id, r.tester_id, r.assignee_id]))
        for s in sub_requirements:
            all_user_ids.update(filter(None, [s.developer_id, s.tester_id, s.assignee_id]))
        for t in tasks:
            all_user_ids.update(filter(None, [t.assignee_id]))
        nickname_map = await self._fetch_user_nicknames(db, all_user_ids)

        def _calc_deviation(obj):
            """计算计划/实际天数和偏差天数"""
            start_raw = getattr(obj, 'start_date', None)
            end_raw = getattr(obj, 'end_date', None)
            completed_raw = getattr(obj, 'completed_at', None)
            if not start_raw or not end_raw:
                return None, None, None
            start_d = start_raw if isinstance(start_raw, date) else start_raw.date()
            plan_end = end_raw if isinstance(end_raw, date) else end_raw.date()
            actual_end_raw = completed_raw or end_raw
            actual_end = actual_end_raw.date() if isinstance(actual_end_raw, datetime) else actual_end_raw
            plan_days = int(EffortCalcUtils.calc_work_days(start_d, plan_end))
            actual_days = int(EffortCalcUtils.calc_work_days(start_d, actual_end))
            return plan_days, actual_days, actual_days - plan_days

        # 建立子结构索引
        sub_req_by_req: dict = {}
        for sr in sub_requirements:
            sub_req_by_req.setdefault(sr.requirement_id, []).append(sr)
        task_by_sub: dict = {}
        task_by_req: dict = {}
        for t in tasks:
            if t.sub_requirement_id:
                task_by_sub.setdefault(t.sub_requirement_id, []).append(t)
            elif t.requirement_id:
                task_by_req.setdefault(t.requirement_id, []).append(t)

        # 构建树形结构
        tree = []
        for req in requirements:
            pd, ad, dd = _calc_deviation(req)
            req_node = {
                'id': req.req_id, 'type': 'requirement', 'title': req.title,
                'status': self._STATUS_MAP.get(req.status, req.status or '--'),
                'developer': nickname_map.get(req.developer_id, '--') if req.developer_id else '--',
                'tester': nickname_map.get(req.tester_id, '--') if req.tester_id else '--',
                'plan_days': pd, 'actual_days': ad, 'delay_days': dd,
                'total_hours': round(req_hours_map.get(req.req_id, 0), 2),
                'children': [],
            }
            for sr in sub_req_by_req.get(req.req_id, []):
                spd, sad, sdd = _calc_deviation(sr)
                sr_node = {
                    'id': sr.sub_req_id, 'type': 'sub_requirement', 'title': sr.title,
                    'status': self._STATUS_MAP.get(sr.status, sr.status or '--'),
                    'developer': nickname_map.get(sr.developer_id, '--') if sr.developer_id else '--',
                    'tester': nickname_map.get(sr.tester_id, '--') if sr.tester_id else '--',
                    'plan_days': spd, 'actual_days': sad, 'delay_days': sdd,
                    'total_hours': round(sub_req_hours_map.get(sr.sub_req_id, 0), 2),
                    'children': [],
                }
                for t in task_by_sub.get(sr.sub_req_id, []):
                    tpd, tad, tdd = _calc_deviation(t)
                    sr_node['children'].append({
                        'id': t.task_id, 'type': 'task', 'title': t.title,
                        'status': self._STATUS_MAP.get(t.status, t.status or '--'),
                        'developer': nickname_map.get(t.assignee_id, '--') if t.assignee_id else '--',
                        'tester': '--', 'plan_days': tpd, 'actual_days': tad, 'delay_days': tdd,
                        'total_hours': round(task_hours_map.get(t.task_id, 0), 2), 'children': [],
                    })
                req_node['children'].append(sr_node)
            for t in task_by_req.get(req.req_id, []):
                tpd, tad, tdd = _calc_deviation(t)
                req_node['children'].append({
                    'id': t.task_id, 'type': 'task', 'title': t.title,
                    'status': self._STATUS_MAP.get(t.status, t.status or '--'),
                    'developer': nickname_map.get(t.assignee_id, '--') if t.assignee_id else '--',
                    'tester': '--', 'plan_days': tpd, 'actual_days': tad, 'delay_days': tdd,
                    'total_hours': round(task_hours_map.get(t.task_id, 0), 2), 'children': [],
                })
            tree.append(req_node)

        return tree

    async def get_release_effort_list(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> list:
        """
        获取版本工时分析列表（含计划/实际工期对比、工时汇总、完成率）
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            date_start (str)          : 过滤开始日期（可选）
            date_end   (str)          : 过滤截止日期（可选）
        返回：
            list: 各版本工时明细列表
        """
        release_result = await db.execute(
            select(PMReleasePlan).where(
                PMReleasePlan.project_id == project_id, PMReleasePlan.del_flag == 0,
            ).order_by(PMReleasePlan.create_time.desc())
        )
        releases = release_result.scalars().all()
        if not releases:
            return []

        release_ids = [r.release_id for r in releases]
        wl_conds = [
            PMWorklog.project_id == project_id,
            PMWorklog.release_id.in_(release_ids),
            PMWorklog.del_flag == 0,
        ]
        if date_start:
            wl_conds.append(PMWorklog.work_date >= date_start)
        if date_end:
            wl_conds.append(PMWorklog.work_date <= date_end)

        hours_result = await db.execute(
            select(PMWorklog.release_id, func.sum(PMWorklog.work_hours).label('hours'))
            .where(and_(*wl_conds)).group_by(PMWorklog.release_id)
        )
        hours_map = {row.release_id: float(row.hours or 0) for row in hours_result.all()}

        today = date.today()
        result = []
        for rel in releases:
            plan_days = actual_days = delay_days = None
            if rel.create_time and rel.planned_date:
                create_d = rel.create_time.date() if isinstance(rel.create_time, datetime) else rel.create_time
                plan_d = rel.planned_date if isinstance(rel.planned_date, date) else rel.planned_date
                plan_days = int(EffortCalcUtils.calc_work_days(create_d, plan_d))
                if rel.actual_date:
                    actual_end_d = rel.actual_date.date() if isinstance(rel.actual_date, datetime) else rel.actual_date
                elif rel.status in ('released', 'rolled_back', 'archived'):
                    actual_end_d = plan_d
                else:
                    actual_end_d = today
                actual_days = int(EffortCalcUtils.calc_work_days(create_d, actual_end_d))
                delay_days = actual_days - plan_days

            result.append({
                'release_id': rel.release_id,
                'release_no': rel.release_no,
                'release_name': rel.release_name,
                'status': self._RELEASE_STATUS_MAP.get(rel.status, rel.status),
                'req_count': rel.req_count or 0,
                'completed_req': rel.completed_req_count or 0,
                'plan_days': plan_days,
                'actual_days': actual_days,
                'delay_days': delay_days,
                'total_hours': round(hours_map.get(rel.release_id, 0), 2),
                'planned_date': rel.planned_date.strftime('%Y-%m-%d') if rel.planned_date else None,
                'actual_date': rel.actual_date.strftime('%Y-%m-%d') if rel.actual_date else None,
            })

        return result

    async def get_defect_effort_analysis(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> dict:
        """
        获取缺陷工时专项分析（按严重程度聚合+汇总卡片）
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            date_start (str)          : 过滤开始日期（可选）
            date_end   (str)          : 过滤截止日期（可选）
        返回：
            dict: { summary, by_severity }
        """
        defect_conds = [PMDefect.project_id == project_id, PMDefect.del_flag == 0]
        if date_start:
            defect_conds.append(PMDefect.create_time >= date_start)
        if date_end:
            defect_conds.append(PMDefect.create_time <= date_end)

        # 各严重程度缺陷总量
        defect_stats_result = await db.execute(
            select(PMDefect.severity, func.count(PMDefect.defect_id).label('count'))
            .where(and_(*defect_conds)).group_by(PMDefect.severity)
        )
        defect_count_by_sev = {row.severity: row.count for row in defect_stats_result.all()}
        total_defects = sum(defect_count_by_sev.values())
        critical_defects = defect_count_by_sev.get('Critical', 0) + defect_count_by_sev.get('Blocker', 0)

        # 各严重程度修复工时（关联工时表和缺陷表）
        wl_defect_conds = [
            PMWorklog.project_id == project_id,
            PMWorklog.work_type == 'bug_fix',
            PMWorklog.defect_id.isnot(None),
            PMWorklog.del_flag == 0,
            PMDefect.del_flag == 0,
        ]
        if date_start:
            wl_defect_conds.append(PMWorklog.work_date >= date_start)
        if date_end:
            wl_defect_conds.append(PMWorklog.work_date <= date_end)

        severity_hours_result = await db.execute(
            select(
                PMDefect.severity,
                func.count(func.distinct(PMDefect.defect_id)).label('count'),
                func.sum(PMWorklog.work_hours).label('hours'),
            )
            .join(PMDefect, PMWorklog.defect_id == PMDefect.defect_id)
            .where(and_(*wl_defect_conds))
            .group_by(PMDefect.severity)
        )
        severity_map: dict = {}
        total_fix_hours = 0.0
        for row in severity_hours_result.all():
            hrs = float(row.hours or 0)
            cnt = row.count or 0
            total_fix_hours += hrs
            severity_map[row.severity] = {
                'count': max(cnt, defect_count_by_sev.get(row.severity, 0)),
                'hours': round(hrs, 2),
                'avg_hours': round(hrs / max(cnt, 1), 2),
            }

        # 合并无工时的严重度
        all_severities = set(defect_count_by_sev.keys()) | set(severity_map.keys())
        by_severity = []
        for sev in all_severities:
            chinese_sev = self._SEVERITY_MAP.get(sev, sev)
            if sev in severity_map:
                item = severity_map[sev].copy()
                item['severity'] = chinese_sev
                item['count'] = max(item['count'], defect_count_by_sev.get(sev, 0))
            else:
                item = {'severity': chinese_sev, 'count': defect_count_by_sev.get(sev, 0), 'hours': 0.0, 'avg_hours': 0.0}
            by_severity.append(item)
        by_severity.sort(key=lambda x: x['count'], reverse=True)

        avg_repair_hours = round(total_fix_hours / max(total_defects, 1), 2) if total_defects > 0 else 0

        return {
            'summary': {
                'total_defects': total_defects,
                'total_repair_hours': round(total_fix_hours, 2),
                'avg_repair_hours': avg_repair_hours,
                'critical_defects': critical_defects,
            },
            'by_severity': by_severity,
        }

    async def get_test_effort_analysis(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> dict:
        """
        获取测试工时专项分析（按测试计划聚合，含用例通过率）
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            date_start (str)          : 过滤开始日期（可选）
            date_end   (str)          : 过滤截止日期（可选）
        返回：
            dict: { summary, by_plan }
        """
        wl_conds = [
            PMWorklog.project_id == project_id,
            PMWorklog.work_type == 'testing',
            PMWorklog.del_flag == 0,
        ]
        if date_start:
            wl_conds.append(PMWorklog.work_date >= date_start)
        if date_end:
            wl_conds.append(PMWorklog.work_date <= date_end)

        total_test_hours = float(
            (await db.execute(
                select(func.sum(PMWorklog.work_hours)).where(and_(*wl_conds))
            )).scalar() or 0
        )

        # 各测试计划工时
        plan_hours_result = await db.execute(
            select(PMWorklog.test_plan_id, func.sum(PMWorklog.work_hours).label('hours'))
            .where(and_(*wl_conds, PMWorklog.test_plan_id.isnot(None))).group_by(PMWorklog.test_plan_id)
        )
        plan_hours_map = {row.test_plan_id: float(row.hours or 0) for row in plan_hours_result.all()}

        # 测试计划基本信息
        plan_result = await db.execute(
            select(TestPlan).where(TestPlan.project_id == project_id, TestPlan.del_flag == 0)
        )
        plans = plan_result.scalars().all()
        plan_ids = [p.plan_id for p in plans]

        # 各计划用例通过率
        plan_case_stats: dict = {}
        total_cases = total_passed = 0
        if plan_ids:
            case_result = await db.execute(
                select(
                    TestCase.plan_id,
                    func.count(TestCase.case_id).label('total'),
                    func.sum(case((TestCase.case_status == 1, 1), else_=0)).label('passed'),
                ).where(TestCase.plan_id.in_(plan_ids)).group_by(TestCase.plan_id)
            )
            for row in case_result.all():
                total = row.total or 0
                passed = int(row.passed or 0)
                total_cases += total
                total_passed += passed
                plan_case_stats[row.plan_id] = f'{round(passed / total * 100, 1)}%' if total > 0 else '--'

        overall_pass_rate = f'{round(total_passed / total_cases * 100, 1)}%' if total_cases > 0 else '--'

        by_plan = []
        for plan in plans:
            hrs = plan_hours_map.get(plan.plan_id, 0.0)
            by_plan.append({
                'plan_id': plan.plan_id,
                'plan_name': plan.plan_name,
                'hours': round(hrs, 2),
                'man_days': round(hrs / 8, 2),
                'case_pass_rate': plan_case_stats.get(plan.plan_id, '--'),
            })

        return {
            'summary': {
                'total_test_hours': round(total_test_hours, 2),
                'total_test_man_days': round(total_test_hours / 8, 2),
                'overall_pass_rate': overall_pass_rate,
            },
            'by_plan': by_plan,
        }

    async def get_member_effort_list(
        self,
        db: AsyncSession,
        project_id: int,
        date_start: Optional[str],
        date_end: Optional[str],
    ) -> list:
        """
        获取项目成员工时明细列表（含昵称、角色、主要工时类型、占比）
        参数：
            db         (AsyncSession) : 数据库会话
            project_id (int)          : 项目ID
            date_start (str)          : 过滤开始日期（可选）
            date_end   (str)          : 过滤截止日期（可选）
        返回：
            list: 成员工时明细列表（按工时降序）
        """
        conditions = [PMWorklog.project_id == project_id, PMWorklog.del_flag == 0]
        if date_start:
            conditions.append(PMWorklog.work_date >= date_start)
        if date_end:
            conditions.append(PMWorklog.work_date <= date_end)

        # 成员×工时类型聚合
        result = await db.execute(
            select(
                PMWorklog.user_id, PMWorklog.work_type,
                func.sum(PMWorklog.work_hours).label('hours'),
            ).where(and_(*conditions)).group_by(PMWorklog.user_id, PMWorklog.work_type)
        )
        member_wt_map: dict = {}
        total_val = 0.0
        for row in result.all():
            uid = row.user_id
            hrs = float(row.hours or 0)
            if uid not in member_wt_map:
                member_wt_map[uid] = {'total': 0.0, 'wt': {}}
            member_wt_map[uid]['total'] += hrs
            member_wt_map[uid]['wt'][row.work_type] = member_wt_map[uid]['wt'].get(row.work_type, 0.0) + hrs
            total_val += hrs

        user_ids = set(member_wt_map.keys())
        nickname_map = await self._fetch_user_nicknames(db, user_ids)
        role_result = await db.execute(
            select(PMProjectMemberConfig.user_id, PMProjectMemberConfig.role_type).where(
                PMProjectMemberConfig.project_id == project_id, PMProjectMemberConfig.del_flag == 0,
            )
        )
        role_map = {row.user_id: self._ROLE_MAP.get(row.role_type, '开发') for row in role_result.all()}

        members = []
        for uid, data in member_wt_map.items():
            main_wt_key = max(data['wt'], key=data['wt'].__getitem__) if data['wt'] else 'development'
            main_wt_label = self._WORK_TYPE_META.get(main_wt_key, (main_wt_key, '#909399'))[0]
            ratio = round(data['total'] / total_val * 100, 2) if total_val > 0 else 0
            members.append({
                'user_id': uid,
                'nickname': nickname_map.get(uid, f'用户{uid}'),
                'role': role_map.get(uid, '开发'),
                'total_hours': round(data['total'], 2),
                'man_days': round(data['total'] / 8, 2),
                'main_work_type': main_wt_label,
                'ratio': ratio,
            })
        members.sort(key=lambda x: x['total_hours'], reverse=True)
        return members

