from sqlalchemy import String, Integer, BigInteger, DateTime, Date, Text, Numeric
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime, date
from backend_fastapi.db.session import Base
from backend_fastapi.core.utils import parse_ids_field
from typing import Optional
from decimal import Decimal


class PMReleasePlan(Base):
    """
    发版计划主表 ORM 模型
    对应数据库表：pm_release_plan
    字段说明：
        release_no          - 发版号，同一项目内唯一
        release_type        - 版本类型：major/minor/patch/hotfix
        status              - 版本状态状态机值
        req_count           - 关联需求数（冗余字段）
        completed_req_count - 已完成需求数（冗余字段）
        total_work_hours    - 版本总投入工时（冗余字段）
    """
    __tablename__ = 'pm_release_plan'

    release_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    release_no: Mapped[str] = mapped_column(String(50), nullable=False)
    release_name: Mapped[str] = mapped_column(String(200), nullable=False)
    project_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    space_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    release_type: Mapped[str] = mapped_column(String(20), default='minor')
    status: Mapped[str] = mapped_column(String(30), default='draft')
    planned_date: Mapped[Optional[date]] = mapped_column(Date)
    actual_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    environment: Mapped[Optional[str]] = mapped_column(String(100))
    owner_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    owner_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 负责人ID列表(JSON数组)
    release_note: Mapped[Optional[str]] = mapped_column(Text)
    risk_assessment: Mapped[Optional[str]] = mapped_column(Text)
    rollback_plan: Mapped[Optional[str]] = mapped_column(Text)
    is_hotfix: Mapped[int] = mapped_column(Integer, default=0)
    req_count: Mapped[int] = mapped_column(Integer, default=0)
    completed_req_count: Mapped[int] = mapped_column(Integer, default=0)
    defect_count: Mapped[int] = mapped_column(Integer, default=0)
    total_work_hours: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0.00)
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)
    actual_release_date: Mapped[Optional[datetime]] = mapped_column(DateTime)
    rollback_date: Mapped[Optional[datetime]] = mapped_column(DateTime)

    def to_dict(self):
        """
        转为接口响应字典，含完整版本信息
        返回：
            dict: 版本计划完整信息字典
        """
        return {
            'release_id': self.release_id,
            'release_no': self.release_no,
            'release_name': self.release_name,
            'project_id': self.project_id,
            'space_id': self.space_id,
            'release_type': self.release_type,
            'status': self.status,
            'planned_date': self.planned_date.strftime('%Y-%m-%d') if self.planned_date else None,
            'actual_date': self.actual_date.strftime('%Y-%m-%d %H:%M:%S') if self.actual_date else None,
            'environment': self.environment,
            'owner_id': self.owner_id,
            'owner_ids': parse_ids_field(self.owner_ids),
            'release_note': self.release_note,
            'risk_assessment': self.risk_assessment,
            'rollback_plan': self.rollback_plan,
            'is_hotfix': self.is_hotfix,
            'req_count': self.req_count,
            'completed_req_count': self.completed_req_count,
            'defect_count': self.defect_count,
            'total_work_hours': float(self.total_work_hours) if self.total_work_hours else 0.0,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'del_flag': self.del_flag,
            'actual_release_date': self.actual_release_date.strftime('%Y-%m-%d %H:%M:%S') if self.actual_release_date else None,
            'rollback_date': self.rollback_date.strftime('%Y-%m-%d %H:%M:%S') if self.rollback_date else None,
        }


class PMReleaseRequirement(Base):
    """
    版本需求关联表 ORM 模型
    对应数据库表：pm_release_requirement
    字段说明：
        req_id / sub_req_id  - 两者必填其一
        req_type             - requirement 或 sub_requirement
        inclusion_status     - included(已纳入)/excluded(已剔除)/pending(待确认)
        priority_in_release  - 在本版本中的交付优先级
        is_primary           - 1=主版本关联（列表展示），0=历史关联（已被回滚替代）
    """
    __tablename__ = 'pm_release_requirement'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    req_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    sub_req_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    req_type: Mapped[str] = mapped_column(String(20), default='requirement')
    inclusion_status: Mapped[str] = mapped_column(String(20), default='included')
    is_rollback_needed: Mapped[int] = mapped_column(Integer, default=0)
    rollback_reason: Mapped[Optional[str]] = mapped_column(String(500))
    priority_in_release: Mapped[str] = mapped_column(String(20), default='normal')
    remark: Mapped[Optional[str]] = mapped_column(String(500))
    is_primary: Mapped[int] = mapped_column(Integer, default=1)
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self):
        """
        转为接口响应字典
        返回：
            dict: 版本需求关联信息字典
        """
        return {
            'id': self.id,
            'release_id': self.release_id,
            'req_id': self.req_id,
            'sub_req_id': self.sub_req_id,
            'req_type': self.req_type,
            'inclusion_status': self.inclusion_status,
            'is_rollback_needed': self.is_rollback_needed,
            'rollback_reason': self.rollback_reason,
            'priority_in_release': self.priority_in_release,
            'remark': self.remark,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class PMReleaseRollback(Base):
    """
    版本回滚记录表 ORM 模型
    对应数据库表：pm_release_rollback
    字段说明：
        rollback_type           - full_rollback(全量)/partial_rollback(部分)
        rollback_to_release_id  - 回滚到的基线版本ID（NULL表示回滚到无版本状态）
        rollback_scope          - 部分回滚时的需求范围（JSON数组）
        new_release_id          - 回滚后新创建的重新规划版本ID
    """
    __tablename__ = 'pm_release_rollback'

    rollback_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    rollback_type: Mapped[str] = mapped_column(String(30), default='full_rollback')
    rollback_to_release_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    rollback_reason: Mapped[str] = mapped_column(Text, nullable=False)
    rollback_scope: Mapped[Optional[str]] = mapped_column(Text)
    impact_assessment: Mapped[Optional[str]] = mapped_column(Text)
    rollback_operator_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    rollback_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    status: Mapped[str] = mapped_column(String(20), default='completed')
    new_release_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    remark: Mapped[Optional[str]] = mapped_column(String(500))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self):
        """
        转为接口响应字典
        返回：
            dict: 回滚记录信息字典
        """
        return {
            'rollback_id': self.rollback_id,
            'release_id': self.release_id,
            'rollback_type': self.rollback_type,
            'rollback_to_release_id': self.rollback_to_release_id,
            'rollback_reason': self.rollback_reason,
            'rollback_scope': self.rollback_scope,
            'impact_assessment': self.impact_assessment,
            'rollback_operator_id': self.rollback_operator_id,
            'rollback_time': self.rollback_time.strftime('%Y-%m-%d %H:%M:%S') if self.rollback_time else None,
            'status': self.status,
            'new_release_id': self.new_release_id,
            'remark': self.remark,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class PMReleaseStatusLog(Base):
    """
    版本状态变更日志表 ORM 模型
    对应数据库表：pm_release_status_log
    字段说明：
        from_status  - 初次创建时为 None
        extra_data   - 扩展信息（JSON），如关联的回滚记录ID
    """
    __tablename__ = 'pm_release_status_log'

    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    release_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    from_status: Mapped[Optional[str]] = mapped_column(String(30))
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    operator_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    operator_name: Mapped[Optional[str]] = mapped_column(String(64))
    operate_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    remark: Mapped[Optional[str]] = mapped_column(String(500))
    extra_data: Mapped[Optional[str]] = mapped_column(Text)

    def to_dict(self):
        """
        转为接口响应字典
        返回：
            dict: 状态变更日志信息字典
        """
        return {
            'log_id': self.log_id,
            'release_id': self.release_id,
            'from_status': self.from_status,
            'to_status': self.to_status,
            'operator_id': self.operator_id,
            'operator_name': self.operator_name,
            'operate_time': self.operate_time.strftime('%Y-%m-%d %H:%M:%S') if self.operate_time else None,
            'remark': self.remark,
            'extra_data': self.extra_data,
        }
