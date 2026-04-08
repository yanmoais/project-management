# -*- coding: utf-8 -*-
"""
AI 测试用例生成平台 — 数据模型
包含 AI 生成会话、测试点、知识库文档三个模型
"""

from sqlalchemy import String, Integer, BigInteger, DateTime, Text, JSON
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
    project_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, comment='关联项目ID（可选）')
    dify_conversation_id: Mapped[Optional[str]] = mapped_column(String(128), comment='Dify 会话ID')
    status: Mapped[str] = mapped_column(String(32), nullable=False, default='init', comment='状态：init|extracting|reviewing|confirmed|generating|completed|failed')
    trigger_type: Mapped[str] = mapped_column(String(32), nullable=False, default='manual', comment='触发方式：manual|auto')
    context_config: Mapped[Optional[dict]] = mapped_column(JSON, comment='上下文配置（关联的需求/缺陷/用例ID等）')
    test_points_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='提取的测试点列表（阶段1结果）')
    confirmed_points_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='用户确认后的测试点列表')
    generated_cases_json: Mapped[Optional[dict]] = mapped_column(JSON, comment='生成的用例结果（阶段2结果）')
    model_name: Mapped[Optional[str]] = mapped_column(String(64), comment='使用的模型名称')
    total_tokens: Mapped[int] = mapped_column(Integer, default=0, comment='总消耗 Token 数')
    create_by: Mapped[Optional[str]] = mapped_column(String(64), comment='创建人')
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
            'project_id': self.project_id,
            'dify_conversation_id': self.dify_conversation_id,
            'status': self.status,
            'trigger_type': self.trigger_type,
            'context_config': self.context_config,
            'test_points_json': self.test_points_json,
            'confirmed_points_json': self.confirmed_points_json,
            'generated_cases_json': self.generated_cases_json,
            'model_name': self.model_name,
            'total_tokens': self.total_tokens,
            'create_by': self.create_by,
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
    用于管理上传到 Dify 知识库的文档及同步状态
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
            'sync_status': self.sync_status,
            'sync_time': self.sync_time.strftime('%Y-%m-%d %H:%M:%S') if self.sync_time else None,
            'metadata': self.doc_metadata,
            'create_by': self.create_by,
            'create_time': self.create_time.strftime('%Y-%m-%d %H:%M:%S') if self.create_time else None,
            'update_time': self.update_time.strftime('%Y-%m-%d %H:%M:%S') if self.update_time else None,
            'del_flag': self.del_flag,
        }
