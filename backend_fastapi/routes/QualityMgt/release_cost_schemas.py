from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import date, datetime


class ReleasePlanCreate(BaseModel):
    """
    创建发版计划请求体
    参数：
        release_no    (str)           : 版本号，同一项目内唯一，必填
        release_name  (str)           : 发版名称，必填
        project_id    (int)           : 所属项目ID，必填
        space_id      (int)           : 项目空间ID，可选
        release_type  (str)           : 发版类型：feature/patch/hotfix/rollback，默认 feature
        planned_date  (date)          : 计划发版日期，必填
        environment   (str)           : 目标环境：dev/test/staging/production，可选
        owner_id      (int)           : 负责人用户ID，可选
        release_note  (str)           : 发版说明，可选
        risk_assessment (str)         : 风险评估，可选
        rollback_plan   (str)         : 回滚方案，可选
        is_hotfix       (int)         : 是否紧急修复：0 否 / 1 是，默认 0
    """
    release_no: str
    release_name: str
    project_id: int
    space_id: Optional[int] = None
    release_type: Optional[str] = 'feature'
    planned_date: date
    environment: Optional[str] = None
    owner_id: Optional[int] = None
    owner_ids: Optional[List[int]] = None  # 负责人ID列表（多选）
    release_note: Optional[str] = None
    risk_assessment: Optional[str] = None
    rollback_plan: Optional[str] = None
    is_hotfix: Optional[int] = 0


class ReleasePlanUpdate(BaseModel):
    """
    更新发版计划请求体（所有字段均可选，仅传入需要变更的字段）
    参数：
        release_no      (str)  : 版本号，同一项目内唯一
        release_name    (str)  : 发版名称
        project_id      (int)  : 所属项目ID
        release_type    (str)  : 发版类型
        planned_date    (date) : 计划发版日期
        environment     (str)  : 目标环境
        owner_id        (int)  : 负责人
        release_note    (str)  : 发版说明
        risk_assessment (str)  : 风险评估
        rollback_plan   (str)  : 回滚方案
        is_hotfix       (int)  : 是否紧急修复
        transfer_remark (str)  : 转单说明（仅在负责人变更时传入，不写入数据库）
    """
    release_no: Optional[str] = None
    release_name: Optional[str] = None
    project_id: Optional[int] = None
    release_type: Optional[str] = None
    planned_date: Optional[date] = None
    environment: Optional[str] = None
    owner_id: Optional[int] = None
    owner_ids: Optional[List[int]] = None  # 负责人ID列表（多选）
    release_note: Optional[str] = None
    risk_assessment: Optional[str] = None
    rollback_plan: Optional[str] = None
    is_hotfix: Optional[int] = None
    transfer_remark: Optional[str] = None  # 转单说明，不写入数据库


class ReleaseStatusChange(BaseModel):
    """
    发版计划状态变更请求体
    参数：
        to_status  (str) : 目标状态，必填
        remark     (str) : 变更说明，可选
        extra_data (str) : 附加数据（JSON字符串），可选
    """
    to_status: str
    remark: Optional[str] = None
    extra_data: Optional[str] = None


class ReleaseRequirementAdd(BaseModel):
    """
    批量关联需求到发版计划请求体
    参数：
        requirements (list) : 待关联需求列表，每项可包含 req_id / sub_req_id / req_type
    """
    requirements: List[dict]


class ReleaseRequirementUpdate(BaseModel):
    """
    更新发版需求关联记录请求体
    参数：
        inclusion_status    (str) : 纳入状态：included/excluded，可选
        is_rollback_needed  (int) : 是否需回滚：0/1，可选
        rollback_reason     (str) : 回滚原因，可选
        priority_in_release (int) : 发版优先级，可选
        remark              (str) : 备注，可选
    """
    inclusion_status: Optional[str] = None
    is_rollback_needed: Optional[int] = None
    rollback_reason: Optional[str] = None
    priority_in_release: Optional[int] = None
    remark: Optional[str] = None


class RollbackCreate(BaseModel):
    """
    执行回滚操作请求体
    参数：
        rollback_type          (str)        : 回滚类型：full_rollback/partial_rollback，必填
        rollback_reason        (str)        : 回滚原因，必填
        rollback_scope         (List[dict]) : 选中需回滚的需求列表，每项格式：{type: requirement/sub_requirement, id: int}
        impact_assessment      (str)        : 影响评估，可选
        rollback_to_release_id (int)        : 回滚到的目标版本ID，可选
        remark                 (str)        : 备注，可选
    """
    rollback_type: str
    rollback_reason: str
    rollback_scope: Optional[List[dict]] = None
    impact_assessment: Optional[str] = None
    rollback_to_release_id: Optional[int] = None
    remark: Optional[str] = None


# ─── 工时相关 Schemas ───

class WorklogCreate(BaseModel):
    """
    手动新增工时填报请求体
    参数：
        project_id   (int)   : 项目ID，必填
        space_id     (int)   : 空间ID，可选
        release_id   (int)   : 发版计划ID，可选
        req_id       (int)   : 父需求ID，可选
        sub_req_id   (int)   : 子需求ID，可选
        task_id      (int)   : 子任务ID，可选
        defect_id    (int)   : 缺陷ID，可选
        test_plan_id (int)   : 测试计划ID，可选
        work_date    (date)  : 工作日期，必填
        work_hours   (float) : 工时（小时），必填
        work_type    (str)   : 工时类型，默认 development
        work_content (str)   : 工作内容描述，可选
    """
    project_id: int
    space_id: Optional[int] = None
    release_id: Optional[int] = None
    req_id: Optional[int] = None
    sub_req_id: Optional[int] = None
    task_id: Optional[int] = None
    defect_id: Optional[int] = None
    test_plan_id: Optional[int] = None
    work_date: date
    work_hours: float
    work_type: Optional[str] = 'development'
    work_content: Optional[str] = None

    @field_validator('work_hours')
    @classmethod
    def validate_work_hours(cls, v):
        """校验工时范围：0.5 ~ 24 小时"""
        if v < 0.5 or v > 24:
            raise ValueError('工时必须在 0.5 到 24 小时之间')
        return v


class WorklogUpdate(BaseModel):
    """
    更新手动工时填报请求体
    参数：
        work_date    (date)  : 工作日期，可选
        work_hours   (float) : 工时，可选
        work_type    (str)   : 工时类型，可选
        work_content (str)   : 工作内容，可选
        release_id   (int)   : 发版计划ID，可选
        req_id       (int)   : 关联需求ID，可选
    """
    work_date: Optional[date] = None
    work_hours: Optional[float] = None
    work_type: Optional[str] = None
    work_content: Optional[str] = None
    release_id: Optional[int] = None
    req_id: Optional[int] = None

    @field_validator('work_hours')
    @classmethod
    def validate_work_hours(cls, v):
        """校验工时范围：0.5 ~ 24 小时"""
        if v is not None and (v < 0.5 or v > 24):
            raise ValueError('工时必须在 0.5 到 24 小时之间')
        return v


class WorklogReview(BaseModel):
    """
    工时审核请求体
    参数：
        action (str) : 操作：approved（确认）/ rejected（驳回），必填
        remark (str) : 审核备注，可选
    """
    action: str
    remark: Optional[str] = None


class MemberConfigCreate(BaseModel):
    """
    新增项目成员人力配置请求体
    参数：
        project_id        (int)   : 项目ID，必填
        user_id           (int)   : 用户ID，必填
        role_type         (str)   : 角色类型：developer/tester/designer/pm，默认 developer
        plan_involvement  (float) : 计划投入率（百分比），默认 100
        join_date         (date)  : 加入日期，可选
        leave_date        (date)  : 离开日期，可选
        remark            (str)   : 备注，可选
    """
    project_id: int
    user_id: int
    role_type: Optional[str] = 'developer'
    plan_involvement: Optional[float] = 100.0
    join_date: Optional[date] = None
    leave_date: Optional[date] = None
    remark: Optional[str] = None


class MemberConfigUpdate(BaseModel):
    """
    更新成员人力配置请求体（均为可选）
    参数：
        role_type         (str)   : 角色类型，可选
        plan_involvement  (float) : 计划投入率，可选
        join_date         (date)  : 加入日期，可选
        leave_date        (date)  : 离开日期，可选
        remark            (str)   : 备注，可选
    """
    role_type: Optional[str] = None
    plan_involvement: Optional[float] = None
    join_date: Optional[date] = None
    leave_date: Optional[date] = None
    remark: Optional[str] = None


class SyncAutoRequest(BaseModel):
    """
    触发自动推算工时请求体
    参数：
        project_id  (int) : 项目ID，必填
        sync_scope  (str) : 推算范围：all/requirement/defect/test_plan，默认 all
    """
    project_id: int
    sync_scope: Optional[str] = 'all'
