# -*- coding: utf-8 -*-
"""
AI 测试用例生成平台 — 数据模型
包含 AI 生成会话、测试点、知识库文档、上下文快照等模型
"""

from sqlalchemy import String, Integer, BigInteger, DateTime, Text, JSON
from sqlalchemy.dialects.mysql import LONGTEXT
from sqlalchemy.orm import Mapped, mapped_column
from datetime import datetime
from backend_fastapi.db.session import Base
from typing import Optional


class AIGenerationSession(Base):
    """
    AI 生成会话表
    用于存储每一次 AI 测试用例生成的会话信息及上下文配置
    """
    __tablename__ = 'ai_generation_session'

    session_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='会话主键')
    session_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True, comment='会话编号')
    session_title: Mapped[Optional[str]] = mapped_column(String(256), nullable=True, default=None, comment='会话标题（自动生成或用户手动编辑）')
    project_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, comment='关联项目ID（可选）')
    dify_conversation_id: Mapped[Optional[str]] = mapped_column(String(128), comment='Dify 会话ID')
    langgraph_thread_id: Mapped[Optional[str]] = mapped_column(String(128), unique=True, comment='LangGraph 线程ID')
    status: Mapped[str] = mapped_column(String(32), nullable=False, default='init', comment='状态：init|extracting|reviewing|confirmed|generating|completed|failed')
    current_phase: Mapped[Optional[str]] = mapped_column(String(32), comment='当前执行阶段')
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False, default='manual', comment='触发方式：manual|auto')
    context_config: Mapped[Optional[dict]] = mapped_column(JSON, comment='上下文配置（关联的需求/缺陷/用例ID等）')
    test_points_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='提取的测试点列表（阶段1结果）')
    confirmed_points_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='用户确认后的测试点列表')
    generated_cases_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='生成的用例结果（阶段2结果）')
    quality_review_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='质量评审结果')
    automation_results_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='自动化执行结果')
    context_budget_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='上下文预算信息')
    compact_memory_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='压缩记忆摘要')
    model_name: Mapped[Optional[str]] = mapped_column(String(64), comment='使用的模型名称')
    selected_model_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, default=None, comment='用户选择的模型标识（全链路透传）')
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, comment='总消耗 Token 数')
    artifact_count: Mapped[int] = mapped_column(Integer, default=0, comment='关联产物数量')
    create_by: Mapped[Optional[str]] = mapped_column(String(64), comment='创建人')
    owner_user_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, default=None, comment='会话归属用户ID（权限隔离主键）')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='删除标记 0-正常 1-删除')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 会话信息字典
        """
        return {
            'session_id': self.session_id,
            'session_code': self.session_code,
            'session_title': self.session_title,
            'project_id': self.project_id,
            'dify_conversation_id': self.dify_conversation_id,
            'langgraph_thread_id': self.langgraph_thread_id,
            'status': self.status,
            'current_phase': self.current_phase,
            'trigger_type': self.trigger_type,
            'context_config': self.context_config,
            'test_points_json': self.test_points_json,
            'confirmed_points_json': self.confirmed_points_json,
            'generated_cases_json': self.generated_cases_json,
            'quality_review_json': self.quality_review_json,
            'automation_results_json': self.automation_results_json,
            'context_budget_json': self.context_budget_json,
            'compact_memory_json': self.compact_memory_json,
            'model_name': self.model_name,
            'selected_model_id': self.selected_model_id,
            'total_tokens': self.total_tokens,
            'artifact_count': self.artifact_count,
            'create_by': self.create_by,
            'owner_user_id': self.owner_user_id,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'del_flag': self.del_flag,
        }


class AIGenerationTestPoint(Base):
    """
    AI 生成测试点表
    用于存储 AI 提取的测试点信息，支持人工审核确认
    """
    __tablename__ = 'ai_generation_test_point'

    point_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='测试点主键')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联会话ID')
    point_code: Mapped[str] = mapped_column(String(32), nullable=False, comment='测试点编号（如 TP-001）')
    category: Mapped[str] = mapped_column(String(32), nullable=False, comment='分类：功能测试|接口测试|边界测试|异常测试|业务流程测试')
    name: Mapped[str] = mapped_column(String(256), nullable=False, comment='测试点名称')
    description: Mapped[Optional[str]] = mapped_column(Text, comment='测试点详细描述')
    source: Mapped[Optional[str]] = mapped_column(String(256), comment='来源标注（需求编号/接口/缺陷编号）')
    priority: Mapped[str] = mapped_column(String(8), default='P1', comment='优先级：P0|P1|P2')
    scenarios: Mapped[Optional[dict]] = mapped_column(JSON, comment='测试场景列表')
    is_confirmed: Mapped[int] = mapped_column(Integer, default=0, comment='是否已确认 0-未确认 1-已确认 2-已删除')
    is_manual: Mapped[int] = mapped_column(Integer, default=0, comment='是否手动添加 0-AI生成 1-手动添加')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 测试点信息字典
        """
        return {
            'point_id': self.point_id,
            'session_id': self.session_id,
            'point_code': self.point_code,
            'category': self.category,
            'name': self.name,
            'description': self.description,
            'source': self.source,
            'priority': self.priority,
            'scenarios': self.scenarios,
            'is_confirmed': self.is_confirmed,
            'is_manual': self.is_manual,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class AIKnowledgeDocument(Base):
    """
    AI 知识库文档管理表
    管理上传的知识文档及本地索引同步状态
    注意：dify_dataset_id / dify_document_id 为历史字段，已被 vector_collection_name / vector_document_id 替代
    """
    __tablename__ = 'ai_knowledge_document'

    doc_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='文档主键')
    project_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联项目ID')
    doc_name: Mapped[str] = mapped_column(String(256), nullable=False, comment='文档名称')
    doc_type: Mapped[str] = mapped_column(String(32), nullable=False, comment='文档类型：requirement|api_doc|test_case|defect|manual')
    file_path: Mapped[Optional[str]] = mapped_column(String(512), comment='原始文件路径')
    file_size: Mapped[int] = mapped_column(BigInteger, default=0, comment='文件大小（字节）')
    dify_dataset_id: Mapped[Optional[str]] = mapped_column(String(128), comment='Dify 知识库数据集ID')
    dify_document_id: Mapped[Optional[str]] = mapped_column(String(128), comment='Dify 文档ID')
    vector_collection_name: Mapped[Optional[str]] = mapped_column(String(128), comment='向量集合名称')
    vector_document_id: Mapped[Optional[str]] = mapped_column(String(128), comment='向量文档ID')
    sync_status: Mapped[str] = mapped_column(String(32), default='pending', comment='同步状态：pending|syncing|synced|failed')
    sync_time: Mapped[Optional[datetime]] = mapped_column(DateTime, comment='最近同步时间')
    doc_metadata: Mapped[Optional[dict]] = mapped_column('metadata', JSON, comment='元数据（模块、标签等）')
    create_by: Mapped[Optional[str]] = mapped_column(String(64), comment='上传人')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    del_flag: Mapped[int] = mapped_column(Integer, default=0, comment='删除标记 0-正常 1-删除')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 文档信息字典
        """
        return {
            'doc_id': self.doc_id,
            'project_id': self.project_id,
            'doc_name': self.doc_name,
            'doc_type': self.doc_type,
            'file_path': self.file_path,
            'file_size': self.file_size,
            'dify_dataset_id': self.dify_dataset_id,
            'dify_document_id': self.dify_document_id,
            'vector_collection_name': self.vector_collection_name,
            'vector_document_id': self.vector_document_id,
            'sync_status': self.sync_status,
            'sync_time': self.sync_time.strftime('%Y-%m-%d %H:%M:%S') if self.sync_time else None,
            'metadata': self.doc_metadata,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'del_flag': self.del_flag,
        }


class AIContextSnapshot(Base):
    """
    AI 上下文快照表
    用于存储 LangGraph 执行过程中的压缩上下文摘要
    """
    __tablename__ = 'ai_context_snapshot'

    snapshot_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='快照主键')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联会话ID')
    phase: Mapped[str] = mapped_column(String(32), nullable=False, comment='所属阶段')
    summary_text: Mapped[str] = mapped_column(Text, nullable=False, comment='压缩摘要')
    source_refs_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='引用来源')
    token_estimate: Mapped[int] = mapped_column(Integer, default=0, comment='估算Token体积')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 上下文快照信息字典
        """
        return {
            'snapshot_id': self.snapshot_id,
            'session_id': self.session_id,
            'phase': self.phase,
            'summary_text': self.summary_text,
            'source_refs_json': self.source_refs_json,
            'token_estimate': self.token_estimate,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class AIRagRetrievalLog(Base):
    """
    RAG 检索审计日志表
    记录每次知识检索的来源、命中文档、过滤条件和命中数量
    """
    __tablename__ = 'ai_rag_retrieval_log'

    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='日志主键')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联会话ID')
    phase: Mapped[str] = mapped_column(String(32), nullable=False, comment='所属阶段')
    retrieval_source: Mapped[str] = mapped_column(String(32), nullable=False, comment='检索来源：local_index|vector_store')
    doc_refs_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='命中文档引用')
    filter_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='过滤条件')
    hit_count: Mapped[int] = mapped_column(Integer, default=0, comment='命中数量')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 检索审计日志字典
        """
        return {
            'log_id': self.log_id,
            'session_id': self.session_id,
            'phase': self.phase,
            'retrieval_source': self.retrieval_source,
            'doc_refs_json': self.doc_refs_json,
            'filter_json': self.filter_json,
            'hit_count': self.hit_count,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class AIAgentTask(Base):
    """
    子 Agent 任务表
    记录子任务的生命周期、交接包和执行状态
    """
    __tablename__ = 'ai_agent_task'

    task_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='子任务主键')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联主会话ID')
    parent_task_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='父任务ID')
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, comment='任务类型')
    target_agent: Mapped[str] = mapped_column(String(64), nullable=False, comment='目标Agent名称')
    status: Mapped[str] = mapped_column(String(16), nullable=False, default='pending', comment='状态：pending|running|completed|failed|degraded')
    input_summary: Mapped[Optional[str]] = mapped_column(Text, comment='输入摘要')
    output_summary: Mapped[Optional[str]] = mapped_column(Text, comment='输出摘要')
    handoff_packet_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='交接包内容')
    retry_count: Mapped[int] = mapped_column(Integer, default=0, comment='重试次数')
    error_message: Mapped[Optional[str]] = mapped_column(Text, comment='错误信息')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 子任务信息字典
        """
        return {
            'task_id': self.task_id,
            'session_id': self.session_id,
            'parent_task_id': self.parent_task_id,
            'task_type': self.task_type,
            'target_agent': self.target_agent,
            'status': self.status,
            'input_summary': self.input_summary,
            'output_summary': self.output_summary,
            'handoff_packet_json': self.handoff_packet_json,
            'retry_count': self.retry_count,
            'error_message': self.error_message,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
        }


