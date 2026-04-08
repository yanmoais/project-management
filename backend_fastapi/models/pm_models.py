from sqlalchemy import String, Integer, BigInteger, DateTime, Date, Text, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime
from backend_fastapi.db.session import Base
from backend_fastapi.core.utils import parse_ids_field
from typing import Optional

class PMProject(Base):
    """
    项目管理表
    """
    __tablename__ = 'pm_project'

    project_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    project_name: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    project_code: Mapped[Optional[str]] = mapped_column(String(50))
    project_type: Mapped[Optional[str]] = mapped_column(String(50), default='Development')
    status: Mapped[Optional[str]] = mapped_column(String(20), default='Planning')
    priority: Mapped[Optional[str]] = mapped_column(String(20), default='Normal')
    owner_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    owner_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 负责人ID列表(JSON数组)
    start_date: Mapped[Optional[datetime]] = mapped_column(Date)
    end_date: Mapped[Optional[datetime]] = mapped_column(Date)
    progress: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    description: Mapped[Optional[str]] = mapped_column(Text)
    tags: Mapped[Optional[str]] = mapped_column(Text) # JSON string
    comments: Mapped[Optional[str]] = mapped_column(Text) # JSON string
    attachments: Mapped[Optional[str]] = mapped_column(Text) # JSON string
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)
    space_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    dept_id: Mapped[Optional[int]] = mapped_column(BigInteger)  # 项目归属部门ID

    def to_dict(self):
        return {
            'project_id': self.project_id,
            'project_name': self.project_name,
            'project_code': self.project_code,
            'project_type': self.project_type,
            'status': self.status,
            'priority': self.priority,
            'owner_id': self.owner_id,
            'owner_ids': parse_ids_field(self.owner_ids),
            'start_date': self.start_date.strftime('%Y-%m-%d') if self.start_date else None,
            'end_date': self.end_date.strftime('%Y-%m-%d') if self.end_date else None,
            'progress': self.progress,
            'description': self.description,
            'tags': self.tags,
            'comments': self.comments,
            'attachments': self.attachments,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'space_id': self.space_id,
            'dept_id': self.dept_id,
        }

class PMDefect(Base):
    """
    缺陷管理表
    """
    __tablename__ = 'pm_defect'

    defect_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    defect_code: Mapped[Optional[str]] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    project_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    module_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    defect_type: Mapped[Optional[str]] = mapped_column(String(50), default='Functional')
    severity: Mapped[Optional[str]] = mapped_column(String(20), default='Major')
    priority: Mapped[Optional[str]] = mapped_column(String(20), default='Medium')
    status: Mapped[Optional[str]] = mapped_column(String(50), default='New')
    reporter_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    reporter_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 报告人ID列表(JSON数组)
    assignee_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    assignee_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 处理人ID列表(JSON数组)
    linked_req_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    linked_task_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    case_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    environment: Mapped[Optional[str]] = mapped_column(String(100))
    version: Mapped[Optional[str]] = mapped_column(String(50))
    due_date: Mapped[Optional[datetime]] = mapped_column(Date)
    progress: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)
    attachments: Mapped[Optional[str]] = mapped_column(Text)  # JSON 字符串，存储附件列表
    comments: Mapped[Optional[str]] = mapped_column(Text)     # JSON 字符串，存储评论列表

    def to_dict(self):
        """
        将模型实例转换为字典，供接口响应使用。

        返回:
            dict: 包含缺陷所有字段的字典
        """
        return {
            'defect_id': self.defect_id,
            'defect_code': self.defect_code,
            'title': self.title,
            'description': self.description,
            'project_id': self.project_id,
            'module_id': self.module_id,
            'defect_type': self.defect_type,
            'severity': self.severity,
            'priority': self.priority,
            'status': self.status,
            'reporter_id': self.reporter_id,
            'reporter_ids': parse_ids_field(self.reporter_ids),
            'assignee_id': self.assignee_id,
            'assignee_ids': parse_ids_field(self.assignee_ids),
            'linked_req_id': self.linked_req_id,
            'linked_task_id': self.linked_task_id,
            'case_id': self.case_id,
            'environment': self.environment,
            'version': self.version,
            'due_date': self.due_date.strftime('%Y-%m-%d') if self.due_date else None,
            'progress': self.progress,
            'completed_at': self.completed_at.strftime('%Y-%m-%d %H:%M:%S') if self.completed_at else None,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'attachments': self.attachments,
            'comments': self.comments,
        }


