from sqlalchemy import String, Integer, BigInteger, DateTime, Date, Text, Numeric
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime, date
from backend_fastapi.db.session import Base
from typing import Optional
from decimal import Decimal


class PMWorklog(Base):
    """
    工时记录表 ORM 模型
    对应数据库表：pm_worklog
    字段说明：
        source_type  - 工时来源：manual(手动)/auto_req/auto_sub_req/auto_task/auto_defect/auto_test_plan/auto_test_case
        source_id    - 来源对象的主键ID（source_type 非 manual 时记录）
        work_hours   - 可为空（系统推算时先填 work_days，再换算回填）
        work_days    - 工作日天数（自动推算时记录工期）
        is_auto      - 是否系统推算标识
    注意：本模型不含任何金额字段，所有字段均为人力投入维度
    """
    __tablename__ = 'pm_worklog'

    worklog_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    space_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    release_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    req_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    sub_req_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    task_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    defect_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    test_plan_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    test_case_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    work_date: Mapped[date] = mapped_column(Date, nullable=False)
    work_hours: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2))
    work_days: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 2))
    source_type: Mapped[str] = mapped_column(String(30), default='manual')
    source_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    work_type: Mapped[str] = mapped_column(String(30), default='development')
    work_content: Mapped[Optional[str]] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(String(20), default='submitted')
    reviewer_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    review_time: Mapped[Optional[datetime]] = mapped_column(DateTime)
    review_remark: Mapped[Optional[str]] = mapped_column(String(500))
    is_auto: Mapped[int] = mapped_column(Integer, default=0)
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        """
        转为接口响应字典，含完整工时信息
        返回：
            dict: 工时记录完整信息字典
        """
        return {
            'worklog_id': self.worklog_id,
            'project_id': self.project_id,
            'space_id': self.space_id,
            'release_id': self.release_id,
            'req_id': self.req_id,
            'sub_req_id': self.sub_req_id,
            'task_id': self.task_id,
            'defect_id': self.defect_id,
            'test_plan_id': self.test_plan_id,
            'test_case_id': self.test_case_id,
            'user_id': self.user_id,
            'work_date': self.work_date.strftime('%Y-%m-%d') if self.work_date else None,
            'work_hours': float(self.work_hours) if self.work_hours is not None else None,
            'work_days': float(self.work_days) if self.work_days is not None else None,
            'source_type': self.source_type,
            'source_id': self.source_id,
            'work_type': self.work_type,
            'work_content': self.work_content,
            'status': self.status,
            'is_auto': self.is_auto,
            'reviewer_id': self.reviewer_id,
            'review_time': self.review_time.strftime('%Y-%m-%d %H:%M:%S') if self.review_time else None,
            'review_remark': self.review_remark,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class PMProjectMemberConfig(Base):
    """
    项目成员人力配置表 ORM 模型
    对应数据库表：pm_project_member_config
    字段说明：
        role_type        - 成员角色：pm/developer/tester/designer/devops/other
        plan_involvement - 计划投入率（%），如 50 表示该成员预计半时投入此项目
        join_date        - 加入项目日期，用于投入率同期范围计算
        leave_date       - 离开日期，NULL 表示持续参与
    注意：本表不含任何金额字段，仅关注人力资源分配维度
    """
    __tablename__ = 'pm_project_member_config'

    config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    role_type: Mapped[str] = mapped_column(String(30), default='developer')
    plan_involvement: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=100.00)
    join_date: Mapped[Optional[date]] = mapped_column(Date)
    leave_date: Mapped[Optional[date]] = mapped_column(Date)
    remark: Mapped[Optional[str]] = mapped_column(String(200))
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        """
        转为接口响应字典
        返回：
            dict: 成员人力配置信息字典
        """
        return {
            'config_id': self.config_id,
            'project_id': self.project_id,
            'user_id': self.user_id,
            'role_type': self.role_type,
            'plan_involvement': float(self.plan_involvement) if self.plan_involvement is not None else 100.0,
            'join_date': self.join_date.strftime('%Y-%m-%d') if self.join_date else None,
            'leave_date': self.leave_date.strftime('%Y-%m-%d') if self.leave_date else None,
            'remark': self.remark,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class PMEffortSnapshot(Base):
    """
    人力投入快照表 ORM 模型
    对应数据库表：pm_effort_snapshot
    字段说明：
        snapshot_type   - project(项目级快照)/release(版本级快照)
        total_man_days  - 总人天数（total_hours / 8 换算）
        auto_hours      - 其中系统推算工时
        manual_hours    - 其中手动填报工时
        snapshot_detail - 详细 JSON（含成员工时分布、来源类型分布、模块类型分布）
    注意：本表不含任何成本金额字段，纯人力投入指标
    """
    __tablename__ = 'pm_effort_snapshot'

    snapshot_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    snapshot_type: Mapped[str] = mapped_column(String(20), default='project')
    project_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    release_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    total_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0.00)
    total_man_days: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0.00)
    member_count: Mapped[int] = mapped_column(Integer, default=0)
    auto_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0.00)
    manual_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0.00)
    snapshot_detail: Mapped[Optional[str]] = mapped_column(Text)
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self):
        """
        转为接口响应字典
        返回：
            dict: 人力投入快照信息字典
        """
        return {
            'snapshot_id': self.snapshot_id,
            'snapshot_type': self.snapshot_type,
            'project_id': self.project_id,
            'release_id': self.release_id,
            'snapshot_date': self.snapshot_date.strftime('%Y-%m-%d') if self.snapshot_date else None,
            'total_hours': float(self.total_hours) if self.total_hours else 0.0,
            'total_man_days': float(self.total_man_days) if self.total_man_days else 0.0,
            'member_count': self.member_count,
            'auto_hours': float(self.auto_hours) if self.auto_hours else 0.0,
            'manual_hours': float(self.manual_hours) if self.manual_hours else 0.0,
            'snapshot_detail': self.snapshot_detail,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }
