# -*- coding: utf-8 -*-
"""
工作流管理模块 — Pydantic 请求/响应数据结构
包含工作流定义、节点、连线、触发条件、动态角色、模板等全部数据结构
"""

from pydantic import BaseModel, model_validator
from typing import Optional, List, Any
from datetime import datetime


# ========================================================================
# 工作流定义
# ========================================================================

class WorkflowDefinitionBase(BaseModel):
    """工作流定义基础数据结构"""
    workflow_name: str
    workflow_desc: Optional[str] = None
    entity_type: str = 'requirement'
    scope_type: str = 'project'
    space_id: Optional[int] = None
    project_id: Optional[int] = None
    template_id: Optional[int] = None
    is_active: Optional[int] = 1

    @model_validator(mode='before')
    @classmethod
    def empty_str_to_none(cls, values):
        """将空字符串转换为 None"""
        if isinstance(values, dict):
            for k, v in values.items():
                if v == '':
                    values[k] = None
        return values


class WorkflowDefinitionCreate(WorkflowDefinitionBase):
    """创建工作流定义"""
    pass


class WorkflowDefinitionUpdate(BaseModel):
    """更新工作流定义"""
    workflow_id: int
    workflow_name: Optional[str] = None
    workflow_desc: Optional[str] = None
    is_active: Optional[int] = None

    @model_validator(mode='before')
    @classmethod
    def empty_str_to_none(cls, values):
        """将空字符串转换为 None"""
        if isinstance(values, dict):
            for k, v in values.items():
                if v == '':
                    values[k] = None
        return values


class WorkflowDefinitionResponse(WorkflowDefinitionBase):
    """工作流定义响应"""
    workflow_id: int
    version: Optional[int] = 1
    del_flag: int = 0
    create_by: Optional[str] = None
    create_time: Optional[datetime] = None
    update_by: Optional[str] = None
    update_time: Optional[datetime] = None
    # 扩展字段（由服务层填充）
    node_count: int = 0
    edge_count: int = 0

    class Config:
        from_attributes = True


class WorkflowListResponse(BaseModel):
    """工作流定义列表分页响应"""
    total: int
    list: List[WorkflowDefinitionResponse]


# ========================================================================
# 工作流节点
# ========================================================================

class WorkflowNodeBase(BaseModel):
    """工作流节点基础数据结构"""
    workflow_id: int
    node_key: str
    node_name: str
    node_type: str = 'normal'
    node_category: Optional[str] = 'active'
    parent_group_id: Optional[int] = None
    sort_order: Optional[int] = 0
    position_x: Optional[int] = 0
    position_y: Optional[int] = 0
    node_config: Optional[dict] = None

    @model_validator(mode='before')
    @classmethod
    def empty_str_to_none(cls, values):
        """将空字符串转换为 None"""
        if isinstance(values, dict):
            for k, v in values.items():
                if v == '':
                    values[k] = None
        return values


class WorkflowNodeCreate(WorkflowNodeBase):
    """创建工作流节点"""
    pass


class WorkflowNodeUpdate(BaseModel):
    """更新工作流节点"""
    node_id: int
    node_name: Optional[str] = None
    node_type: Optional[str] = None
    node_category: Optional[str] = None
    parent_group_id: Optional[int] = None
    sort_order: Optional[int] = None
    position_x: Optional[int] = None
    position_y: Optional[int] = None
    node_config: Optional[dict] = None


class WorkflowNodeResponse(WorkflowNodeBase):
    """工作流节点响应"""
    node_id: int
    del_flag: int = 0
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None

    class Config:
        from_attributes = True


# ========================================================================
# 工作流连线（有向边）
# ========================================================================

class WorkflowEdgeBase(BaseModel):
    """工作流连线基础数据结构"""
    workflow_id: int
    source_node_id: int
    target_node_id: int
    edge_label: Optional[str] = None
    edge_type: Optional[str] = 'normal'
    sort_order: Optional[int] = 0


class WorkflowEdgeCreate(WorkflowEdgeBase):
    """创建工作流连线"""
    pass


class WorkflowEdgeResponse(WorkflowEdgeBase):
    """工作流连线响应"""
    edge_id: int
    del_flag: int = 0
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None

    class Config:
        from_attributes = True


# ========================================================================
# 节点触发条件
# ========================================================================

class TriggerConditionBase(BaseModel):
    """触发条件基础数据结构"""
    node_id: int
    workflow_id: int
    condition_type: str
    condition_config: dict
    auto_transition: Optional[int] = 1
    target_node_id: Optional[int] = None


class TriggerConditionCreate(TriggerConditionBase):
    """创建触发条件"""
    pass


class TriggerConditionResponse(TriggerConditionBase):
    """触发条件响应"""
    condition_id: int
    del_flag: int = 0
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None

    class Config:
        from_attributes = True


# ========================================================================
# 动态角色定义
# ========================================================================

class DynamicRoleBase(BaseModel):
    """动态角色基础数据结构"""
    workflow_id: int
    node_id: Optional[int] = None
    role_key: str
    role_name: str
    role_type: Optional[str] = 'branch'
    is_required: Optional[int] = 0
    sort_order: Optional[int] = 0


class DynamicRoleCreate(DynamicRoleBase):
    """创建动态角色"""
    pass


class DynamicRoleResponse(DynamicRoleBase):
    """动态角色响应"""
    role_id: int
    del_flag: int = 0
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None

    class Config:
        from_attributes = True


# ========================================================================
# 实体角色人员分配
# ========================================================================

class RoleAssignmentBase(BaseModel):
    """实体角色分配基础数据结构"""
    entity_type: str
    entity_id: int
    role_id: int
    role_key: str
    user_id: Optional[int] = None
    user_name: Optional[str] = None


class RoleAssignmentCreate(RoleAssignmentBase):
    """创建角色分配"""
    pass


class RoleAssignmentBatchCreate(BaseModel):
    """批量创建角色分配"""
    entity_type: str
    entity_id: int
    assignments: List[RoleAssignmentCreate]


class RoleAssignmentResponse(RoleAssignmentBase):
    """角色分配响应"""
    assignment_id: int
    assigned_at: Optional[datetime] = None
    assigned_by: Optional[str] = None
    del_flag: int = 0
    create_time: Optional[datetime] = None
    update_time: Optional[datetime] = None

    class Config:
        from_attributes = True


# ========================================================================
# 工作流模板
# ========================================================================

class WorkflowTemplateBase(BaseModel):
    """工作流模板基础数据结构"""
    template_name: str
    template_desc: Optional[str] = None
    entity_type: str = 'requirement'
    template_data: dict
    is_system: Optional[int] = 0
    sort_order: Optional[int] = 0


class WorkflowTemplateCreate(WorkflowTemplateBase):
    """创建工作流模板"""
    pass


class WorkflowTemplateResponse(WorkflowTemplateBase):
    """工作流模板响应"""
    template_id: int
    del_flag: int = 0
    create_by: Optional[str] = None
    create_time: Optional[datetime] = None
    update_by: Optional[str] = None
    update_time: Optional[datetime] = None

    class Config:
        from_attributes = True


# ========================================================================
# 工作流流转操作
# ========================================================================

class WorkflowTransitionRequest(BaseModel):
    """工作流状态流转请求"""
    entity_type: str
    entity_id: int
    target_node_id: int
    remark: Optional[str] = None

    @model_validator(mode='before')
    @classmethod
    def empty_str_to_none(cls, values):
        """将空字符串转换为 None"""
        if isinstance(values, dict):
            for k, v in values.items():
                if v == '':
                    values[k] = None
        return values


class WorkflowTransitionLogResponse(BaseModel):
    """工作流流转日志响应"""
    log_id: int
    workflow_id: int
    entity_type: str
    entity_id: int
    from_node_id: Optional[int] = None
    from_node_name: Optional[str] = None
    from_status: Optional[str] = None
    to_node_id: int
    to_node_name: Optional[str] = None
    to_status: str
    trigger_type: str
    operator_id: Optional[int] = None
    operator_name: Optional[str] = None
    remark: Optional[str] = None
    extra_data: Optional[dict] = None
    create_time: Optional[datetime] = None

    class Config:
        from_attributes = True


class TransitionLogListResponse(BaseModel):
    """流转日志列表分页响应"""
    total: int
    list: List[WorkflowTransitionLogResponse]


# ========================================================================
# 实体工作流状态
# ========================================================================

class EntityWorkflowStateResponse(BaseModel):
    """实体工作流状态响应"""
    state_id: int
    entity_type: str
    entity_id: int
    workflow_id: int
    workflow_version: int
    current_node_id: int
    current_status: str
    current_node_name: Optional[str] = None
    entered_at: Optional[datetime] = None
    # 扩展字段：可流转的目标节点列表
    available_transitions: List[dict] = []
    # 扩展字段：分支执行状态
    branch_states: List[dict] = []

    class Config:
        from_attributes = True


# ========================================================================
# 工作流完整数据（用于保存/加载编辑器数据）
# ========================================================================

class WorkflowFullSaveRequest(BaseModel):
    """工作流完整保存请求（节点+连线+角色+条件一次性提交）"""
    workflow_id: int
    nodes: List[dict]
    edges: List[dict]
    dynamic_roles: List[dict] = []
    trigger_conditions: List[dict] = []


class WorkflowFullDataResponse(BaseModel):
    """工作流完整数据响应"""
    workflow: WorkflowDefinitionResponse
    nodes: List[WorkflowNodeResponse]
    edges: List[WorkflowEdgeResponse]
    dynamic_roles: List[DynamicRoleResponse] = []
    trigger_conditions: List[TriggerConditionResponse] = []


# ========================================================================
# 从模板创建工作流
# ========================================================================

class WorkflowFromTemplateRequest(BaseModel):
    """从模板创建工作流"""
    template_id: int
    workflow_name: str
    workflow_desc: Optional[str] = None
    scope_type: str = 'project'
    space_id: Optional[int] = None
    project_id: Optional[int] = None
    entity_type: str = 'requirement'


# ========================================================================
# 分支执行状态
# ========================================================================

class BranchExecutionStateResponse(BaseModel):
    """分支执行状态响应"""
    exec_id: int
    entity_type: str
    entity_id: int
    branch_group_id: int
    branch_node_id: int
    branch_status: Optional[str] = 'pending'
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class BranchStatusUpdateRequest(BaseModel):
    """更新分支状态请求"""
    entity_type: str
    entity_id: int
    branch_node_id: int
    branch_status: str