class PMRequirement(Base):
    """
    需求管理表
    """
    __tablename__ = 'pm_requirement'

    req_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    req_code: Mapped[Optional[str]] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)
    priority: Mapped[Optional[str]] = mapped_column(String(20), default='Medium')
    status: Mapped[Optional[str]] = mapped_column(String(50), default='Pending')
    project_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    module_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    parent_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    assignee_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    assignee_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 负责人ID列表(JSON数组)
    developer_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    developer_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 开发人员ID列表(JSON数组)
    tester_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    tester_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 测试人员ID列表(JSON数组)
    accepter_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    accepter_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 验收人ID列表(JSON数组)
    start_date: Mapped[Optional[datetime]] = mapped_column(Date)
    end_date: Mapped[Optional[datetime]] = mapped_column(Date)
    description: Mapped[Optional[str]] = mapped_column(Text)
    iteration_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    risk_level: Mapped[Optional[str]] = mapped_column(String(20), default='Low')
    tags: Mapped[Optional[str]] = mapped_column(String(500)) # JSON string
    sort_order: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=None)  # 实际开始时间
    progress: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    attachments: Mapped[Optional[str]] = mapped_column(Text) # JSON string
    comments: Mapped[Optional[str]] = mapped_column(Text) # JSON string
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        return {
            'req_id': self.req_id,
            'req_code': self.req_code,
            'title': self.title,
            'type': self.type,
            'priority': self.priority,
            'status': self.status,
            'project_id': self.project_id,
            'module_id': self.module_id,
            'parent_id': self.parent_id,
            'assignee_id': self.assignee_id,
            'assignee_ids': parse_ids_field(self.assignee_ids),
            'developer_id': self.developer_id,
            'developer_ids': parse_ids_field(self.developer_ids),
            'tester_id': self.tester_id,
            'tester_ids': parse_ids_field(self.tester_ids),
            'accepter_id': self.accepter_id,
            'accepter_ids': parse_ids_field(self.accepter_ids),
            'start_date': self.start_date.strftime('%Y-%m-%d') if self.start_date else None,
            'end_date': self.end_date.strftime('%Y-%m-%d') if self.end_date else None,
            'completed_at': self.completed_at.strftime('%Y-%m-%d %H:%M:%S') if self.completed_at else None,
            'started_at': self.started_at.strftime('%Y-%m-%d %H:%M:%S') if self.started_at else None,
            'progress': self.progress,
            'description': self.description,
            'iteration_id': self.iteration_id,
            'risk_level': self.risk_level,
            'tags': self.tags,
            'attachments': self.attachments,
            'comments': self.comments,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None
        }

class PMRequirementFollow(Base):
    """
    需求关注表
    """
    __tablename__ = 'pm_requirement_follow'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    requirement_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'requirement_id': self.requirement_id,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S')
        }

class PMSubRequirementFollow(Base):
    """
    子需求关注表
    """
    __tablename__ = 'pm_sub_requirement_follow'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    sub_requirement_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    create_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'sub_requirement_id': self.sub_requirement_id,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S')
        }

