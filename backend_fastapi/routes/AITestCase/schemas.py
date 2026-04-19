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
        selected_model_id (str, optional): 用户选择的模型标识（全链路透传）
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
    selected_model_id: Optional[str] = Field(default=None, description="用户选择的模型标识（全链路透传）")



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
        langgraph_thread_id (str): LangGraph 线程ID
        dify_conversation_id (str): [已弃用] Dify 会话ID，保留兼容
    """
    session_id: int
    session_code: str
    langgraph_thread_id: Optional[str] = None
    dify_conversation_id: Optional[str] = None


class ContextSnapshotResponse(BaseModel):
    """
    上下文快照响应
    参数：
        snapshot_id (int): 快照ID
        session_id (int): 会话ID
        phase (str): 所属阶段
        summary_text (str): 摘要内容
        source_refs_json (dict): 来源引用
        token_estimate (int): 估算Token体积
        create_time (str): 创建时间
    """
    snapshot_id: int
    session_id: int
    phase: str
    summary_text: str
    source_refs_json: Optional[dict] = None
    token_estimate: int
    create_time: Optional[str] = None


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


class UpdateSessionTitleRequest(BaseModel):
    """
    更新会话标题请求
    参数：
        title (str): 新标题，最长 256 字符
    """
    title: str = Field(..., description="新标题", min_length=1, max_length=256)


class CustomModelCreateRequest(BaseModel):
    """
    新增自定义模型配置请求
    参数：
        provider_name (str): 提供商名称，如 OpenAI、Azure、Anthropic
        api_protocol (str): API 协议类型枚举
        api_base_url (str): API 基础地址
        api_key (str): API 密钥（明文提交，服务端加密存储）
        model_identifier (str): 模型标识
        model_display_name (str, optional): 模型显示名，缺省等于 model_identifier
        max_context_length (int, optional): 最大上下文 token 数，默认 128000
        is_default (bool, optional): 是否设为默认模型
    """
    provider_name: str = Field(..., description="提供商名称", min_length=1, max_length=64)
    api_protocol: str = Field(
        ...,
        description="API 协议类型：openai_compatible / azure / anthropic / custom",
        pattern=r"^(openai_compatible|azure|anthropic|custom)$"
    )
    api_base_url: str = Field(..., description="API 基础地址", min_length=1, max_length=512)
    api_key: str = Field(..., description="API 密钥（明文提交，服务端加密存储）", min_length=1, max_length=512)
    model_identifier: str = Field(
        ...,
        description="模型标识（如 gpt-4o、claude-3.5-sonnet）",
        min_length=1,
        max_length=128,
        pattern=r"^[a-zA-Z0-9\-_./]+$"
    )
    model_display_name: Optional[str] = Field(default=None, description="模型显示名，缺省等于 model_identifier", max_length=128)
    max_context_length: Optional[int] = Field(default=128000, description="最大上下文 token 数", ge=1, le=2000000)
    is_default: Optional[bool] = Field(default=False, description="是否设为默认模型")


class CustomModelUpdateRequest(BaseModel):
    """
    更新自定义模型配置请求（所有字段可选，仅更新传入的字段）
    参数：
        provider_name (str, optional): 提供商名称
        api_protocol (str, optional): API 协议类型枚举
        api_base_url (str, optional): API 基础地址
        api_key (str, optional): API 密钥，空字符串表示不修改
        model_identifier (str, optional): 模型标识
        model_display_name (str, optional): 模型显示名
        max_context_length (int, optional): 最大上下文 token 数
        is_default (bool, optional): 是否设为默认模型
        is_active (bool, optional): 是否启用
    """
    provider_name: Optional[str] = Field(default=None, description="提供商名称", min_length=1, max_length=64)
    api_protocol: Optional[str] = Field(
        default=None,
        description="API 协议类型：openai_compatible / azure / anthropic / custom",
        pattern=r"^(openai_compatible|azure|anthropic|custom)$"
    )
    api_base_url: Optional[str] = Field(default=None, description="API 基础地址", min_length=1, max_length=512)
    api_key: Optional[str] = Field(default=None, description="API 密钥，空字符串表示不修改", max_length=512)
    model_identifier: Optional[str] = Field(
        default=None,
        description="模型标识",
        min_length=1,
        max_length=128,
        pattern=r"^[a-zA-Z0-9\-_./]+$"
    )
    model_display_name: Optional[str] = Field(default=None, description="模型显示名", max_length=128)
    max_context_length: Optional[int] = Field(default=None, description="最大上下文 token 数", ge=1, le=2000000)
    is_default: Optional[bool] = Field(default=None, description="是否设为默认模型")
    is_active: Optional[bool] = Field(default=None, description="是否启用")