class AIAgentArtifact(Base):
    """
    子 Agent 产物索引表
    记录数据产物路径、类型和摘要
    """
    __tablename__ = 'ai_agent_artifact'

    artifact_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='产物主键')
    task_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联子任务ID')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联主会话ID')
    artifact_type: Mapped[str] = mapped_column(String(32), nullable=False, comment='产物类型')
    artifact_path: Mapped[str] = mapped_column(String(512), nullable=False, comment='产物路径')
    artifact_title: Mapped[Optional[str]] = mapped_column(String(128), comment='产物标题')
    artifact_summary: Mapped[Optional[str]] = mapped_column(String(500), comment='产物摘要')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 产物信息字典
        """
        return {
            'artifact_id': self.artifact_id,
            'task_id': self.task_id,
            'session_id': self.session_id,
            'artifact_type': self.artifact_type,
            'artifact_path': self.artifact_path,
            'artifact_title': self.artifact_title,
            'artifact_summary': self.artifact_summary,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class AIAutomationResult(Base):
    """
    自动化执行结果表
    记录 AI 用例自动化执行的状态和证据
    """
    __tablename__ = 'ai_automation_result'

    result_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='结果主键')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联主会话ID')
    case_id: Mapped[Optional[int]] = mapped_column(BigInteger, comment='关联用例ID')
    case_name: Mapped[str] = mapped_column(String(255), nullable=False, comment='用例名称')
    execute_type: Mapped[str] = mapped_column(String(16), nullable=False, comment='执行类型：ui|api')
    execute_status: Mapped[str] = mapped_column(String(16), nullable=False, comment='执行状态：passed|failed|error')
    result_summary: Mapped[Optional[str]] = mapped_column(Text, comment='执行摘要')
    evidence_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='执行证据')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 执行结果信息字典
        """
        return {
            'result_id': self.result_id,
            'session_id': self.session_id,
            'case_id': self.case_id,
            'case_name': self.case_name,
            'execute_type': self.execute_type,
            'execute_status': self.execute_status,
            'result_summary': self.result_summary,
            'evidence_json': self.evidence_json,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class AIPersonalizationLog(Base):
    """
    个性化学习日志表
    记录用户对 AI 结果的修改偏好
    """
    __tablename__ = 'ai_personalization_log'

    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='日志主键')
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, comment='用户标识')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联会话ID')
    action_type: Mapped[str] = mapped_column(String(32), nullable=False, comment='操作类型')
    original_data: Mapped[Optional[dict]] = mapped_column(JSON, comment='AI 原始数据')
    modified_data: Mapped[Optional[dict]] = mapped_column(JSON, comment='用户修改后数据')
    preference_summary: Mapped[Optional[str]] = mapped_column(Text, comment='偏好摘要')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 个性化日志字典
        """
        return {
            'log_id': self.log_id,
            'user_id': self.user_id,
            'session_id': self.session_id,
            'action_type': self.action_type,
            'original_data': self.original_data,
            'modified_data': self.modified_data,
            'preference_summary': self.preference_summary,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class AIGenerationQualityLog(Base):
    """
    质量评审历史表
    记录每轮质量评审的得分、问题和建议
    """
    __tablename__ = 'ai_generation_quality_log'

    log_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='日志主键')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联会话ID')
    round_no: Mapped[int] = mapped_column(Integer, nullable=False, default=1, comment='评审轮次')
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='质量得分')
    issues_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='问题列表')
    suggestion: Mapped[Optional[str]] = mapped_column(Text, comment='优化建议')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 质量评审日志字典
        """
        return {
            'log_id': self.log_id,
            'session_id': self.session_id,
            'round_no': self.round_no,
            'score': self.score,
            'issues_json': self.issues_json,
            'suggestion': self.suggestion,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
        }


class AISessionMessage(Base):
    """
    AI 会话消息表
    用于持久化每轮对话的用户消息和 AI 回复，支撑历史会话回显与 Token 统计
    """
    __tablename__ = 'ai_session_message'

    message_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='消息主键')
    session_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='关联会话ID')
    role: Mapped[str] = mapped_column(String(16), nullable=False, comment='消息角色：user / assistant / system')
    content: Mapped[Optional[str]] = mapped_column(LONGTEXT, nullable=True, default=None, comment='消息正文内容')
    message_type: Mapped[str] = mapped_column(String(32), nullable=False, default='text', comment='消息类型：text / test-points / generated-cases / system')
    thinking: Mapped[Optional[str]] = mapped_column(Text, nullable=True, default=None, comment='AI 思考过程（仅 assistant 角色）')
    input_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='输入 token 数')
    output_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='输出 token 数')
    model_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, default=None, comment='使用的模型名称')
    tool_calls_json: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True, default=None, comment='工具调用记录')
    owner_user_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, default=None, comment='归属用户ID（权限隔离）')
    create_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, default=None, comment='创建人')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    del_flag: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='删除标记 0-正常 1-删除')

    def to_dict(self):
        """
        转换为字典
        返回：
            dict: 消息信息字典
        """
        return {
            'message_id': self.message_id,
            'session_id': self.session_id,
            'role': self.role,
            'content': self.content,
            'message_type': self.message_type,
            'thinking': self.thinking,
            'input_tokens': self.input_tokens,
            'output_tokens': self.output_tokens,
            'model_name': self.model_name,
            'tool_calls_json': self.tool_calls_json,
            'owner_user_id': self.owner_user_id,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'del_flag': self.del_flag,
        }


class AICustomModelConfig(Base):
    """
    用户自定义模型配置表
    用于持久化用户自定义的 LLM 模型配置，支持多协议（OpenAI / Azure / Anthropic / Custom）接入
    """
    __tablename__ = 'ai_custom_model_config'

    config_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True, comment='配置主键')
    provider_name: Mapped[str] = mapped_column(String(64), nullable=False, comment='提供商名称（如 OpenAI、Azure、Anthropic）')
    api_protocol: Mapped[str] = mapped_column(String(32), nullable=False, default='openai_compatible', comment='API 协议类型：openai_compatible / azure / anthropic / custom')
    api_base_url: Mapped[str] = mapped_column(String(512), nullable=False, comment='API 基础地址')
    api_key_encrypted: Mapped[str] = mapped_column(String(512), nullable=False, comment='加密后的 API Key（AES-256-GCM）')
    model_identifier: Mapped[str] = mapped_column(String(128), nullable=False, comment='模型标识（如 gpt-4o、claude-3.5-sonnet）')
    model_display_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True, default=None, comment='模型显示名（缺省等于 model_identifier）')
    max_context_length: Mapped[int] = mapped_column(Integer, nullable=False, default=128000, comment='最大上下文 token 数')
    is_default: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='是否默认模型 0-否 1-是')
    is_active: Mapped[int] = mapped_column(Integer, nullable=False, default=1, comment='是否启用 0-停用 1-启用')
    owner_user_id: Mapped[int] = mapped_column(BigInteger, nullable=False, comment='归属用户ID（权限隔离主键）')
    create_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, default=None, comment='创建人（展示用）')
    create_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, comment='创建时间')
    update_time: Mapped[Optional[datetime]] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now, comment='更新时间')
    del_flag: Mapped[int] = mapped_column(Integer, nullable=False, default=0, comment='删除标记 0-正常 1-删除')

    def _mask_api_key(self, encrypted_value: str) -> str:
        """
        对 API Key 生成兜底脱敏掩码展示
        参数：
            encrypted_value (str): 已加密的 API Key 值
        返回：
            str: 脱敏掩码字符串
        """
        if not encrypted_value:
            return "****"
        # 模型层仅返回兜底掩码，避免把密文片段暴露给前端。
        return "****"

    def to_dict(self, mask_key: bool = True) -> dict:
        """
        转换为字典
        参数：
            mask_key (bool): 是否对 API Key 做脱敏处理，默认 True
        返回：
            dict: 配置信息字典，API Key 以脱敏掩码返回
        """
        return {
            'config_id': self.config_id,
            'model_id': f"custom:{self.config_id}",
            'provider_name': self.provider_name,
            'api_protocol': self.api_protocol,
            'api_base_url': self.api_base_url,
            'api_key_masked': self._mask_api_key(self.api_key_encrypted) if mask_key else None,
            'model_identifier': self.model_identifier,
            'model_display_name': self.model_display_name or self.model_identifier,
            'max_context_length': self.max_context_length,
            'is_default': self.is_default,
            'is_active': self.is_active,
            'owner_user_id': self.owner_user_id,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'del_flag': self.del_flag,
        }