class PMTask(Base):
    """
    需求子任务表
    """
    __tablename__ = 'pm_task'

    task_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    task_code: Mapped[Optional[str]] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    estimate_time: Mapped[Optional[float]] = mapped_column(Integer, default=0) # 使用 Integer 或 Numeric
    assignee_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    assignee_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 负责人ID列表(JSON数组)
    developer_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    developer_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 开发人员ID列表(JSON数组)
    tester_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    tester_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 测试人员ID列表(JSON数组)
    status: Mapped[Optional[str]] = mapped_column(String(50), default='Pending')
    
    # New fields
    priority: Mapped[Optional[str]] = mapped_column(String(20), default='Medium')
    start_date: Mapped[Optional[datetime]] = mapped_column(Date)
    end_date: Mapped[Optional[datetime]] = mapped_column(Date)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # 实际开始时间
    sort_order: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    
    requirement_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    sub_requirement_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    workflow_branch_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='关联的工作流分支节点ID')
    
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        return {
            'task_id': self.task_id,
            'task_code': self.task_code,
            'title': self.title,
            'estimate_time': self.estimate_time,
            'assignee_id': self.assignee_id,
            'assignee_ids': parse_ids_field(self.assignee_ids),
            'developer_id': self.developer_id,
            'developer_ids': parse_ids_field(self.developer_ids),
            'tester_id': self.tester_id,
            'tester_ids': parse_ids_field(self.tester_ids),
            'status': self.status,
            'priority': self.priority,
            'start_date': self.start_date.strftime('%Y-%m-%d') if self.start_date else None,
            'end_date': self.end_date.strftime('%Y-%m-%d') if self.end_date else None,
            'sort_order': self.sort_order,
            'requirement_id': self.requirement_id,
            'sub_requirement_id': self.sub_requirement_id,
            'workflow_branch_id': self.workflow_branch_id,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'completed_at': self.completed_at.strftime('%Y-%m-%d %H:%M:%S') if self.completed_at else None,
            'started_at': self.started_at.strftime('%Y-%m-%d %H:%M:%S') if self.started_at else None
        }

class PMModule(Base):
    """
    项目模块表
    """
    __tablename__ = 'pm_module'

    module_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    module_name: Mapped[str] = mapped_column(String(100), nullable=False)
    project_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    description: Mapped[Optional[str]] = mapped_column(Text)
    
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        return {
            'module_id': self.module_id,
            'module_name': self.module_name,
            'project_id': self.project_id,
            'description': self.description,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'del_flag': self.del_flag
        }

class PMSubRequirement(Base):
    """
    子需求表
    """
    __tablename__ = 'pm_sub_requirement'

    sub_req_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    sub_req_code: Mapped[Optional[str]] = mapped_column(String(50))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[Optional[str]] = mapped_column(String(50), default='product')
    priority: Mapped[Optional[str]] = mapped_column(String(20), default='Medium')
    status: Mapped[Optional[str]] = mapped_column(String(50), default='not_started')
    requirement_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    project_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)  # 继承自父需求的所属项目ID
    parent_sub_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    workflow_branch_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='关联的工作流分支节点ID')
    assignee_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    assignee_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 负责人ID列表(JSON数组)
    developer_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    developer_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 开发人员ID列表(JSON数组)
    tester_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    tester_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 测试人员ID列表(JSON数组)
    accepter_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    accepter_ids: Mapped[Optional[str]] = mapped_column(String(500))  # 验收人ID列表(JSON数组)
    start_date: Mapped[Optional[datetime]] = mapped_column(Date)
    end_date: Mapped[Optional[datetime]] = mapped_column(Date)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime)  # 实际开始时间
    risk_level: Mapped[Optional[str]] = mapped_column(String(20), default='Low')
    sort_order: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    attachments: Mapped[Optional[str]] = mapped_column(Text) # JSON string
    comments: Mapped[Optional[str]] = mapped_column(Text) # JSON string
    
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        return {
            'sub_req_id': self.sub_req_id,
            'sub_req_code': self.sub_req_code,
            'title': self.title,
            'type': self.type,
            'priority': self.priority,
            'status': self.status,
            'requirement_id': self.requirement_id,
            'project_id': self.project_id,
            'parent_sub_id': self.parent_sub_id,
            'workflow_branch_id': self.workflow_branch_id,
            'assignee_id': self.assignee_id,
            'developer_id': self.developer_id,
            'tester_id': self.tester_id,
            'assignee_id': self.assignee_id,
            'assignee_ids': parse_ids_field(self.assignee_ids),
            'developer_id': self.developer_id,
            'developer_ids': parse_ids_field(self.developer_ids),
            'tester_id': self.tester_id,
            'tester_ids': parse_ids_field(self.tester_ids),
            'accepter_id': self.accepter_id,
            'accepter_ids': parse_ids_field(self.accepter_ids),
            'start_date': self.start_date.strftime('%Y-%m-%d') if self.start_date else None,
            'end_date': self.end_date.strftime('%Y-%m-%d') if self.end_date else None,
            'risk_level': self.risk_level,
            'sort_order': self.sort_order,
            'attachments': self.attachments,
            'comments': self.comments,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'completed_at': self.completed_at.strftime('%Y-%m-%d %H:%M:%S') if self.completed_at else None,
            'started_at': self.started_at.strftime('%Y-%m-%d %H:%M:%S') if self.started_at else None
        }


class PMProjectSpace(Base):
    """
    项目空间表
    字段说明：
        del_flag - 逻辑删除标志（0-正常，1-已删除）
    """
    __tablename__ = 'project_space'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500))
    owner_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    is_default: Mapped[Optional[int]] = mapped_column(Integer, default=0)
    status: Mapped[Optional[int]] = mapped_column(Integer, default=1)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    update_by: Mapped[Optional[str]] = mapped_column(String(64))
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    def to_dict(self):
        """转为字典格式，返回项目空间基本信息"""
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'owner_id': self.owner_id,
            'is_default': self.is_default,
            'status': self.status,
            'del_flag': self.del_flag,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None
        }

class PMProjectSpaceMember(Base):
    """
    项目空间成员表（个人授权维度）
    字段说明：
        role     - 角色（admin-管理员/空间创建者，member-普通成员）
        del_flag - 逻辑删除标志（0-正常，1-已移除）
    """
    __tablename__ = 'project_space_member'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    space_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    role: Mapped[Optional[str]] = mapped_column(String(20), default='member')
    join_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        """转为字典格式，返回成员基本信息"""
        return {
            'id': self.id,
            'space_id': self.space_id,
            'user_id': self.user_id,
            'role': self.role,
            'join_time': self.join_time.strftime('%Y-%m-%d %H:%M:%S') if self.join_time else None,
            'del_flag': self.del_flag
        }


class PMProjectSpaceDept(Base):
    """
    项目空间部门授权关联表（部门维度权限）
    功能：记录哪些部门有权访问对应的项目空间，部门下所有成员均可查看该空间数据
    字段说明：
        space_id  - 项目空间ID
        dept_id   - 被授权访问该空间的部门ID
        create_by - 配置操作人
        del_flag  - 逻辑删除标志（0-正常，1-已移除）
    """
    __tablename__ = 'project_space_dept'

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    space_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    dept_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    create_by: Mapped[Optional[str]] = mapped_column(String(64))
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now)
    del_flag: Mapped[int] = mapped_column(Integer, default=0)

    def to_dict(self):
        """转为字典格式，返回空间部门授权关联信息"""
        return {
            'id': self.id,
            'space_id': self.space_id,
            'dept_id': self.dept_id,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'del_flag': self.del_flag
        }


class PMMemberChangeLog(Base):
    """
    成员变更（转单）日志表
    功能：记录需求/子需求/子任务的成员角色变更历史，用于转单追溯
    字段说明：
        entity_type   - 实体类型：requirement / sub_requirement / task
        entity_id     - 实体ID
        field_name    - 变更字段名：assignee_id / developer_id / tester_id
        field_label   - 变更字段中文标签
        old_user_id   - 变更前用户ID（首次分配时为 None）
        new_user_id   - 变更后用户ID
        remark        - 转单说明
    """
    __tablename__ = 'pm_member_change_log'

    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(30), nullable=False)
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    field_name: Mapped[str] = mapped_column(String(30), nullable=False)
    field_label: Mapped[str] = mapped_column(String(30), nullable=False)
    old_user_id: Mapped[Optional[int]] = mapped_column(BigInteger)
    old_user_name: Mapped[Optional[str]] = mapped_column(String(64))
    new_user_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    new_user_name: Mapped[str] = mapped_column(String(64), nullable=False)
    operator_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    operator_name: Mapped[str] = mapped_column(String(64), nullable=False)
    remark: Mapped[Optional[str]] = mapped_column(String(500))
    operate_time: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    def to_dict(self):
        """转为字典格式，返回成员变更日志信息"""
        return {
            'log_id': self.log_id,
            'entity_type': self.entity_type,
            'entity_id': self.entity_id,
            'field_name': self.field_name,
            'field_label': self.field_label,
            'old_user_id': self.old_user_id,
            'old_user_name': self.old_user_name,
            'new_user_id': self.new_user_id,
            'new_user_name': self.new_user_name,
            'operator_id': self.operator_id,
            'operator_name': self.operator_name,
            'remark': self.remark,
            'operate_time': self.operate_time.strftime('%Y-%m-%d %H:%M:%S') if self.operate_time else None,
        }


