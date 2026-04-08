# -*- coding: utf-8 -*-
"""
工作流管理模块 ORM 模型
包含：工作流定义、节点、连线、触发条件、动态角色、实体角色分配、
      流转日志、模板、实体工作流状态、分支执行状态 共10个表模型
"""

from sqlalchemy import String, Integer, BigInteger, DateTime, Text, JSON, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime
from backend_fastapi.db.session import Base
from typing import Optional


class WfWorkflowDefinition(Base):
    """
    工作流定义表
    存储工作流的基本信息和归属关系（系统级/项目空间级/项目级）
    """
    __tablename__ = 'wf_workflow_definition'

    workflow_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workflow_name: Mapped[str] = mapped_column(String(100), nullable=False, comment='工作流名称')
    workflow_desc: Mapped[Optional[str]] = mapped_column(String(500), comment='工作流描述')
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='适用实体类型')
    scope_type: Mapped[str] = mapped_column(String(20), nullable=False, comment='作用域类型：system/space/project')
    space_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='所属项目空间ID')
    project_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='所属项目ID')
    template_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='来源模板ID')
    is_active: Mapped[Optional[int]] = mapped_column(SmallInteger, default=1, comment='是否启用：1=启用, 0=禁用')
    version: Mapped[Optional[int]] = mapped_column(Integer, default=1, comment='工作流版本号')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_by: Mapped[Optional[str]] = mapped_column(String(64), comment='创建人')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_by: Mapped[Optional[str]] = mapped_column(String(64), comment='更新人')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含工作流定义所有字段的字典
        """
        return {
            'workflow_id': self.workflow_id,
            'workflow_name': self.workflow_name,
            'workflow_desc': self.workflow_desc,
            'entity_type': self.entity_type,
            'scope_type': self.scope_type,
            'space_id': self.space_id,
            'project_id': self.project_id,
            'template_id': self.template_id,
            'is_active': self.is_active,
            'version': self.version,
            'del_flag': self.del_flag,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfWorkflowNode(Base):
    """
    工作流节点表
    存储工作流中的每个状态节点，支持串行节点和分支节点
    """
    __tablename__ = 'wf_workflow_node'

    node_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='所属工作流ID')
    node_key: Mapped[str] = mapped_column(String(50), nullable=False, comment='节点标识')
    node_name: Mapped[str] = mapped_column(String(100), nullable=False, comment='节点显示名称')
    node_type: Mapped[str] = mapped_column(String(20), nullable=False, comment='节点类型：start/end/normal/branch_group/branch')
    node_category: Mapped[Optional[str]] = mapped_column(String(20), default='active', comment='节点分类：initial/active/done/terminal')
    parent_group_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='所属分支组ID')
    sort_order: Mapped[Optional[int]] = mapped_column(Integer, default=0, comment='排序序号')
    position_x: Mapped[Optional[int]] = mapped_column(Integer, default=0, comment='画布X坐标')
    position_y: Mapped[Optional[int]] = mapped_column(Integer, default=0, comment='画布Y坐标')
    node_config: Mapped[Optional[dict]] = mapped_column(JSON, comment='节点扩展配置')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含节点所有字段的字典
        """
        return {
            'node_id': self.node_id,
            'workflow_id': self.workflow_id,
            'node_key': self.node_key,
            'node_name': self.node_name,
            'node_type': self.node_type,
            'node_category': self.node_category,
            'parent_group_id': self.parent_group_id,
            'sort_order': self.sort_order,
            'position_x': self.position_x,
            'position_y': self.position_y,
            'node_config': self.node_config,
            'del_flag': self.del_flag,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfWorkflowEdge(Base):
    """
    工作流连线（有向边）表
    存储节点之间的连接关系，定义流转路径
    """
    __tablename__ = 'wf_workflow_edge'

    edge_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='所属工作流ID')
    source_node_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='起始节点ID')
    target_node_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='目标节点ID')
    edge_label: Mapped[Optional[str]] = mapped_column(String(100), comment='连线标签')
    edge_type: Mapped[Optional[str]] = mapped_column(String(20), default='normal', comment='连线类型：normal/branch_in/branch_out')
    sort_order: Mapped[Optional[int]] = mapped_column(Integer, default=0, comment='排序序号')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含连线所有字段的字典
        """
        return {
            'edge_id': self.edge_id,
            'workflow_id': self.workflow_id,
            'source_node_id': self.source_node_id,
            'target_node_id': self.target_node_id,
            'edge_label': self.edge_label,
            'edge_type': self.edge_type,
            'sort_order': self.sort_order,
            'del_flag': self.del_flag,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfNodeTriggerCondition(Base):
    """
    工作流节点触发条件表
    定义节点自动流转的触发条件
    """
    __tablename__ = 'wf_node_trigger_condition'

    condition_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    node_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='所属节点ID')
    workflow_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='所属工作流ID')
    condition_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='条件类型')
    condition_config: Mapped[dict] = mapped_column(JSON, nullable=False, comment='条件配置')
    auto_transition: Mapped[Optional[int]] = mapped_column(SmallInteger, default=1, comment='是否自动流转')
    target_node_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='条件满足后目标节点ID')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含触发条件所有字段的字典
        """
        return {
            'condition_id': self.condition_id,
            'node_id': self.node_id,
            'workflow_id': self.workflow_id,
            'condition_type': self.condition_type,
            'condition_config': self.condition_config,
            'auto_transition': self.auto_transition,
            'target_node_id': self.target_node_id,
            'del_flag': self.del_flag,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfWorkflowDynamicRole(Base):
    """
    工作流动态角色定义表
    由工作流分支节点产生的角色定义，取代硬编码的 developer_id、tester_id
    """
    __tablename__ = 'wf_workflow_dynamic_role'

    role_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='所属工作流ID')
    node_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='关联的工作流节点ID')
    role_key: Mapped[str] = mapped_column(String(50), nullable=False, comment='角色标识')
    role_name: Mapped[str] = mapped_column(String(100), nullable=False, comment='角色显示名称')
    role_type: Mapped[Optional[str]] = mapped_column(String(20), default='branch', comment='角色来源类型：branch/node/custom')
    is_required: Mapped[Optional[int]] = mapped_column(SmallInteger, default=0, comment='是否必填')
    sort_order: Mapped[Optional[int]] = mapped_column(Integer, default=0, comment='显示排序')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含动态角色所有字段的字典
        """
        return {
            'role_id': self.role_id,
            'workflow_id': self.workflow_id,
            'node_id': self.node_id,
            'role_key': self.role_key,
            'role_name': self.role_name,
            'role_type': self.role_type,
            'is_required': self.is_required,
            'sort_order': self.sort_order,
            'del_flag': self.del_flag,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfEntityRoleAssignment(Base):
    """
    实体角色人员分配表
    记录某个具体需求实例中，各动态角色分配的实际人员
    """
    __tablename__ = 'wf_entity_role_assignment'

    assignment_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='实体类型')
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='实体ID')
    role_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='动态角色ID')
    role_key: Mapped[str] = mapped_column(String(50), nullable=False, comment='角色标识')
    user_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='分配的用户ID')
    user_name: Mapped[Optional[str]] = mapped_column(String(64), comment='用户昵称')
    assigned_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='分配时间')
    assigned_by: Mapped[Optional[str]] = mapped_column(String(64), comment='分配操作人')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含角色分配所有字段的字典
        """
        return {
            'assignment_id': self.assignment_id,
            'entity_type': self.entity_type,
            'entity_id': self.entity_id,
            'role_id': self.role_id,
            'role_key': self.role_key,
            'user_id': self.user_id,
            'user_name': self.user_name,
            'assigned_at': self.assigned_at.strftime('%Y-%m-%d %H:%M:%S') if self.assigned_at else None,
            'assigned_by': self.assigned_by,
            'del_flag': self.del_flag,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfWorkflowTransitionLog(Base):
    """
    工作流流转日志表
    记录每一次状态流转操作，形成完整审计链路
    """
    __tablename__ = 'wf_workflow_transition_log'

    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    workflow_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='工作流ID')
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='实体类型')
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='实体ID')
    from_node_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='源节点ID')
    from_node_name: Mapped[Optional[str]] = mapped_column(String(100), comment='源节点名称')
    from_status: Mapped[Optional[str]] = mapped_column(String(50), comment='源状态标识')
    to_node_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='目标节点ID')
    to_node_name: Mapped[Optional[str]] = mapped_column(String(100), comment='目标节点名称')
    to_status: Mapped[str] = mapped_column(String(50), nullable=False, comment='目标状态标识')
    trigger_type: Mapped[str] = mapped_column(String(20), nullable=False, comment='触发类型：manual/auto/system')
    operator_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='操作人用户ID')
    operator_name: Mapped[Optional[str]] = mapped_column(String(64), comment='操作人昵称')
    remark: Mapped[Optional[str]] = mapped_column(String(500), comment='操作备注')
    extra_data: Mapped[Optional[dict]] = mapped_column(JSON, comment='扩展数据')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='操作时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含流转日志所有字段的字典
        """
        return {
            'log_id': self.log_id,
            'workflow_id': self.workflow_id,
            'entity_type': self.entity_type,
            'entity_id': self.entity_id,
            'from_node_id': self.from_node_id,
            'from_node_name': self.from_node_name,
            'from_status': self.from_status,
            'to_node_id': self.to_node_id,
            'to_node_name': self.to_node_name,
            'to_status': self.to_status,
            'trigger_type': self.trigger_type,
            'operator_id': self.operator_id,
            'operator_name': self.operator_name,
            'remark': self.remark,
            'extra_data': self.extra_data,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class WfWorkflowTemplate(Base):
    """
    工作流预设模板表
    存储系统内置的可一键套用的工作流模板
    """
    __tablename__ = 'wf_workflow_template'

    template_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    template_name: Mapped[str] = mapped_column(String(100), nullable=False, comment='模板名称')
    template_desc: Mapped[Optional[str]] = mapped_column(String(500), comment='模板描述')
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='适用实体类型')
    template_data: Mapped[dict] = mapped_column(JSON, nullable=False, comment='模板完整数据')
    is_system: Mapped[Optional[int]] = mapped_column(SmallInteger, default=1, comment='是否系统内置')
    sort_order: Mapped[Optional[int]] = mapped_column(Integer, default=0, comment='显示排序')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_by: Mapped[Optional[str]] = mapped_column(String(64), comment='创建人')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_by: Mapped[Optional[str]] = mapped_column(String(64), comment='更新人')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含模板所有字段的字典
        """
        return {
            'template_id': self.template_id,
            'template_name': self.template_name,
            'template_desc': self.template_desc,
            'entity_type': self.entity_type,
            'template_data': self.template_data,
            'is_system': self.is_system,
            'sort_order': self.sort_order,
            'del_flag': self.del_flag,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_by': self.update_by,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfEntityWorkflowState(Base):
    """
    实体工作流状态关联表
    记录每个需求当前处于工作流的哪个节点、使用哪个工作流版本
    """
    __tablename__ = 'wf_entity_workflow_state'

    state_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='实体类型')
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='实体ID')
    workflow_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='绑定的工作流ID')
    workflow_version: Mapped[int] = mapped_column(Integer, nullable=False, comment='绑定的工作流版本')
    current_node_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='当前所在节点ID')
    current_status: Mapped[str] = mapped_column(String(50), nullable=False, comment='当前状态标识')
    current_node_name: Mapped[Optional[str]] = mapped_column(String(100), comment='当前节点名称')
    entered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='进入当前节点的时间')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含实体工作流状态所有字段的字典
        """
        return {
            'state_id': self.state_id,
            'entity_type': self.entity_type,
            'entity_id': self.entity_id,
            'workflow_id': self.workflow_id,
            'workflow_version': self.workflow_version,
            'current_node_id': self.current_node_id,
            'current_status': self.current_status,
            'current_node_name': self.current_node_name,
            'entered_at': self.entered_at.strftime('%Y-%m-%d %H:%M:%S') if self.entered_at else None,
            'del_flag': self.del_flag,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class WfBranchExecutionState(Base):
    """
    分支节点执行状态表
    当需求流转到分支组时，记录每个分支的执行状态
    """
    __tablename__ = 'wf_branch_execution_state'

    exec_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(50), nullable=False, comment='实体类型')
    entity_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='实体ID')
    branch_group_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='分支组节点ID')
    branch_node_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='分支子节点ID')
    branch_status: Mapped[Optional[str]] = mapped_column(String(20), default='pending', comment='分支执行状态：pending/in_progress/completed/skipped')
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment='分支开始时间')
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, comment='分支完成时间')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='逻辑删除')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        将模型实例转换为字典
        返回：
            dict: 包含分支执行状态所有字段的字典
        """
        return {
            'exec_id': self.exec_id,
            'entity_type': self.entity_type,
            'entity_id': self.entity_id,
            'branch_group_id': self.branch_group_id,
            'branch_node_id': self.branch_node_id,
            'branch_status': self.branch_status,
            'started_at': self.started_at.strftime('%Y-%m-%d %H:%M:%S') if self.started_at else None,
            'completed_at': self.completed_at.strftime('%Y-%m-%d %H:%M:%S') if self.completed_at else None,
            'del_flag': self.del_flag,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }
