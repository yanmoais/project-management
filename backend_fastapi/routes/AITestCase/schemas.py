# -*- coding: utf-8 -*-
"""
AI 测试用例生成 — Pydantic Schema 定义
包含所有请求和响应的数据结构定义
"""

from pydantic import BaseModel, Field
from typing import Optional, List


class AttachmentMaterialSchema(BaseModel):
    """
    附件材料 Schema
    参数：
        name (str): 附件显示名称
        text (str): 附件解析后的纯文本内容
        source_type (str): 来源类型，file 或 url
        url (str): 原始链接地址（链接类型时可选）
        is_primary (bool): 是否为主分析材料
    """
    name: str = Field(..., description="附件显示名称")
    text: str = Field(default="", description="附件解析后的纯文本内容")
    source_type: str = Field(default="file", description="来源类型：file / url")
    url: Optional[str] = Field(default=None, description="原始链接地址")
    is_primary: bool = Field(default=False, description="是否为主分析材料")


class ContextConfigSchema(BaseModel):
    """
    上下文配置 Schema
    参数：
        project_id (int, optional): 项目ID（可选）
        req_ids (list): 关联需求ID列表
        sub_req_ids (list): 关联子需求ID列表
        defect_ids (list): 关联缺陷ID列表
        case_ids (list): 参考历史用例ID列表
        doc_ids (list): 关联知识文档ID列表
        knowledge_doc_ids (dict): 按文档类型分组的知识库文档ID
        attachment_context (str): 用户上传文件/链接解析后的文本内容
        attachments (list): 已解析的附件材料列表
    """
    project_id: Optional[int] = Field(default=None, description="项目ID（可选）")
    req_ids: Optional[List[int]] = Field(default=[], description="关联需求ID列表")
    sub_req_ids: Optional[List[int]] = Field(default=[], description="关联子需求ID列表")
    defect_ids: Optional[List[int]] = Field(default=[], description="关联缺陷ID列表")
    case_ids: Optional[List[int]] = Field(default=[], description="参考历史用例ID列表")
    doc_ids: Optional[List[int]] = Field(default=[], description="关联知识文档ID列表")
    knowledge_doc_ids: Optional[dict] = Field(default={}, description="按类型分组的知识库文档ID，如 {requirement: [1,2], api_doc: [3]}")
    attachment_context: Optional[str] = Field(default="", description="用户上传文件/链接解析后的文本内容")
    attachments: Optional[List[AttachmentMaterialSchema]] = Field(default=[], description="已解析的附件材料列表")



class CreateSessionRequest(BaseModel):
    """
    创建会话请求
    参数：
        project_id (int, optional): 项目ID（可选）
        context_config (ContextConfigSchema): 上下文配置
    """
    project_id: Optional[int] = Field(default=None, description="项目ID（可选）")
    context_config: ContextConfigSchema = Field(..., description="上下文配置")


class CreateSessionResponse(BaseModel):
    """
    创建会话响应
    参数：
        session_id (int): 会话ID
        session_code (str): 会话编号
        dify_conversation_id (str): Dify 会话ID
    """
    session_id: int
    session_code: str
    dify_conversation_id: Optional[str] = None


class UpdateSessionContextRequest(BaseModel):
    """
    更新会话上下文请求
    参数：
        session_id (int): 会话ID
        context_config (ContextConfigSchema): 最新上下文配置
    """
    session_id: int = Field(..., description="会话ID")
    context_config: ContextConfigSchema = Field(..., description="最新上下文配置")


class ExtractTestPointsRequest(BaseModel):
    """
    提取测试点请求
    参数：
        session_id (int): 会话ID
        message (str): 用户描述
        attachment_context (str): 用户上传文件/链接解析后的文本内容
    """
    session_id: int = Field(..., description="会话ID")
    message: str = Field(..., description="用户描述", max_length=2000)
    attachment_context: Optional[str] = Field(default="", description="用户上传文件/链接解析后的文本内容")


class TestPointSchema(BaseModel):
    """
    测试点 Schema
    参数：
        point_code (str): 测试点编号
        category (str): 分类
        name (str): 测试点名称
        description (str): 测试点详细描述
        source (str): 来源标注
        priority (str): 优先级
        scenarios (list): 测试场景列表
        is_manual (int): 是否手动添加
    """
    point_code: str = Field(..., description="测试点编号")
    category: str = Field(..., description="分类")
    name: str = Field(..., description="测试点名称")
    description: Optional[str] = Field(default=None, description="测试点详细描述")
    source: Optional[str] = Field(default=None, description="来源标注")
    priority: str = Field(default="P1", description="优先级：P0|P1|P2")
    scenarios: Optional[List[str]] = Field(default=[], description="测试场景列表")
    is_manual: int = Field(default=0, description="是否手动添加 0-AI 1-手动")


class ConfirmTestPointsRequest(BaseModel):
    """
    确认测试点请求
    参数：
        session_id (int): 会话ID
        confirmed_points (list): 确认后的测试点列表
    """
    session_id: int = Field(..., description="会话ID")
    confirmed_points: List[TestPointSchema] = Field(..., description="确认后的测试点列表")


class GeneratedCaseStepSchema(BaseModel):
    """
    用例步骤 Schema
    参数：
        step_no (int): 步骤编号
        action (str): 操作描述
        expected (str): 预期结果
    """
    step_no: int = Field(..., description="步骤编号")
    action: str = Field(..., description="操作描述")
    expected: str = Field(..., description="预期结果")


class GeneratedCaseSchema(BaseModel):
    """
    生成的用例 Schema
    参数：
        test_point_id (str): 关联测试点编号
        case_name (str): 用例名称
        case_type (str): 用例类型
        case_level (str): 用例等级
        module (str): 所属模块
        pre_condition (str): 前置条件
        steps (list): 操作步骤列表
        test_data (str): 测试数据说明
        notes (str): 备注
    """
    test_point_id: str = Field(..., description="关联测试点编号")
    case_name: str = Field(..., description="用例名称")
    case_type: str = Field(default="功能测试", description="用例类型")
    case_level: str = Field(default="P1", description="用例等级")
    module: Optional[str] = Field(default=None, description="所属模块")
    pre_condition: Optional[str] = Field(default=None, description="前置条件")
    steps: List[GeneratedCaseStepSchema] = Field(default=[], description="操作步骤列表")
    test_data: Optional[str] = Field(default=None, description="测试数据说明")
    notes: Optional[str] = Field(default=None, description="备注")


class SaveCasesRequest(BaseModel):
    """
    入库保存请求
    参数：
        session_id (int): 会话ID
        cases (list): 要保存的用例列表
        module_id (int): 目标模块ID
        plan_id (int): 关联测试计划ID
        req_id (int): 关联需求ID
        sub_req_id (int): 关联子需求ID
    """
    session_id: int = Field(..., description="会话ID")
    cases: List[GeneratedCaseSchema] = Field(..., description="要保存的用例列表")
    module_id: Optional[int] = Field(default=None, description="目标模块ID")
    plan_id: Optional[int] = Field(default=None, description="关联测试计划ID")
    req_id: Optional[int] = Field(default=None, description="关联需求ID")
    sub_req_id: Optional[int] = Field(default=None, description="关联子需求ID")


class SaveCasesResponse(BaseModel):
    """
    入库保存响应
    参数：
        saved_count (int): 成功保存数量
        failed_count (int): 失败数量
        case_codes (list): 保存成功的用例编号列表
    """
    saved_count: int
    failed_count: int
    case_codes: List[str]


class ChatRequest(BaseModel):
    """
    通用对话请求
    参数：
        session_id (int): 会话ID
        message (str): 用户消息
        attachment_context (str): 用户上传文件/链接解析后的文本内容
    """
    session_id: int = Field(..., description="会话ID")
    message: str = Field(..., description="用户消息", max_length=2000)
    attachment_context: Optional[str] = Field(default="", description="用户上传文件/链接解析后的文本内容")


class ParseUrlRequest(BaseModel):
    """
    解析URL链接请求
    参数：
        url (str): 要解析的链接地址
    """
    url: str = Field(..., description="要解析的链接地址", max_length=2000)


class ExportCasesRequest(BaseModel):
    """
    导出用例请求
    参数：
        cases (list): 要导出的用例列表
        format (str): 导出格式，excel 或 xmind
        session_code (str): 会话编号，用于文件名
    """
    cases: List[GeneratedCaseSchema] = Field(..., description="要导出的用例列表")
    format: str = Field(default="excel", description="导出格式: excel / xmind")
    session_code: Optional[str] = Field(default=None, description="会话编号，用于文件名")
